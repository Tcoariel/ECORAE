from contextlib import closing
from datetime import date
import math
from pathlib import Path
import sqlite3

ROOT = Path(__file__).resolve().parent
FIELDS = {
    'actores': {'nombre': 'text', 'tipo': ('Generador', 'Acopio', 'Transportista', 'Gestor'),
                'municipio': 'text'},
    'lotes': {'codigo': 'text', 'categoria': ('Computo', 'Pantallas', 'Telefonia', 'Otros'),
              'peso_kg': 'weight', 'actor_id': 'id', 'fecha': 'date'},
    'movimientos': {'lote_id': 'id', 'actor_id': 'id',
                    'etapa': ('Recoleccion', 'Transporte', 'Acopio', 'Valorizacion', 'Disposicion final'),
                    'fecha': 'date', 'nota': 'note'},
}


def connect(path):
    db = sqlite3.connect(path, timeout=5)
    db.row_factory = sqlite3.Row
    db.execute('PRAGMA foreign_keys = ON')
    return db


def initialize(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(connect(path)) as db, db:
        db.executescript((ROOT / 'schema.sql').read_text(encoding='utf-8-sig'))
        db.execute('BEGIN IMMEDIATE')
        if db.execute('PRAGMA user_version').fetchone()[0] == 0:
            db.execute("INSERT INTO actores VALUES (1,'Instituto Andino','Generador','Bogotá'), (2,'Centro Circular','Acopio','Bogotá'), (3,'Ruta Verde','Transportista','Soacha')")
            db.execute("INSERT INTO lotes VALUES (1,'RAEE-001','Computo',24.5,1,'2026-10-01'), (2,'RAEE-002','Pantallas',12,1,'2026-10-03')")
            db.execute("INSERT INTO movimientos VALUES (1,1,3,'Recoleccion','2026-10-02','Entrega de seis computadores.'), (2,1,2,'Acopio','2026-10-03','Ingreso a zona de clasificación.')")
            db.execute('PRAGMA user_version = 1')


def validate(table, data):
    fields = FIELDS[table]
    if not isinstance(data, dict) or data.keys() - fields.keys():
        raise ValueError('El cuerpo debe contener los campos del módulo.')
    result = {}
    for name, rule in fields.items():
        value = data.get(name, '' if rule == 'note' else None)
        if isinstance(value, str):
            value = value.strip()
        if isinstance(rule, tuple):
            valid = value in rule
        elif rule == 'id':
            valid = type(value) is int and 0 < value <= 2**53 - 1
        elif rule == 'weight':
            valid = type(value) in (int, float) and 0 < value <= 1000000 and math.isfinite(value)
        elif rule == 'date':
            try:
                valid = date.fromisoformat(value).isoformat() == value
            except (TypeError, ValueError):
                valid = False
        else:
            valid = isinstance(value, str) and (0 <= len(value) <= 500 if rule == 'note' else 1 <= len(value) <= 120)
        if not valid:
            raise ValueError(f'Campo inválido: {name}.')
        result[name] = value
    return result


def query(db, table, record_id, data, method, *, postgres=False):
    def execute(sql, args=()):
        return db.execute(sql.replace('?', '%s') if postgres else sql, args)
    if method != 'GET':
        execute('SELECT pg_advisory_xact_lock(612701)' if postgres else 'BEGIN IMMEDIATE')
    if record_id is not None:
        row = execute(f'SELECT * FROM {table} WHERE id = ?', (record_id,)).fetchone()
        if row is None:
            return 404, {'error': 'Registro no encontrado.'}
    if method == 'GET':
        if record_id is not None:
            return 200, dict(row)
        return 200, [dict(row) for row in execute(f'SELECT * FROM {table} ORDER BY id')]
    if method == 'DELETE':
        execute(f'DELETE FROM {table} WHERE id = ?', (record_id,))
        return 204, None

    if table == 'movimientos':
        lot = execute('SELECT fecha FROM lotes WHERE id = ?', (data['lote_id'],)).fetchone()
        if lot and data['fecha'] < lot['fecha']:
            raise ValueError('El movimiento debe ocurrir en la fecha del registro del lote o después.')
    if table == 'lotes' and record_id is not None:
        earlier = execute('SELECT 1 FROM movimientos WHERE lote_id = ? AND fecha < ?',
                             (record_id, data['fecha'])).fetchone()
        if earlier:
            raise ValueError('La fecha del lote es posterior a un movimiento existente.')

    if method == 'POST':
        columns = ', '.join(data)
        placeholders = ', '.join('?' for _ in data)
        returning = ' RETURNING id' if postgres else ''
        cursor = execute(f'INSERT INTO {table} ({columns}) VALUES ({placeholders}){returning}', tuple(data.values()))
        return 201, {'id': cursor.fetchone()['id'] if postgres else cursor.lastrowid, **data}
    assignments = ', '.join(f'{key} = ?' for key in data)
    execute(f'UPDATE {table} SET {assignments} WHERE id = ?', (*data.values(), record_id))
    return 200, {'id': record_id, **data}

