"""Microservicio de trazabilidad: lotes, dispositivos, evaluaciones, transferencias y cierre.

Matriz de acceso por rol (RF-INT-01):
  generador     registra lotes y ve sus dispositivos
  operador      recibe lotes en su centro de acopio y transferencias que llegan a su centro
  tecnico       evalúa y clasifica dispositivos (RN-02)
  coordinador   autoriza transferencias, ejecuta el flujo máximo y cierra trazabilidad
  gestor        recibe en su centro, registra el tratamiento y cierra trazabilidad
  beneficiario  recibe equipos reacondicionados
  admin         consulta todo (incluida la auditoría) y puede ejecutar cualquier acción como soporte

Las fotos de llegada y las actas de cierre las guarda el servicio de evidencias. Si después la base
rechaza la operación, se pide a evidencias que la elimine (compensación).
"""
from typing import Literal

from fastapi import APIRouter, File, HTTPException, UploadFile
from pydantic import BaseModel, Field

from comun import clientes
from comun.consultas import buscar_dispositivo
from comun.db import conectar
from comun.sesion import Usuario, exigir

router = APIRouter()

# Destinos permitidos por clasificación (RN-04), del más recomendado al menos.
DESTINOS = {
    'reutilizable': ['beneficiario', 'reacondicionamiento', 'reciclaje', 'acopio'],
    'reparable': ['reacondicionamiento', 'beneficiario', 'reciclaje', 'acopio'],
    'reciclable': ['reciclaje', 'acopio'],
    'no_recuperable': ['disposicion', 'acopio'],
}
ESTADO_POR_DESTINO = {'reacondicionamiento': 'en_reacondicionamiento', 'reciclaje': 'en_reciclaje',
                      'disposicion': 'en_disposicion', 'beneficiario': 'asignado'}


# --------------------------------------------------------------------------- consultas generales
@router.get('/api/resumen')
def resumen(usuario: Usuario):
    with conectar() as db:
        return {
            'indicadores': db.execute('SELECT * FROM v_indicadores').fetchone(),
            'inventario': db.execute('SELECT * FROM v_inventario ORDER BY id').fetchall(),
            'por_estado': db.execute(
                'SELECT e.codigo, e.nombre, count(d.id) AS total FROM estado e '
                'LEFT JOIN dispositivo d ON d.estado = e.codigo GROUP BY e.codigo ORDER BY e.orden').fetchall(),
        }


@router.get('/api/auditoria')
def auditoria(usuario: Usuario):
    exigir(usuario, 'admin')
    with conectar() as db:
        return db.execute('SELECT a.*, u.nombre AS usuario FROM auditoria a LEFT JOIN usuario u '
                          'ON u.id = a.usuario_id ORDER BY a.id DESC LIMIT 100').fetchall()


# --------------------------------------------------------------------------- lotes
class NuevoDispositivo(BaseModel):
    codigo: str = Field(pattern=r'^[A-Za-z0-9-]{3,40}$')
    categoria: Literal['computo', 'pantallas', 'telefonia', 'otros']
    descripcion: str = Field(default='', max_length=200)
    peso_kg: float = Field(gt=0, le=5000)


class NuevoLote(BaseModel):
    codigo: str = Field(pattern=r'^[A-Za-z0-9-]{3,40}$')
    generador: str = Field(min_length=1, max_length=120)
    dispositivos: list[NuevoDispositivo] = Field(min_length=1, max_length=200)


@router.get('/api/lotes')
def lotes(usuario: Usuario):
    filtro = 'WHERE l.registrado_por = %s' if usuario['rol'] == 'generador' else ''
    with conectar() as db:
        return db.execute(
            'SELECT l.*, count(d.id) AS dispositivos, coalesce(sum(d.peso_kg), 0) AS peso_kg, '
            "count(d.id) FILTER (WHERE d.estado = 'registrado') AS por_recibir "
            f'FROM lote l LEFT JOIN dispositivo d ON d.lote_id = l.id {filtro} '
            'GROUP BY l.id ORDER BY l.id DESC', (usuario['id'],) if filtro else ()).fetchall()


