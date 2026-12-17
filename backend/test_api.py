"""Prueba de integración de los cuatro microservicios (CP-01 a CP-05, CP-09, CP-13).

    pip install -r requirements.txt pgserver httpx
    python test_api.py

Crea la base `ecoraee_test` en un PostgreSQL embebido (o en ECORAEE_TEST_DSN) y la borra al final.
"""
import os
from pathlib import Path
import sys
import tempfile
import unittest

import psycopg

RAIZ = Path(__file__).resolve().parent
PNG = bytes.fromhex('89504e470d0a1a0a0000000d4948445200000001000000010802000000907753de'
                    '0000000c4944415478da63f8ffff3f0005fe02fea7d6a1c20000000049454e44ae426082')


def preparar_base():
    dsn = os.getenv('ECORAEE_TEST_DSN')
    if not dsn:
        import pgserver
        dsn = pgserver.get_server(RAIZ.parent / '.pgdata', cleanup_mode=None).get_uri()
    with psycopg.connect(dsn, autocommit=True) as admin:
        admin.execute('DROP DATABASE IF EXISTS ecoraee_test')
        admin.execute("CREATE DATABASE ecoraee_test ENCODING 'UTF8' TEMPLATE template0")
    os.environ['ECORAEE_DSN'] = psycopg.conninfo.make_conninfo(dsn, dbname='ecoraee_test')
    sys.path.insert(0, str(RAIZ))
    from comun import bootstrap
    from comun.seguridad import hash_clave
    with psycopg.connect(os.environ['ECORAEE_DSN']) as db:
        bootstrap.crear(db, hash_clave('clave-prueba'))


