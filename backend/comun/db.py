"""Conexión a PostgreSQL, compartida por los cuatro microservicios.

Local:  variable ECORAEE_DSN (la crean run_local.py o docker-compose).
Nube:   ECORAEE_DB_HOST con autenticación IAM y TLS verificado contra la CA de RDS.
        Cada tarea de ECS firma su propio token con su rol: no hay contraseñas en el código.

Las conexiones salen de un pool (RNF-01). Abrir una conexión nueva a RDS por petición (TLS + token IAM)
costaba unos 100-200 ms; con el pool se abre una vez y se reutiliza. El token IAM solo se usa al abrir
la conexión, por eso se firma uno nuevo cada vez que el pool crea una.
"""
from contextlib import contextmanager
from functools import lru_cache
import os
import threading

import psycopg
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

EN_NUBE = bool(os.getenv('ECORAEE_DB_HOST'))
OPCIONES = '-c search_path=ecoraee'
TAMANO_POOL = int(os.getenv('ECORAEE_DB_POOL', '4'))

_pools = {}
_candado = threading.Lock()


@lru_cache
def cliente_rds():
    import boto3
    return boto3.Session(region_name=os.environ['AWS_REGION']).client('rds')


class ConexionRds(psycopg.Connection):
    """Firma un token IAM nuevo (válido 15 min) cada vez que el pool abre una conexión."""

    @classmethod
    def connect(cls, conninfo='', **kwargs):
        kwargs['password'] = cliente_rds().generate_db_auth_token(
            DBHostname=kwargs['host'], Port=kwargs['port'], DBUsername=kwargs['user'])
        return super().connect(conninfo, **kwargs)


def _pool():
    clave = os.getenv('ECORAEE_DB_HOST') or os.environ['ECORAEE_DSN']  # las pruebas cambian de base
    with _candado:
        if clave not in _pools:
            if EN_NUBE:
                pool = ConnectionPool(
                    connection_class=ConexionRds, min_size=1, max_size=TAMANO_POOL, max_lifetime=600,
                    kwargs=dict(host=clave, port=5432, dbname='ecoraee', user='ecoraee_app',
                                sslmode='verify-full', sslrootcert=os.environ['ECORAEE_DB_CA'],
                                connect_timeout=5, options=OPCIONES, row_factory=dict_row),
                    check=ConnectionPool.check_connection, open=True, name='ecoraee')
            else:
                pool = ConnectionPool(clave, min_size=1, max_size=TAMANO_POOL, max_lifetime=600,
                                      kwargs=dict(options=OPCIONES, row_factory=dict_row),
                                      check=ConnectionPool.check_connection, open=True, name='ecoraee')
            _pools[clave] = pool
        return _pools[clave]


@contextmanager
def conectar(usuario_id=None):
    """Presta una conexión del pool dentro de una transacción: confirma al salir y deshace si hay error.

    Si se indica usuario_id, los triggers lo usan para historial y auditoría. Se guarda solo para esta
    transacción (set_config local), así no pasa al siguiente que use la conexión.
    """
    with _pool().connection() as db:
        if usuario_id is not None:
            db.execute("SELECT set_config('ecoraee.usuario', %s, true)", (str(usuario_id),))
        yield db
