"""Initialize the schema and apply a one-time SQLite snapshot."""
import json
import os
from pathlib import Path
import re

import boto3
import psycopg
from psycopg import sql

from cloud_runtime import CONFIG, db_options
from database import FIELDS

ROOT = Path(__file__).resolve().parent
TABLES = (*FIELDS, 'evidencias')


def secret_from_reference(reference):
    match = re.fullmatch(r'\{\{resolve:secretsmanager:(.+):SecretString\}\}', reference)
    if not match:
        raise ValueError('Referencia de Secrets Manager inválida')
    client = boto3.Session(region_name=os.environ['AWS_REGION']).client('secretsmanager', config=CONFIG)
    return json.loads(client.get_secret_value(SecretId=match[1])['SecretString'])


def migrate(db, source):
    previous = db.execute("SELECT filas FROM migraciones WHERE nombre='sqlite-parte-ii'").fetchone()
    if previous:
        return previous['filas']
    counts = {}
    for table, columns in FIELDS.items():
        names = ['id', *columns]
        rows = source['tables'][table]
        stmt = sql.SQL('INSERT INTO {} ({}) VALUES ({})').format(
            sql.Identifier(table), sql.SQL(', ').join(map(sql.Identifier, names)),
            sql.SQL(', ').join(sql.Placeholder() for _ in names),
        )
        with db.cursor() as cursor:
            cursor.executemany(stmt, ([row[name] for name in names] for row in rows))
        counts[table] = db.execute(sql.SQL('SELECT count(*) AS n FROM {}').format(sql.Identifier(table))).fetchone()['n']
        if counts[table] != len(rows):
            raise RuntimeError('Conteo de migración inesperado')
        high = max(source['sequences'].get(table, 0), max((row['id'] for row in rows), default=0))
        db.execute("SELECT setval(pg_get_serial_sequence(%s,'id')::regclass, %s, %s)", (table, max(high, 1), high > 0))
    db.execute("INSERT INTO migraciones VALUES ('sqlite-parte-ii', %s::jsonb)", (json.dumps(counts),))
    return counts


def main():
    secret = secret_from_reference(os.environ['ECORAEE_BOOTSTRAP_SECRET'])
    source = json.loads(Path(os.environ['ECORAEE_MIGRATION_FILE']).read_text(encoding='utf-8'))
    with psycopg.connect(**db_options(), user=secret['username'], password=secret['password']) as db:
        db.execute('SELECT pg_advisory_xact_lock(612701)')
        db.execute((ROOT / 'postgres.sql').read_text(encoding='utf-8'))
        db.execute("REVOKE CREATE ON SCHEMA public FROM PUBLIC")
        if not db.execute("SELECT 1 FROM pg_roles WHERE rolname='ecoraee_app'").fetchone():
            db.execute('CREATE ROLE ecoraee_app LOGIN')
        db.execute('GRANT rds_iam TO ecoraee_app')
        db.execute('GRANT USAGE ON SCHEMA public TO ecoraee_app')
        for table in TABLES:
            db.execute(sql.SQL('GRANT SELECT, INSERT, UPDATE, DELETE ON {} TO ecoraee_app').format(sql.Identifier(table)))
        for table in FIELDS:
            sequence = db.execute("SELECT pg_get_serial_sequence(%s,'id') AS name", (table,)).fetchone()['name']
            db.execute(sql.SQL('GRANT USAGE ON SEQUENCE {} TO ecoraee_app').format(sql.Identifier(*sequence.split('.'))))
        counts = migrate(db, source)
    print(json.dumps(counts, ensure_ascii=False))


if __name__ == '__main__':
    main()


