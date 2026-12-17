from auth.rutas import router
from comun.web import crear_app

app = crear_app('auth', router)
