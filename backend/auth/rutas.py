"""Microservicio de usuarios y autenticación.

Responsabilidad: iniciar y cerrar sesión, y validar tokens para los demás servicios (RF-INT-01).
"""
from datetime import datetime, timedelta, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, Field

from comun.clientes import solo_interno
from comun.db import conectar
from comun.seguridad import hash_token, nuevo_token, verificar_clave
from comun.sesion import Usuario, buscar_sesion

router = APIRouter()


class Login(BaseModel):
    usuario: str = Field(min_length=1, max_length=40)
    clave: str = Field(min_length=1, max_length=200)


@router.post('/api/login')
def login(datos: Login):
    with conectar() as db:
        fila = db.execute('SELECT id, clave_hash FROM usuario WHERE usuario = %s AND activo',
                          (datos.usuario.strip().lower(),)).fetchone()
        if not fila or not verificar_clave(datos.clave, fila['clave_hash']):
            raise HTTPException(401, 'Usuario o contraseña incorrectos.')
        token, token_hash = nuevo_token()
        db.execute('DELETE FROM sesion WHERE expira < now()')
        db.execute('INSERT INTO sesion VALUES (%s, %s, %s)',
                   (token_hash, fila['id'], datetime.now(timezone.utc) + timedelta(hours=8)))
    return {'token': token}


@router.post('/api/logout', status_code=204)
def logout(authorization: Annotated[str, Header()] = ''):
    with conectar() as db:
        db.execute('DELETE FROM sesion WHERE token_hash = %s', (hash_token(authorization[7:]),))


@router.get('/api/yo')
def yo(usuario: Usuario):
    return usuario


@router.get('/interno/sesion', include_in_schema=False, dependencies=[Depends(solo_interno)])
def sesion_interna(authorization: Annotated[str, Header()] = ''):
    """Lo llaman trazabilidad, evidencias y red en cada petición para saber quién es el usuario."""
    usuario = buscar_sesion(authorization[7:]) if authorization.startswith('Bearer ') else None
    if not usuario:
        raise HTTPException(401, 'Sesión no válida.')
    return usuario
