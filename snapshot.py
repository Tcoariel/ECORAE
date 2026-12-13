import json
from pathlib import Path
import sqlite3
import sys

def main():
    source = Path(sys.argv[1]).resolve()
    target = Path(sys.argv[2])
    with sqlite3.connect(source.as_uri() + '?mode=ro', uri=True) as db:
        db.row_factory = sqlite3.Row
        db.execute('BEGIN')
        if db.execute('PRAGMA integrity_check').fetchone()[0] != 'ok' or db.execute('PRAGMA foreign_key_check').fetchone():
            raise SystemExit('La base SQLite no pasó las comprobaciones de integridad.')
        tables = {table: [dict(row) for row in db.execute(f'SELECT * FROM {table} ORDER BY id')]
                  for table in ('actores', 'lotes', 'movimientos')}
        sequences = dict(db.execute('SELECT name, seq FROM sqlite_sequence'))
        target.write_text(json.dumps({'tables': tables, 'sequences': sequences}), encoding='utf-8')
        print({table: len(rows) for table, rows in tables.items()})

if __name__ == '__main__':
    main()

