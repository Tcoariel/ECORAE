"""Comunicación entre microservicios por HTTP (en AWS, nombres DNS de Cloud Map).

Variables:
  ECORAEE_AUTH_URL        p. ej. http://auth.ecoraee.local:8000
  ECORAEE_EVIDENCIAS_URL  p. ej. http://evidencias.ecoraee.local:8000
  ECORAEE_TOKEN_INTERNO   secreto compartido para las rutas /interno (Secrets Manager)

Sin URL (modo local de un solo proceso y pruebas), la llamada se resuelve dentro del mismo proceso.
"""
import hmac
import logging
import os
from typing import Annotated
from uuid import UUID

from fastapi import Header, HTTPException
import httpx

log = logging.getLogger('ecoraee')
AUTH_URL = os.getenv('ECORAEE_AUTH_URL', '')
EVIDENCIAS_URL = os.getenv('ECORAEE_EVIDENCIAS_URL', '')
TOKEN_INTERNO = os.getenv('ECORAEE_TOKEN_INTERNO', '')
_locales = {}
_http = httpx.Client(timeout=httpx.Timeout(8.0, connect=3.0))


def registrar_local(nombre, funcion):
    """Modo local: run_local.py y las pruebas registran aquí las funciones de los otros servicios."""
    _locales[nombre] = funcion


def solo_interno(x_token_interno: Annotated[str, Header()] = ''):
    """Protege las rutas /interno: el ALB no las publica y además exigen el secreto compartido."""
    if not TOKEN_INTERNO or not hmac.compare_digest(x_token_interno, TOKEN_INTERNO):
        raise HTTPException(403, 'Ruta interna.')


def _pedir(servicio, base, metodo, ruta, **opciones):
    cabeceras = {'X-Token-Interno': TOKEN_INTERNO, **opciones.pop('headers', {})}
    try:
        respuesta = _http.request(metodo, base + ruta, headers=cabeceras, **opciones)
    except httpx.HTTPError as error:
        log.error('servicio=%s ruta=%s error de comunicación: %s', servicio, ruta, error)
        raise HTTPException(503, f'El servicio de {servicio} no responde. Intenta de nuevo en unos minutos.')
    if respuesta.status_code >= 500:
        log.error('servicio=%s ruta=%s respondió %s', servicio, ruta, respuesta.status_code)
        raise HTTPException(503, f'El servicio de {servicio} tuvo un problema. Intenta de nuevo en unos minutos.')
    return respuesta


def _error(respuesta):
    try:
        return respuesta.json().get('error', 'No se pudo completar la operación.')
    except ValueError:
        return 'No se pudo completar la operación.'


# --------------------------------------------------------------------------- auth
def validar_sesion(token):
    if not AUTH_URL:
        from comun.sesion import buscar_sesion
        return buscar_sesion(token)
    r = _pedir('autenticación', AUTH_URL, 'GET', '/interno/sesion', headers={'Authorization': 'Bearer ' + token})
    if r.status_code == 401:
        return None
    if r.status_code != 200:
        raise HTTPException(503, 'No se pudo validar la sesión.')
    return r.json()


# --------------------------------------------------------------------------- evidencias
def guardar_evidencia(dispositivo_id, archivo, proposito, usuario_id, transferencia_id=None, max_bytes=5 * 1024 * 1024):
    """Pide al servicio de evidencias que guarde el archivo (S3 + fila). Devuelve el UUID de la evidencia."""
    datos = archivo.file.read(max_bytes + 1)
    nombre, tipo = archivo.filename or 'evidencia', archivo.content_type or ''
    if not EVIDENCIAS_URL:
        return _locales['guardar_evidencia'](dispositivo_id, transferencia_id, proposito, usuario_id, nombre, tipo, datos)
    campos = {'dispositivo_id': dispositivo_id, 'proposito': proposito, 'usuario_id': usuario_id}
    if transferencia_id is not None:
        campos['transferencia_id'] = transferencia_id
    r = _pedir('evidencias', EVIDENCIAS_URL, 'POST', '/interno/evidencias', data=campos,
               files={'archivo': (nombre, datos, tipo)})
    if r.status_code != 201:
        raise HTTPException(r.status_code, _error(r))
    return UUID(r.json()['id'])


def borrar_evidencia(evidencia_id):
    """Compensación: si el paso siguiente falla, la evidencia guardada se elimina."""
    if not EVIDENCIAS_URL:
        return _locales['borrar_evidencia'](evidencia_id)
    r = _pedir('evidencias', EVIDENCIAS_URL, 'DELETE', f'/interno/evidencias/{evidencia_id}')
    if r.status_code not in (204, 404):
        raise HTTPException(503, _error(r))


def con_compensacion(evidencia_id, paso):
    """Ejecuta el paso en la base; si falla, deshace la evidencia en el otro servicio (patrón saga)."""
    try:
        return paso()
    except Exception:
        try:
            borrar_evidencia(evidencia_id)
        except Exception:
            log.exception('compensacion_fallida evidencia=%s', evidencia_id)
        raise
