from comun.web import crear_app
from evidencias.rutas import router

app = crear_app('evidencias', router)
