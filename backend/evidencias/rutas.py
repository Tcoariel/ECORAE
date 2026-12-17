"""Microservicio de archivos y evidencias.

Responsabilidad: validar, guardar en S3, mostrar con enlace firmado y eliminar evidencias (RN-07).
Es el único servicio con permiso sobre el bucket. Trazabilidad le pide guardar las fotos de llegada
y las actas de cierre por la ruta /interno/evidencias.
"""
from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse

from comun.clientes import solo_interno
from comun.consultas import buscar_dispositivo
from comun.db import conectar
from comun.sesion import Usuario
from evidencias import almacen

router = APIRouter()
MAX_BYTES = 5 * 1024 * 1024
FIRMAS = {'image/png': b'\x89PNG\r\n\x1a\n', 'image/jpeg': b'\xff\xd8\xff', 'application/pdf': b'%PDF-'}


def validar(nombre, tipo, datos):
    if len(datos) > MAX_BYTES:
        raise HTTPException(413, 'El archivo supera 5 MB.')
    firma = FIRMAS.get(tipo)
    if not firma or not datos.startswith(firma):
        raise HTTPException(415, 'Sube una imagen PNG o JPEG, o un PDF.')
    return (nombre or 'evidencia').replace('\\', '/').rsplit('/', 1)[-1][:180]


def guardar(dispositivo_id, transferencia_id, proposito, usuario_id, nombre, tipo, datos):
    """Fila en la base y objeto en S3. Si S3 falla, la transacción se deshace."""
    nombre = validar(nombre, tipo, datos)
    evidencia_id = uuid4()
    with conectar(usuario_id) as db:
        db.execute('INSERT INTO evidencia (id, dispositivo_id, transferencia_id, proposito, nombre, tipo, tamano, '
                   'subida_por) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)',
                   (evidencia_id, dispositivo_id, transferencia_id, proposito, nombre, tipo, len(datos), usuario_id))
        almacen.guardar(evidencia_id, datos, tipo)
    return evidencia_id


def borrar(evidencia_id):
    with conectar() as db:
        db.execute('DELETE FROM evidencia WHERE id = %s', (evidencia_id,))
    # El archivo se borra después del COMMIT: si la base falla, la evidencia sigue completa.
    almacen.borrar(evidencia_id)


def leer(archivo: UploadFile):
    return archivo.filename, archivo.content_type, archivo.file.read(MAX_BYTES + 1)


@router.post('/api/dispositivos/{dispositivo_id}/evidencias', status_code=201)
def subir_evidencia(dispositivo_id: int, usuario: Usuario, archivo: UploadFile = File(...),
                    proposito: Annotated[Literal['registro', 'evaluacion'], Form()] = 'registro'):
    with conectar() as db:
        d = buscar_dispositivo(db, dispositivo_id, usuario, bloquear=False)
    if d['estado'] == 'cerrado':
        raise HTTPException(400, 'El equipo ya está cerrado y no admite cambios.')
    if usuario['rol'] in ('operador', 'gestor', 'beneficiario') and d['centro_id'] != usuario['centro_id']:
        raise HTTPException(403, 'Solo puedes documentar equipos que están en tu centro.')
    return {'id': guardar(dispositivo_id, None, proposito, usuario['id'], *leer(archivo))}


def buscar_evidencia(db, evidencia_id, usuario):
    fila = db.execute('SELECT v.*, l.registrado_por, d.estado AS estado_dispositivo FROM evidencia v '
                      'JOIN dispositivo d ON d.id = v.dispositivo_id JOIN lote l ON l.id = d.lote_id '
                      'WHERE v.id = %s', (evidencia_id,)).fetchone()
    # RN-07: el generador solo ve evidencias de sus propios lotes.
    if not fila or (usuario['rol'] == 'generador' and fila['registrado_por'] != usuario['id']):
        raise HTTPException(404, 'Evidencia no encontrada.')
    return fila


@router.get('/api/evidencias/{evidencia_id}/archivo')
def ver_evidencia(evidencia_id: UUID, usuario: Usuario):
    with conectar() as db:
        v = buscar_evidencia(db, evidencia_id, usuario)
    if almacen.BUCKET:
        return {'url': almacen.enlace(evidencia_id, v['tipo'])}
    ruta = almacen.ruta_local(evidencia_id)
    if not ruta.exists():
        raise HTTPException(404, 'El archivo de la evidencia no existe.')
    return FileResponse(ruta, media_type=v['tipo'])


@router.delete('/api/evidencias/{evidencia_id}', status_code=204)
def borrar_evidencia(evidencia_id: UUID, usuario: Usuario):
    with conectar() as db:
        v = buscar_evidencia(db, evidencia_id, usuario)
    if v['subida_por'] != usuario['id'] and usuario['rol'] != 'admin':
        raise HTTPException(403, 'Solo quien subió la evidencia puede eliminarla.')
    if v['estado_dispositivo'] == 'cerrado':
        raise HTTPException(400, 'El equipo ya está cerrado y no admite cambios.')
    if v['proposito'] in ('transferencia', 'cierre'):
        raise HTTPException(400, 'Esta evidencia respalda una recepción o un cierre y no se elimina.')
    borrar(evidencia_id)


# --------------------------------------------------------------------------- rutas internas
@router.post('/interno/evidencias', status_code=201, include_in_schema=False, dependencies=[Depends(solo_interno)])
def guardar_interno(dispositivo_id: Annotated[int, Form()], usuario_id: Annotated[int, Form()],
                    proposito: Annotated[Literal['transferencia', 'cierre'], Form()],
                    transferencia_id: Annotated[int | None, Form()] = None, archivo: UploadFile = File(...)):
    return {'id': guardar(dispositivo_id, transferencia_id, proposito, usuario_id, *leer(archivo))}


@router.delete('/interno/evidencias/{evidencia_id}', status_code=204, include_in_schema=False,
               dependencies=[Depends(solo_interno)])
def borrar_interno(evidencia_id: UUID):
    borrar(evidencia_id)