class Api(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        preparar_base()
        from evidencias import almacen
        almacen.CARPETA = Path(tempfile.mkdtemp())
        from fastapi.testclient import TestClient
        from local import app
        cls.api = TestClient(app)
        cls.tokens = {}

    def como(self, usuario):
        if usuario not in self.tokens:
            r = self.api.post('/api/login', json={'usuario': usuario, 'clave': 'clave-prueba'})
            self.assertEqual(r.status_code, 200, r.text)
            self.tokens[usuario] = {'Authorization': 'Bearer ' + r.json()['token']}
        return self.tokens[usuario]

    def pedir(self, usuario, metodo, ruta, estado=200, **kwargs):
        r = self.api.request(metodo, '/api' + ruta, headers=self.como(usuario), **kwargs)
        self.assertEqual(r.status_code, estado, r.text)
        return r.json() if r.content and r.headers['content-type'].startswith('application/json') else r

    def id_de(self, codigo):
        return next(d['id'] for d in self.pedir('admin', 'GET', '/dispositivos') if d['codigo'] == codigo)

    def centro(self, nombre):
        return next(c['id'] for c in self.pedir('admin', 'GET', '/centros') if c['nombre'] == nombre)

    def foto(self):
        return {'archivo': ('foto.png', PNG, 'image/png')}

    def test_1_acceso(self):
        self.assertEqual(self.api.post('/api/login', json={'usuario': 'admin', 'clave': 'mala'}).status_code, 401)
        self.assertEqual(self.api.get('/api/resumen').status_code, 401)
        # CP-01: un generador no evalúa.
        self.pedir('generador', 'POST', f'/dispositivos/{self.id_de("EQ-001")}/evaluaciones', 403,
                   json={'condicion': 'funcional', 'clasificacion': 'reutilizable', 'borrado_datos': 'borrado_seguro'})

    def test_2_ciclo_completo(self):
        """CP-02 y CP-13: registro → recepción → evaluación → taller → escuela → cierre."""
        self.pedir('generador', 'POST', '/lotes', 201, json={
            'codigo': 'LOTE-T1', 'generador': 'Oficina Norte',
            'dispositivos': [{'codigo': 'T-001', 'categoria': 'computo', 'peso_kg': 3.5}]})
        self.pedir('generador', 'POST', '/lotes', 409, json={
            'codigo': 'LOTE-T1', 'generador': 'Otro', 'dispositivos': [{'codigo': 'T-099', 'categoria': 'otros', 'peso_kg': 1}]})
        lote = next(l['id'] for l in self.pedir('operador', 'GET', '/lotes') if l['codigo'] == 'LOTE-T1')
        self.pedir('operador', 'POST', f'/lotes/{lote}/recibir')
        d = self.id_de('T-001')
        # RN-09 (Innovación): declarar los datos del donante es obligatorio, y un equipo reparable
        # no puede salir dejando el disco para la planta.
        self.pedir('tecnico', 'POST', f'/dispositivos/{d}/evaluaciones', 422,
                   json={'condicion': 'falla_menor', 'clasificacion': 'reparable'})
        self.pedir('tecnico', 'POST', f'/dispositivos/{d}/evaluaciones', 400,
                   json={'condicion': 'falla_menor', 'clasificacion': 'reparable', 'borrado_datos': 'destruccion_en_planta'})
        from comun.db import conectar
        with conectar() as db, self.assertRaises(psycopg.errors.CheckViolation):  # la base también lo impide
            db.execute("INSERT INTO evaluacion (dispositivo_id, tecnico_id, condicion, clasificacion, borrado_datos) "
                       "SELECT %s, id, 'falla_menor', 'reparable', 'destruccion_en_planta' FROM usuario "
                       "WHERE rol = 'tecnico' LIMIT 1", (d,))
        self.pedir('tecnico', 'POST', f'/dispositivos/{d}/evaluaciones', 201,
                   json={'condicion': 'falla_menor', 'clasificacion': 'reparable', 'borrado_datos': 'borrado_seguro'})

        taller, escuela = self.centro('Taller Segunda Vida'), self.centro('Escuela Comunitaria Luz')
        # RN-04: sin reacondicionar no va directo a la escuela (no hay ruta desde acopio).
        self.pedir('coordinador', 'POST', f'/dispositivos/{d}/transferencias', 400, json={'destino_id': escuela})
        t = self.pedir('coordinador', 'POST', f'/dispositivos/{d}/transferencias', 201, json={'destino_id': taller})['id']
        # En camino no se puede reclasificar (protege RN-04).
        self.pedir('tecnico', 'POST', f'/dispositivos/{d}/evaluaciones', 400,
                   json={'condicion': 'inservible', 'clasificacion': 'no_recuperable', 'borrado_datos': 'destruccion_en_planta'})
        # RN-03: solo el centro de destino recibe, y el archivo rechazado no queda guardado.
        from evidencias import almacen
        archivos = len(list(almacen.CARPETA.iterdir()))
        self.pedir('escuela', 'POST', f'/transferencias/{t}/recibir', 400, files=self.foto())
        self.assertEqual(len(list(almacen.CARPETA.iterdir())), archivos)
        self.pedir('taller', 'POST', f'/transferencias/{t}/recibir', files=self.foto())

        t2 = self.pedir('coordinador', 'POST', f'/dispositivos/{d}/transferencias', 201, json={'destino_id': escuela})['id']
        self.pedir('escuela', 'POST', f'/transferencias/{t2}/recibir', files=self.foto())
        # Un gestor de otro centro no puede cerrar el equipo.
        self.pedir('disposicion', 'POST', f'/dispositivos/{d}/cerrar', 403, files=self.foto())
        self.pedir('coordinador', 'POST', f'/dispositivos/{d}/cerrar', files=self.foto())
        # Cerrado: ya no se suben evidencias.
        self.pedir('tecnico', 'POST', f'/dispositivos/{d}/evidencias', 400, files=self.foto())

        detalle = self.pedir('generador', 'GET', f'/dispositivos/{d}')
        self.assertEqual(detalle['dispositivo']['estado'], 'cerrado')
        self.assertEqual([h['hacia'] for h in detalle['historial']],
                         ['registrado', 'recolectado', 'evaluado', 'en_reacondicionamiento', 'asignado', 'cerrado'])
        # La imagen se puede ver en la página.
        evidencia = detalle['evidencias'][0]['id']
        archivo = self.pedir('generador', 'GET', f'/evidencias/{evidencia}/archivo')
        self.assertEqual(archivo.content, PNG)

    def test_3_evidencia_se_sube_y_elimina(self):
        d = self.id_de('EQ-001')
        nueva = self.pedir('generador', 'POST', f'/dispositivos/{d}/evidencias', 201, files=self.foto())['id']
        self.pedir('generador', 'POST', f'/dispositivos/{d}/evidencias', 415,
                   files={'archivo': ('x.png', b'no es imagen', 'image/png')})
        self.pedir('tecnico', 'DELETE', f'/evidencias/{nueva}', 403)
        self.pedir('generador', 'DELETE', f'/evidencias/{nueva}', 204)

    def test_4_transicion_invalida_y_rollback(self):
        """CP-03 y CP-05: cerrar un equipo recién registrado falla y no deja evidencia huérfana."""
        d = self.id_de('EQ-002')
        self.pedir('coordinador', 'POST', f'/dispositivos/{d}/cerrar', 400, files=self.foto())
        self.assertEqual(self.pedir('admin', 'GET', f'/dispositivos/{d}')['evidencias'], [])

    def test_6_integridad_referencial(self):
        """CP-04: un lote con equipos no se puede borrar y una ruta no apunta a un centro inexistente."""
        from comun.db import conectar
        with conectar() as db, self.assertRaises(psycopg.errors.ForeignKeyViolation):
            db.execute("DELETE FROM lote WHERE codigo = 'LOTE-001'")
        with conectar() as db, self.assertRaises(psycopg.errors.ForeignKeyViolation):
            db.execute('INSERT INTO arista (origen_id, destino_id, capacidad_kg) VALUES (1, 999, 10)')

    def test_5_flujo_maximo_y_resumen(self):
        escenarios = {e['nombre']: e['id'] for e in self.pedir('coordinador', 'GET', '/escenarios')}
        base = self.pedir('coordinador', 'POST', f'/escenarios/{escenarios["Base"]}/flujo')
        ampliado = self.pedir('coordinador', 'POST', f'/escenarios/{escenarios["Taller ampliado"]}/flujo')
        self.assertGreater(base['flujo_maximo'], 0)
        self.assertGreaterEqual(ampliado['flujo_maximo'], base['flujo_maximo'])
        self.assertTrue(base['cuellos_de_botella'])
        self.assertIn('indicadores', self.pedir('tecnico', 'GET', '/resumen'))
        self.assertTrue(self.pedir('admin', 'GET', '/auditoria'))


    def test_7_servicio_caido(self):
        """Error de comunicación entre servicios: si evidencias no responde, la llegada da 503,
        el traslado sigue en camino y, cuando el servicio vuelve, la operación se completa."""
        from comun import clientes
        self.pedir('generador', 'POST', '/lotes', 201, json={
            'codigo': 'LOTE-T7', 'generador': 'Oficina Sur',
            'dispositivos': [{'codigo': 'T-701', 'categoria': 'pantallas', 'peso_kg': 4}]})
        lote = next(l['id'] for l in self.pedir('operador', 'GET', '/lotes') if l['codigo'] == 'LOTE-T7')
        self.pedir('operador', 'POST', f'/lotes/{lote}/recibir')
        d = self.id_de('T-701')
        self.pedir('tecnico', 'POST', f'/dispositivos/{d}/evaluaciones', 201,
                   json={'condicion': 'inservible', 'clasificacion': 'reciclable', 'borrado_datos': 'destruccion_en_planta'})
        t = self.pedir('coordinador', 'POST', f'/dispositivos/{d}/transferencias', 201,
                       json={'destino_id': self.centro('Planta de Reciclaje')})['id']

        anterior = clientes.EVIDENCIAS_URL
        clientes.EVIDENCIAS_URL = 'http://127.0.0.1:9'  # puerto cerrado: el servicio "se cayó"
        try:
            self.pedir('reciclaje', 'POST', f'/transferencias/{t}/recibir', 503, files=self.foto())
        finally:
            clientes.EVIDENCIAS_URL = anterior
        detalle = self.pedir('admin', 'GET', f'/dispositivos/{d}')
        self.assertEqual(detalle['dispositivo']['estado'], 'evaluado')
        self.assertEqual(detalle['evidencias'], [])
        self.pedir('reciclaje', 'POST', f'/transferencias/{t}/recibir', files=self.foto())
        self.assertEqual(self.pedir('admin', 'GET', f'/dispositivos/{d}')['dispositivo']['estado'], 'en_reciclaje')

if __name__ == '__main__':
    unittest.main(verbosity=2)
