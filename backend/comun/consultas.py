"""Consultas sobre la base compartida que usan varios servicios."""
from fastapi import HTTPException


def buscar_dispositivo(db, dispositivo_id, usuario, bloquear=True):
    bloqueo = ' FOR UPDATE OF d' if bloquear else ''
    fila = db.execute('SELECT d.*, l.registrado_por, c.nombre AS centro, c.tipo AS tipo_centro FROM dispositivo d '
                      'JOIN lote l ON l.id = d.lote_id LEFT JOIN centro c ON c.id = d.centro_id '
                      'WHERE d.id = %s' + bloqueo, (dispositivo_id,)).fetchone()
    if not fila or (usuario['rol'] == 'generador' and fila['registrado_por'] != usuario['id']):
        raise HTTPException(404, 'Dispositivo no encontrado.')
    return fila
