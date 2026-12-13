import base64
import binascii
from functools import lru_cache
import hashlib
import hmac
import logging
import os
from uuid import UUID, uuid4

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError
from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.responses import JSONResponse, RedirectResponse
import psycopg
from psycopg.rows import dict_row

MAX_BYTES = 5 * 1024 * 1024
TYPES = {
    'image/png': b'\x89PNG\r\n\x1a\n',
    'image/jpeg': b'\xff\xd8\xff',
    'application/pdf': b'%PDF-',
}
CONFIG = Config(connect_timeout=4, read_timeout=12, retries={'mode': 'standard', 'max_attempts': 2})


@lru_cache
def clients():
    session = boto3.Session(region_name=os.environ['AWS_REGION'])
    return (
        session.client('rds', config=CONFIG),
        session.client('s3', config=Config(
            signature_version='s3v4', connect_timeout=4, read_timeout=12,
            retries={'mode': 'standard', 'max_attempts': 2},
        )),
    )


def db_options():
    return {
        'host': os.environ['ECORAEE_DB_HOST'], 'port': 5432, 'dbname': 'ecoraee',
        'sslmode': 'verify-full', 'sslrootcert': os.environ['ECORAEE_DB_CA'],
        'connect_timeout': 5, 'row_factory': dict_row,
    }


def connect():
    options = db_options()
    token = clients()[0].generate_db_auth_token(
        DBHostname=options['host'], Port=options['port'], DBUsername='ecoraee_app',
    )
    return psycopg.connect(**options, user='ecoraee_app', password=token)


def evidence_key(lot, evidence):
    return f'lotes/{lot}/{evidence}'