@router.post('/api/lotes', status_code=201)
def crear_lote(datos: NuevoLote, usuario: Usuario):
    exigir(usuario, 'generador')
    with conectar(usuario['id']) as db:
        lote_id = db.execute('INSERT INTO lote (codigo, generador, registrado_por) VALUES (%s, %s, %s) RETURNING id',
                             (datos.codigo.upper(), datos.generador.strip(), usuario['id'])).fetchone()['id']
        for d in datos.dispositivos:
            db.execute('INSERT INTO dispositivo (codigo, lote_id, categoria, descripcion, peso_kg) '
                       'VALUES (%s, %s, %s, %s, %s)',
                       (d.codigo.upper(), lote_id, d.categoria, d.descripcion.strip(), d.peso_kg))
    return {'id': lote_id}


@router.post('/api/lotes/{lote_id}/recibir')
def recibir_lote(lote_id: int, usuario: Usuario):
    exigir(usuario, 'operador')
    if usuario['tipo_centro'] != 'acopio':
        raise HTTPException(400, 'Los lotes se reciben en un centro de acopio.')
    with conectar(usuario['id']) as db:
        filas = db.execute("UPDATE dispositivo SET estado = 'recolectado', centro_id = %s "
                           "WHERE lote_id = %s AND estado = 'registrado' RETURNING id",
                           (usuario['centro_id'], lote_id)).fetchall()
    if not filas:
        raise HTTPException(400, 'El lote no tiene equipos pendientes de recibir.')
    return {'recibidos': len(filas)}


# --------------------------------------------------------------------------- dispositivos
@router.get('/api/dispositivos')
def dispositivos(usuario: Usuario, estado: str | None = None):
    condiciones, valores = [], []
    if estado:
        condiciones.append('d.estado = %s')
        valores.append(estado)
    if usuario['rol'] == 'generador':
        condiciones.append('l.registrado_por = %s')
        valores.append(usuario['id'])
    donde = ('WHERE ' + ' AND '.join(condiciones)) if condiciones else ''
    with conectar() as db:
        return db.execute(
            'SELECT d.*, l.codigo AS lote, c.nombre AS centro, c.tipo AS tipo_centro, e.nombre AS estado_nombre, '
            '(SELECT count(*) FROM evidencia v WHERE v.dispositivo_id = d.id) AS evidencias '
            'FROM dispositivo d JOIN lote l ON l.id = d.lote_id JOIN estado e ON e.codigo = d.estado '
            f'LEFT JOIN centro c ON c.id = d.centro_id {donde} ORDER BY d.id', valores).fetchall()


@router.get('/api/dispositivos/{dispositivo_id}')
def detalle(dispositivo_id: int, usuario: Usuario):
    with conectar() as db:
        d = buscar_dispositivo(db, dispositivo_id, usuario, bloquear=False)
        return {
            'dispositivo': d,
            'historial': db.execute('SELECT * FROM v_trazabilidad WHERE dispositivo_id = %s ORDER BY fecha',
                                    (dispositivo_id,)).fetchall(),
            'evaluaciones': db.execute('SELECT e.*, u.nombre AS tecnico FROM evaluacion e JOIN usuario u '
                                       'ON u.id = e.tecnico_id WHERE dispositivo_id = %s ORDER BY fecha',
                                       (dispositivo_id,)).fetchall(),
            'evidencias': db.execute('SELECT v.*, u.nombre AS autor FROM evidencia v JOIN usuario u '
                                     'ON u.id = v.subida_por WHERE dispositivo_id = %s ORDER BY fecha',
                                     (dispositivo_id,)).fetchall(),
            'destinos': destinos_posibles(db, d),
        }


