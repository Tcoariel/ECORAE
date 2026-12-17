from comun.web import crear_app
from trazabilidad.rutas import router

app = crear_app('trazabilidad', router)
