"""Ejecuta EcoRAEE en tu computadora con un PostgreSQL embebido (los 4 microservicios en un proceso).

    pip install -r backend/requirements.txt pgserver
    python run_local.py

Abre http://127.0.0.1:8000 . Todos los usuarios demo usan la clave `ecoraee2026`
(admin, generador, operador, tecnico, coordinador, taller, reciclaje, disposicion, escuela).
Para empezar de cero borra la carpeta .pgdata y backend/data.
"""
import os
from pathlib import Path
import sys

RAIZ = Path(__file__).resolve().parent
CLAVE_DEMO = 'ecoraee2026'


def main():
    import pgserver
    import psycopg

    servidor = pgserver.get_server(RAIZ / '.pgdata', cleanup_mode=None)
    with psycopg.connect(servidor.get_uri(), autocommit=True) as admin:
        if not admin.execute("SELECT 1 FROM pg_database WHERE datname = 'ecoraee'").fetchone():
            admin.execute("CREATE DATABASE ecoraee ENCODING 'UTF8' TEMPLATE template0")
    os.environ['ECORAEE_DSN'] = psycopg.conninfo.make_conninfo(servidor.get_uri(), dbname='ecoraee')

    sys.path.insert(0, str(RAIZ / 'backend'))
    from comun import bootstrap
    from comun.seguridad import hash_clave
    with psycopg.connect(os.environ['ECORAEE_DSN']) as db:
        if bootstrap.crear(db, hash_clave(CLAVE_DEMO)):
            print('Base creada con datos de ejemplo.')

    import uvicorn
    uvicorn.run('local:app', host='127.0.0.1', port=int(os.getenv('PORT', '8000')), app_dir=str(RAIZ / 'backend'))


if __name__ == '__main__':
    main()
