"""Sesión y roles. Cada microservicio valida el token preguntando al servicio de autenticación."""
from typing import Annotated

from fastapi import Depends, Header, HTTPException

from comun import clientes
from comun.db import conectar
from comun.seguridad import hash_token


def buscar_sesion(token):
    """Usuario de una sesión vigente, o None. Lo usa el servicio auth (y el modo local)."""
    with conectar() as db:
        return db.execute(
            'SELECT u.id, u.usuario, u.nombre, u.rol, u.centro_id, c.nombre AS centro, c.tipo AS tipo_centro '
            'FROM sesion s JOIN usuario u ON u.id = s.usuario_id LEFT JOIN centro c ON c.id = u.centro_id '
            'WHERE s.token_hash = %s AND s.expira > now() AND u.activo',
            (hash_token(token),)).fetchone()


def usuario_actual(authorization: Annotated[str, Header()] = ''):
    if not authorization.startswith('Bearer '):
        raise HTTPException(401, 'Inicia sesión para continuar.')
    usuario = clientes.validar_sesion(authorization[7:])
    if not usuario:
        raise HTTPException(401, 'Tu sesión terminó. Inicia sesión otra vez.')
    return usuario


Usuario = Annotated[dict, Depends(usuario_actual)]


def exigir(usuario, *roles):
    if usuario['rol'] not in roles and usuario['rol'] != 'admin':
        raise HTTPException(403, 'Tu rol no permite esta acción.')
