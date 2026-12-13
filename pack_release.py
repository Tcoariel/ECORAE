"""Build the SSM bootstrap payload without embedding access credentials."""
import base64
import io
from pathlib import Path
import sys
import tarfile

ROOT = Path(__file__).resolve().parent
BACKEND = ('main.py', 'database.py', 'cloud_runtime.py', 'bootstrap.py',
           'schema.sql', 'postgres.sql', 'requirements.txt')

def release(migration):
    memory = io.BytesIO()
    with tarfile.open(fileobj=memory, mode='w:gz') as archive:
        for file in BACKEND:
            archive.add(ROOT / 'app' / file, arcname=file, recursive=False)
        archive.add(ROOT / 'install.sh', arcname='install.sh', recursive=False)
        if migration:
            archive.add(migration, arcname='migration.json', recursive=False)
    return base64.b64encode(memory.getvalue()).decode('ascii')

if __name__ == '__main__':
    print(release(Path(sys.argv[1]) if len(sys.argv) > 1 else None))

