"""Piezas comunes de cada microservicio: manejo de errores, log por petición y chequeo de salud."""
from datetime import datetime
import logging
import os

from fastapi import FastAPI
from fastapi.exceptions import HTTPException
from fastapi.responses import JSONResponse
import psycopg

logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(message)s')
logging.getLogger('httpx').setLevel(logging.WARNING)
log = logging.getLogger('ecoraee')
VERSION = os.getenv('ECORAEE_VERSION', 'local')


def crear_app(servicio, *routers, docs=None):
    """docs: ruta de Swagger. Por defecto /api/<servicio>/docs, para verlo a través del ALB."""
    docs = docs or f'/api/{servicio}/docs'
    app = FastAPI(title=f'EcoRAEE Cloud · {servicio}', version=VERSION,
                  docs_url=docs, openapi_url=docs.rsplit('/', 1)[0] + '/openapi.json')

    @app.exception_handler(psycopg.errors.RaiseException)
    async def regla_de_negocio(request, error):
        return JSONResponse(status_code=400, content={'error': error.diag.message_primary})

    @app.exception_handler(psycopg.errors.UniqueViolation)
    async def duplicado(request, error):
        return JSONResponse(status_code=409, content={'error': 'Ya existe un registro con ese código.'})

    @app.exception_handler(psycopg.errors.ForeignKeyViolation)
    async def referencia(request, error):
        return JSONResponse(status_code=409, content={'error': 'El registro está relacionado con otros datos.'})

    @app.exception_handler(psycopg.errors.CheckViolation)
    async def restriccion(request, error):
        return JSONResponse(status_code=400, content={'error': 'Los datos no cumplen las reglas del sistema.'})

    @app.exception_handler(HTTPException)
    async def http_error(request, error):
        return JSONResponse(status_code=error.status_code, content={'error': error.detail})

    @app.middleware('http')
    async def registrar(request, call_next):
        inicio = datetime.now()
        try:
            respuesta = await call_next(request)
        except Exception:
            # CloudWatch cuenta las líneas con "status=5" para la alarma de errores.
            log.exception('servicio=%s %s %s status=500', servicio, request.method, request.url.path)
            return JSONResponse(status_code=500, content={'error': 'Error interno. Intenta de nuevo en unos minutos.'})
        if request.url.path.startswith(('/api/', '/interno/')):
            respuesta.headers['Cache-Control'] = 'no-store'
            ms = (datetime.now() - inicio).total_seconds() * 1000
            log.info('servicio=%s %s %s status=%s %.0fms', servicio, request.method, request.url.path,
                     respuesta.status_code, ms)
        return respuesta

    @app.get('/salud', include_in_schema=False)
    def salud():
        """Chequeo del balanceador (target group): el proceso responde."""
        return {'servicio': servicio, 'version': VERSION, 'ok': True}

    for router in routers:
        app.include_router(router)
    return app
