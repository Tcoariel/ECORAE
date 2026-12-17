"""Los cuatro microservicios en un solo proceso, para desarrollo y pruebas (run_local.py, test_api.py).

Las llamadas entre servicios se resuelven en memoria. Para probarlos como contenedores separados,
con el mismo enrutamiento por ruta que el ALB, usa docker-compose (ver backend/README.md).
"""
from pathlib import Path

from fastapi.responses import FileResponse

from auth.rutas import router as auth
from comun import clientes
from comun.db import EN_NUBE
from comun.web import crear_app
from evidencias import rutas as evidencias
from red.rutas import router as red
from trazabilidad.rutas import router as trazabilidad

clientes.registrar_local('guardar_evidencia', evidencias.guardar)
clientes.registrar_local('borrar_evidencia', evidencias.borrar)

app = crear_app('local', auth, trazabilidad, evidencias.router, red, docs='/api/docs')

if not EN_NUBE:
    DIST = Path(__file__).resolve().parent.parent / 'frontend'

    @app.get('/{ruta:path}', include_in_schema=False)
    def frontend(ruta: str):
        archivo = (DIST / ruta).resolve()
        if not (ruta and archivo.is_file() and DIST in archivo.parents):
            archivo = DIST / 'index.html'
        # En local se revalida siempre, para ver los cambios del frontend sin limpiar la caché.
        return FileResponse(archivo, headers={'Cache-Control': 'no-cache'})
