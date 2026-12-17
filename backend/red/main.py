from comun.web import crear_app
from red.rutas import router

app = crear_app('red', router)
