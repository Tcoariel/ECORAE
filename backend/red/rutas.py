"""Microservicio de centros, rutas y red logística.

Responsabilidad: centros de acopio y destinos, rutas con capacidad, escenarios y flujo máximo
(Edmonds-Karp, RF-MD-04 y RF-INT-04). Lee la red desde RDS y guarda el resultado.
"""
from pathlib import Path
import sys

from fastapi import APIRouter, HTTPException
import psycopg

from comun.db import conectar
from comun.sesion import Usuario, exigir

try:
    import flujo
except ImportError:  # en el repositorio el módulo vive en ../math
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'math'))
    import flujo

router = APIRouter()


@router.get('/api/centros')
def centros(usuario: Usuario):
    with conectar() as db:
        return db.execute('SELECT * FROM centro ORDER BY id').fetchall()


@router.get('/api/rutas')
def rutas(usuario: Usuario):
    with conectar() as db:
        return db.execute('SELECT * FROM v_rutas ORDER BY id').fetchall()


@router.get('/api/escenarios')
def escenarios(usuario: Usuario):
    with conectar() as db:
        return db.execute('SELECT * FROM escenario ORDER BY id').fetchall()


@router.post('/api/escenarios/{escenario_id}/flujo')
def calcular_flujo(escenario_id: int, usuario: Usuario):
    exigir(usuario, 'coordinador')
    with conectar(usuario['id']) as db:
        if not db.execute('SELECT 1 FROM escenario WHERE id = %s', (escenario_id,)).fetchone():
            raise HTTPException(404, 'Escenario no encontrado.')
        nodos = db.execute('SELECT id, nombre, tipo, capacidad_kg FROM centro').fetchall()
        red = db.execute('SELECT origen_id, destino_id, capacidad_kg FROM v_red WHERE escenario_id = %s',
                         (escenario_id,)).fetchall()
        resultado = flujo.analizar(nodos, red)
        db.execute('INSERT INTO resultado_flujo (escenario_id, flujo_maximo, detalle) VALUES (%s, %s, %s)',
                   (escenario_id, resultado['flujo_maximo'], psycopg.types.json.Jsonb(resultado)))
    return resultado
