from contextlib import asynccontextmanager, closing
from datetime import date
import logging
import os
from pathlib import Path
import sqlite3
from typing import Annotated, Literal

from fastapi import APIRouter, FastAPI, Path as PathParam, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from database import ROOT, connect, initialize, query, validate

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
Identifier = Annotated[int, Field(strict=True, gt=0, le=2**53 - 1)]
PathIdentifier = Annotated[int, PathParam(gt=0, le=2**53 - 1)]
Date = Annotated[date, Field(description='Fecha en formato AAAA-MM-DD')]


class Input(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)


class Actor(Input):
    nombre: Text
    tipo: Literal['Generador', 'Acopio', 'Transportista', 'Gestor']
    municipio: Text


class Lote(Input):
    codigo: Text
    categoria: Literal['Computo', 'Pantallas', 'Telefonia', 'Otros']
    peso_kg: Annotated[float, Field(strict=True, gt=0, le=1000000, allow_inf_nan=False)]
    actor_id: Identifier
    fecha: Date


class Movimiento(Input):
    lote_id: Identifier
    actor_id: Identifier
    etapa: Literal['Recoleccion', 'Transporte', 'Acopio', 'Valorizacion', 'Disposicion final']
    fecha: Date
    nota: Annotated[str, Field(max_length=500)] = ''


def create_app(db_path: Path | None = None):
    path = db_path or ROOT / 'data' / 'ecoraee.sqlite3'
    cloud = db_path is None and bool(os.getenv('ECORAEE_DB_HOST'))
    if cloud:
        import cloud_runtime


    @asynccontextmanager
    async def lifespan(app):
        if cloud:
            with cloud_runtime.connect() as db:
                db.execute('SELECT 1')
        else:
            initialize(path)
        yield

    app = FastAPI(
        title='EcoRAEE Cloud',
        description='API de actores, lotes y trazabilidad de RAEE.',
        version='2.0.0',
        openapi_url="/api/openapi.json" if cloud else "/openapi.json",
        docs_url=None,
        redoc_url=None,
        lifespan=lifespan,
    )

    @app.exception_handler(RequestValidationError)
    async def invalid_request(request, error):
        messages = [
            '.'.join(str(part) for part in item['loc']) + ': ' + item['msg']
            for item in error.errors()
        ]
        return JSONResponse(status_code=422, content={'error': ' | '.join(messages)})

    @app.exception_handler(ValueError)
    async def invalid_business_data(request, error):
        return JSONResponse(status_code=400, content={'error': str(error)})

    @app.exception_handler(sqlite3.IntegrityError)
    async def integrity_error(request, error):
        message = {
            'SQLITE_CONSTRAINT_UNIQUE': 'Ya existe un lote con ese código.',
            'SQLITE_CONSTRAINT_FOREIGNKEY': 'La referencia no existe o el registro tiene dependencias.',
        }.get(error.sqlite_errorname, 'La operación infringe una restricción de datos.')
        return JSONResponse(status_code=409, content={'error': message})

    @app.exception_handler(sqlite3.Error)
    async def database_error(request, error):
        logging.exception('Error de SQLite', exc_info=error)
        return JSONResponse(status_code=500, content={'error': 'No se pudo completar la operación en la base de datos.'})

    def execute(table, method, record_id=None, data=None):
        if cloud:
            with cloud_runtime.connect() as db:
                status, payload = query(db, table, record_id, data, method, postgres=True)
        else:
            with closing(connect(path)) as db, db:
                status, payload = query(db, table, record_id, data, method)
        if status == 204:
            return Response(status_code=204)
        return JSONResponse(status_code=status, content=payload)

    def register_module(table, model):
        router = APIRouter(prefix='/api/' + table, tags=[table])

        @router.get('', name='Listar ' + table)
        def list_records():
            return execute(table, 'GET')

        @router.get('/{record_id}', name='Consultar ' + table)
        def get_record(record_id: PathIdentifier):
            return execute(table, 'GET', record_id)

        @router.post('', status_code=201, name='Crear ' + table)
        def create_record(payload: model):
            data = validate(table, payload.model_dump(mode='json'))
            return execute(table, 'POST', data=data)

        @router.put('/{record_id}', name='Actualizar ' + table)
        def update_record(record_id: PathIdentifier, payload: model):
            data = validate(table, payload.model_dump(mode='json'))
            return execute(table, 'PUT', record_id, data)

        @router.delete('/{record_id}', status_code=204, name='Eliminar ' + table)
        def delete_record(record_id: PathIdentifier):
            return execute(table, 'DELETE', record_id)

        app.include_router(router)

    register_module('actores', Actor)
    register_module('lotes', Lote)
    register_module('movimientos', Movimiento)

    @app.get('/', include_in_schema=False)
    def index():
        return FileResponse(ROOT / 'dist' / 'index.html')

    @app.get('/app.js', include_in_schema=False)
    def javascript():
        return FileResponse(ROOT / 'dist' / 'app.js', media_type='text/javascript')

    @app.get('/style.css', include_in_schema=False)
    def stylesheet():
        return FileResponse(ROOT / 'dist' / 'style.css', media_type='text/css')

    @app.get('/docs.html', include_in_schema=False)
    @app.get('/docs', include_in_schema=False)
    def documentation():
        return FileResponse(ROOT / 'dist' / 'docs.html')

    if cloud:
        cloud_runtime.install(app)

    return app


app = create_app()