def traslado_abierto(db, dispositivo_id):
    return db.execute("SELECT 1 FROM transferencia WHERE dispositivo_id = %s AND estado = 'en_transito'",
                      (dispositivo_id,)).fetchone() is not None


def destinos_posibles(db, d):
    """Centros a los que el coordinador puede enviar el dispositivo (RN-04)."""
    if d['estado'] not in ('recolectado', 'evaluado', 'en_reacondicionamiento') or not d['centro_id']:
        return []
    if traslado_abierto(db, d['id']):
        return []
    filas = db.execute('SELECT c.id, c.nombre, c.tipo, capacidad_disponible(a.id) AS disponible_kg '
                       'FROM arista a JOIN centro c ON c.id = a.destino_id WHERE a.origen_id = %s',
                       (d['centro_id'],)).fetchall()
    permitidos = DESTINOS.get(d['clasificacion'], ['acopio'])
    resultado = []
    for c in filas:
        if c['tipo'] not in permitidos:
            continue
        objetivo = ESTADO_POR_DESTINO.get(c['tipo'])
        if objetivo and not db.execute('SELECT 1 FROM transicion WHERE desde = %s AND hacia = %s',
                                       (d['estado'], objetivo)).fetchone():
            continue
        resultado.append(c)
    return sorted(resultado, key=lambda c: permitidos.index(c['tipo']))


class Evaluacion(BaseModel):
    condicion: Literal['funcional', 'falla_menor', 'falla_mayor', 'inservible']
    clasificacion: Literal['reutilizable', 'reparable', 'reciclable', 'no_recuperable']
    # RN-09 (Innovación): qué pasó con los datos del donante. Obligatorio, sin valor por defecto.
    borrado_datos: Literal['borrado_seguro', 'sin_almacenamiento', 'destruccion_en_planta']
    nota: str = Field(default='', max_length=500)


@router.post('/api/dispositivos/{dispositivo_id}/evaluaciones', status_code=201)
def evaluar(dispositivo_id: int, datos: Evaluacion, usuario: Usuario):
    exigir(usuario, 'tecnico')
    with conectar(usuario['id']) as db:
        buscar_dispositivo(db, dispositivo_id, usuario)
        if traslado_abierto(db, dispositivo_id):
            raise HTTPException(400, 'El equipo está en camino; evalúalo cuando llegue a su destino.')
        if datos.borrado_datos == 'destruccion_en_planta' and datos.clasificacion in ('reutilizable', 'reparable'):
            raise HTTPException(400, 'Un equipo que se va a reutilizar o reparar debe salir con los datos borrados '
                                     '(RN-09). Borra el disco o indica que no tiene almacenamiento.')
        db.execute('INSERT INTO evaluacion (dispositivo_id, tecnico_id, condicion, clasificacion, borrado_datos, nota) '
                   'VALUES (%s, %s, %s, %s, %s, %s)',
                   (dispositivo_id, usuario['id'], datos.condicion, datos.clasificacion, datos.borrado_datos,
                    datos.nota.strip()))
    return {'ok': True}


class Envio(BaseModel):
    destino_id: int


@router.post('/api/dispositivos/{dispositivo_id}/transferencias', status_code=201)
def transferir(dispositivo_id: int, datos: Envio, usuario: Usuario):
    exigir(usuario, 'coordinador')
    with conectar(usuario['id']) as db:
        d = buscar_dispositivo(db, dispositivo_id, usuario)
        if datos.destino_id not in {c['id'] for c in destinos_posibles(db, d)}:
            raise HTTPException(400, 'Ese destino no está permitido para este equipo (RN-04).')
        arista = db.execute('SELECT id FROM arista WHERE origen_id = %s AND destino_id = %s',
                            (d['centro_id'], datos.destino_id)).fetchone()
        fila = db.execute('INSERT INTO transferencia (dispositivo_id, arista_id, peso_kg, autorizada_por) '
                          'VALUES (%s, %s, %s, %s) RETURNING id',
                          (dispositivo_id, arista['id'], d['peso_kg'], usuario['id'])).fetchone()
    return fila


