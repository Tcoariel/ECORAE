"""Crea el esquema EcoRAEE, carga los datos sintéticos y asigna la clave de los usuarios demo.

    python -m comun.bootstrap

AWS:     tarea única de ECS (`migraciones`) que lee la clave maestra de RDS en Secrets Manager
         (ECORAEE_BOOTSTRAP_SECRET_ARN) y recibe el hash de la clave demo (ECORAEE_DEMO_HASH).
Docker:  servicio `migraciones` de docker-compose, con ECORAEE_DSN y ECORAEE_DEMO_CLAVE.
Local:   run_local.py y las pruebas llaman a crear().
Si el esquema ya existe solo aplica las mejoras (MEJORAS), que son idempotentes.
"""
import json
import os
from pathlib import Path

import psycopg

SCRIPTS = ('01_esquema.sql', '02_reglas.sql', '03_vistas.sql', '04_datos.sql')
MEJORAS = ('08_borrado_seguro.sql',)  # cambios sobre una base ya creada


def carpeta_sql():
    aqui = Path(__file__).resolve().parent
    for carpeta in (aqui.parent / 'database', aqui.parent.parent / 'database'):  # imagen Docker / repositorio
        if (carpeta / SCRIPTS[0]).exists():
            return carpeta
    raise FileNotFoundError('No se encontró la carpeta database con los scripts SQL.')


def crear(db, clave_hash, rol_app=False):
    """Devuelve True si creó el esquema, False si ya existía. En ambos casos aplica las mejoras."""
    existe = db.execute("SELECT 1 FROM information_schema.schemata WHERE schema_name = 'ecoraee'").fetchone()
    for script in MEJORAS if existe else SCRIPTS + MEJORAS:
        db.execute((carpeta_sql() / script).read_text(encoding='utf-8'))
    if existe:
        return False
    db.execute('UPDATE ecoraee.usuario SET clave_hash = %s', (clave_hash,))
    if rol_app:
        # Usuario de la aplicación con autenticación IAM y permisos solo de datos.
        if not db.execute("SELECT 1 FROM pg_roles WHERE rolname = 'ecoraee_app'").fetchone():
            db.execute('CREATE ROLE ecoraee_app LOGIN')
        db.execute('GRANT rds_iam TO ecoraee_app')
        db.execute('GRANT USAGE ON SCHEMA ecoraee TO ecoraee_app')
        db.execute('GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA ecoraee TO ecoraee_app')
        db.execute('GRANT USAGE ON ALL SEQUENCES IN SCHEMA ecoraee TO ecoraee_app')
        db.execute('GRANT EXECUTE ON ALL FUNCTIONS IN SCHEMA ecoraee TO ecoraee_app')
    return True


def secreto_rds(arn):
    import boto3
    cliente = boto3.Session(region_name=os.environ['AWS_REGION']).client('secretsmanager')
    return json.loads(cliente.get_secret_value(SecretId=arn)['SecretString'])


def main():
    if os.getenv('ECORAEE_DSN'):  # docker-compose
        from comun.seguridad import hash_clave
        with psycopg.connect(os.environ['ECORAEE_DSN']) as db:
            creado = crear(db, hash_clave(os.environ['ECORAEE_DEMO_CLAVE']))
    else:  # AWS
        secreto = secreto_rds(os.environ['ECORAEE_BOOTSTRAP_SECRET_ARN'])
        with psycopg.connect(host=os.environ['ECORAEE_DB_HOST'], dbname='ecoraee', user=secreto['username'],
                             password=secreto['password'], sslmode='verify-full',
                             sslrootcert=os.environ['ECORAEE_DB_CA'], connect_timeout=10) as db:
            creado = crear(db, os.environ['ECORAEE_DEMO_HASH'], rol_app=True)
    print('Esquema creado' if creado else 'El esquema ya existía')


if __name__ == '__main__':
    main()