def install(app):
    expected = os.environ['ECORAEE_AUTH_SHA256']
    bucket = os.environ['ECORAEE_EVIDENCE_BUCKET']
    router = APIRouter(prefix='/api', tags=['Evidencias'])

    @app.middleware('http')
    async def authenticate(request, call_next):
        if request.url.path.startswith('/api/') and request.url.path != '/api/openapi.json':
            auth = request.headers.get('Authorization', '').split()
            try:
                raw = base64.b64decode(auth[1], validate=True) if len(auth) == 2 and auth[0].lower() == 'basic' else b''
            except (ValueError, binascii.Error):
                raw = b''
            if not hmac.compare_digest(hashlib.sha256(raw).hexdigest(), expected):
                headers = {'Cache-Control': 'no-store'}
                if request.headers.get('X-EcoRAEE-UI') != '1':
                    headers['WWW-Authenticate'] = 'Basic realm="EcoRAEE", charset="UTF-8"'
                return JSONResponse(status_code=401, content={'error': 'Inicia sesión para operar EcoRAEE.'},
                                    headers=headers)
            if request.method == 'POST' and request.url.path.endswith('/evidencias'):
                length = request.headers.get('Content-Length', '')
                if not length.isascii() or not length.isdecimal() or len(length) > 8 or int(length) > MAX_BYTES + 65536:
                    return JSONResponse(status_code=413, content={'error': 'El archivo supera el máximo de 5 MiB.'})
        response = await call_next(request)
        if request.url.path.startswith('/api/'):
            response.headers['Cache-Control'] = 'no-store'
        return response

    @app.exception_handler(HTTPException)
    async def http_error(request, error):
        return JSONResponse(status_code=error.status_code, content={'error': error.detail},
                            headers=error.headers)

    @app.exception_handler(psycopg.IntegrityError)
    async def integrity_error(request, error):
        message = {
            '23505': 'Ya existe un lote con ese código.',
            '23503': 'La referencia no existe o el registro tiene dependencias.',
        }.get(error.sqlstate, 'La operación infringe una restricción de datos.')
        return JSONResponse(status_code=409, content={'error': message})

    @app.exception_handler(psycopg.Error)
    @app.exception_handler(ClientError)
    async def dependency_error(request, error):
        logging.error('Fallo de una dependencia de EcoRAEE (%s)', type(error).__name__)
        return JSONResponse(status_code=503, content={'error': 'El almacenamiento no está disponible.'})

    @router.get('/lotes/{lot}/evidencias')
    def list_evidence(lot: int):
        with connect() as db:
            require_lot(db, lot)
            rows = db.execute('SELECT id, nombre, tipo, tamano FROM evidencias WHERE lote_id = %s ORDER BY creado, id',
                              (lot,)).fetchall()
        return rows

    @router.post('/lotes/{lot}/evidencias', status_code=201)
    def upload_evidence(lot: int, archivo: UploadFile = File(...)):
        name = (archivo.filename or '').replace('\\', '/').rsplit('/', 1)[-1].strip()
        if not name or len(name) > 180 or any(ord(char) < 32 for char in name):
            raise HTTPException(400, 'Nombre de archivo inválido.')
        data = archivo.file.read(MAX_BYTES + 1)
        signature = TYPES.get(archivo.content_type)
        if len(data) > MAX_BYTES:
            raise HTTPException(413, 'El archivo supera el máximo de 5 MiB.')
        if not signature or not data.startswith(signature):
            raise HTTPException(415, 'Selecciona un PNG, JPEG o PDF válido.')
        evidence = uuid4()
        key = evidence_key(lot, evidence)
        s3 = clients()[1]
        with connect() as db:
            db.execute('SELECT pg_advisory_xact_lock(612701)')
            require_lot(db, lot)
            db.execute('INSERT INTO evidencias (id, lote_id, nombre, tipo, tamano) VALUES (%s, %s, %s, %s, %s)',
                       (evidence, lot, name, archivo.content_type, len(data)))
            s3.put_object(Bucket=bucket, Key=key, Body=data, ContentType=archivo.content_type,
                          ServerSideEncryption='AES256', CacheControl='private, no-store')
        return {'id': evidence, 'nombre': name, 'tipo': archivo.content_type, 'tamano': len(data)}

    @router.get('/lotes/{lot}/evidencias/{evidence}')
    def read_evidence(lot: int, evidence: UUID, enlace: bool = False):
        if not 0 < lot <= 2**53 - 1:
            raise HTTPException(404, 'Lote no encontrado.')
        with connect() as db:
            row = db.execute('SELECT tipo FROM evidencias WHERE lote_id = %s AND id = %s',
                             (lot, evidence)).fetchone()
        if row is None:
            raise HTTPException(404, 'Evidencia no encontrada.')
        url = clients()[1].generate_presigned_url('get_object', Params={
            'Bucket': bucket, 'Key': evidence_key(lot, evidence),
            'ResponseContentDisposition': 'attachment' if row['tipo'] == 'application/pdf' else 'inline',
        }, ExpiresIn=120)
        if enlace:
            return {"url": url}
        return RedirectResponse(url, status_code=303)

    @router.delete('/lotes/{lot}/evidencias/{evidence}', status_code=204)
    def delete_evidence(lot: int, evidence: UUID):
        if not 0 < lot <= 2**53 - 1:
            raise HTTPException(404, 'Lote no encontrado.')
        with connect() as db:
            db.execute('SELECT pg_advisory_xact_lock(612701)')
            row = db.execute('DELETE FROM evidencias WHERE lote_id = %s AND id = %s RETURNING id',
                             (lot, evidence)).fetchone()
            if row is None:
                raise HTTPException(404, 'Evidencia no encontrada.')
            clients()[1].delete_object(Bucket=bucket, Key=evidence_key(lot, evidence))

    app.include_router(router)


def require_lot(db, lot):
    if not 0 < lot <= 2**53 - 1 or db.execute('SELECT 1 FROM lotes WHERE id = %s', (lot,)).fetchone() is None:
        raise HTTPException(404, 'Lote no encontrado.')

