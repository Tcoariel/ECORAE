import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import socket
import time
import uvicorn
from main import create_app


class Integration(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory(dir=Path.cwd())
        self.addCleanup(self.temp.cleanup)
        self.db = Path(self.temp.name) / 'test.sqlite3'
        self.start()
        self.addCleanup(self.stop)

    def start(self):
        self.sock = socket.socket()
        self.sock.bind(('127.0.0.1', 0))
        self.port = self.sock.getsockname()[1]
        config = uvicorn.Config(create_app(self.db), log_level='error', lifespan='on')
        self.server = uvicorn.Server(config)
        self.thread = Thread(target=self.server.run, kwargs={'sockets': [self.sock]}, daemon=True)
        self.thread.start()
        deadline = time.monotonic() + 10
        while not self.server.started:
            if not self.thread.is_alive() or time.monotonic() >= deadline:
                self.stop()
                raise RuntimeError('El servidor no inició.')
            time.sleep(0.02)

    def stop(self):
        self.server.should_exit = True
        self.thread.join(timeout=10)
        self.sock.close()

    def request(self, path, status=200, method='GET', data=None):
        body = None if data is None else json.dumps(data).encode()
        req = Request(f'http://127.0.0.1:{self.port}{path}', body,
                      {'Content-Type': 'application/json'}, method=method)
        try:
            response = urlopen(req, timeout=5)
        except HTTPError as error:
            response = error
        with response:
            self.assertEqual(response.status, status)
            raw = response.read()
            return json.loads(raw) if raw and response.headers.get_content_type() == 'application/json' else raw

    def test_workflow(self):
        self.assertIn(b'EcoRAEE Cloud', self.request('/'))
        self.assertIn(b'Explorador de API', self.request('/docs'))
        schema = self.request('/openapi.json')
        self.assertEqual(len(schema['paths']), 6)
        self.assertIn('Actor', schema['components']['schemas'])
        self.request('/api/actores', 422, 'POST', {'nombre': ''})
        self.assertIn(b"request('/api/'", self.request('/app.js'))
        self.assertTrue(self.request('/style.css'))
        self.assertEqual(len(self.request('/api/lotes')), 2)

        actor = {'nombre': 'Gestor de prueba', 'tipo': 'Gestor', 'municipio': 'Bogotá'}
        actor_id = self.request('/api/actores', 201, 'POST', actor)['id']
        actor_path = f'/api/actores/{actor_id}'
        actor['municipio'] = 'Soacha'
        self.request(actor_path, 200, 'PUT', actor)

        lot = {'codigo': 'TEST-001', 'categoria': 'Computo', 'peso_kg': 1.5,
               'actor_id': actor_id, 'fecha': '2026-11-01'}
        self.request('/api/lotes', 422, 'POST', {**lot, 'peso_kg': 0})
        self.request('/api/lotes', 409, 'POST', {**lot, 'actor_id': 999})
        lot_id = self.request('/api/lotes', 201, 'POST', lot)['id']
        lot_path = f'/api/lotes/{lot_id}'
        self.request('/api/lotes', 409, 'POST', {**lot, 'codigo': 'test-001'})

        move = {'lote_id': lot_id, 'actor_id': actor_id, 'etapa': 'Acopio',
                'fecha': '2026-11-02', 'nota': 'Recibido'}
        self.request('/api/movimientos', 400, 'POST', {**move, 'fecha': '2026-10-31'})
        self.request('/api/movimientos', 422, 'POST', {**move, 'fecha': '2026-11-31'})
        move_id = self.request('/api/movimientos', 201, 'POST', move)['id']
        move_path = f'/api/movimientos/{move_id}'
        move['etapa'] = 'Valorizacion'
        self.request(move_path, 200, 'PUT', move)
        self.request(lot_path, 400, 'PUT', {**lot, 'fecha': '2026-11-03'})
        lot['peso_kg'] = 2.25
        self.request(lot_path, 200, 'PUT', lot)
        self.request(lot_path, 409, 'DELETE')
        self.request(actor_path, 409, 'DELETE')

        self.stop()
        self.start()
        self.assertEqual(self.request(actor_path), {'id': actor_id, **actor})
        self.assertEqual(self.request(lot_path), {'id': lot_id, **lot})
        self.assertEqual(self.request(move_path), {'id': move_id, **move})
        self.assertEqual(len(self.request('/api/lotes')), 3)

        for path in (move_path, lot_path, actor_path):
            self.request(path, 204, 'DELETE')
            self.request(path, 404)


if __name__ == '__main__':
    unittest.main()