@router.get('/api/transferencias')
def transferencias(usuario: Usuario):
    filtro, valores = '', ()
    if usuario['rol'] in ('operador', 'gestor', 'beneficiario'):
        filtro, valores = 'WHERE a.destino_id = %s', (usuario['centro_id'],)
    elif usuario['rol'] == 'generador':
        filtro, valores = 'WHERE l.registrado_por = %s', (usuario['id'],)
    with conectar() as db:
        return db.execute(
            'SELECT t.*, d.codigo, d.descripcion, o.nombre AS origen, c.nombre AS destino '
            'FROM transferencia t JOIN dispositivo d ON d.id = t.dispositivo_id JOIN lote l ON l.id = d.lote_id '
            'JOIN arista a ON a.id = t.arista_id JOIN centro o ON o.id = a.origen_id '
            f'JOIN centro c ON c.id = a.destino_id {filtro} ORDER BY t.estado DESC, t.salida DESC', valores).fetchall()


@router.post('/api/transferencias/{transferencia_id}/recibir')
def recibir_transferencia(transferencia_id: int, usuario: Usuario, archivo: UploadFile = File(...)):
    """RN-03 y RN-06: llegada con foto. La foto la guarda el servicio de evidencias."""
    exigir(usuario, 'operador', 'gestor', 'beneficiario')
    with conectar() as db:
        t = db.execute('SELECT dispositivo_id FROM transferencia WHERE id = %s', (transferencia_id,)).fetchone()
    if not t:
        raise HTTPException(404, 'Transferencia no encontrada.')
    evidencia_id = clientes.guardar_evidencia(t['dispositivo_id'], archivo, 'transferencia', usuario['id'],
                                              transferencia_id)

    def confirmar():
        with conectar(usuario['id']) as db:
            db.execute('SELECT recibir_transferencia(%s, %s)', (transferencia_id, usuario['id']))
    clientes.con_compensacion(evidencia_id, confirmar)
    return {'ok': True}


@router.post('/api/dispositivos/{dispositivo_id}/valorizar')
def valorizar(dispositivo_id: int, usuario: Usuario):
    exigir(usuario, 'gestor')
    with conectar(usuario['id']) as db:
        d = buscar_dispositivo(db, dispositivo_id, usuario)
        if d['estado'] != 'en_reciclaje' or d['centro_id'] != usuario['centro_id']:
            raise HTTPException(400, 'Solo se valoriza un equipo que está en tu planta de reciclaje.')
        db.execute("UPDATE dispositivo SET estado = 'valorizado' WHERE id = %s", (dispositivo_id,))
    return {'ok': True}


@router.post('/api/dispositivos/{dispositivo_id}/cerrar')
def cerrar(dispositivo_id: int, usuario: Usuario, archivo: UploadFile = File(...)):
    """RN-08: el cierre requiere destino final, fecha de confirmación y evidencia."""
    exigir(usuario, 'coordinador', 'gestor')
    with conectar() as db:
        d = buscar_dispositivo(db, dispositivo_id, usuario, bloquear=False)
        if usuario['rol'] == 'gestor' and d['centro_id'] != usuario['centro_id']:
            raise HTTPException(403, 'Solo puedes cerrar equipos que están en tu centro.')
        if not db.execute("SELECT 1 FROM transicion WHERE desde = %s AND hacia = 'cerrado'", (d['estado'],)).fetchone():
            raise HTTPException(400, 'El equipo aún no llega a un destino final.')
    evidencia_id = clientes.guardar_evidencia(dispositivo_id, archivo, 'cierre', usuario['id'])

    def cerrar_en_base():
        with conectar(usuario['id']) as db:
            db.execute("UPDATE dispositivo SET estado = 'cerrado', fecha_cierre = current_date WHERE id = %s",
                       (dispositivo_id,))
    clientes.con_compensacion(evidencia_id, cerrar_en_base)
    return {'ok': True}
