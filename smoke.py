import argparse
import base64
import json
from pathlib import Path
import urllib.error
import urllib.request
from uuid import uuid4

PNG = base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADElEQVR4nGOQLLEAAAFvAMbqWTArAAAAAElFTkSuQmCC')


def request(url, expected, auth=None, method='GET', data=None, content_type='application/json'):
    headers = {'Accept': '*/*'}
    if auth:
        headers['Authorization'] = auth
    if data is not None:
        headers['Content-Type'] = content_type
        if isinstance(data, dict):
            data = json.dumps(data).encode()
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        response = urllib.request.urlopen(req, timeout=25)
    except urllib.error.HTTPError as error:
        response = error
    with response:
        if response.status not in (expected if isinstance(expected, tuple) else (expected,)):
            raise RuntimeError(f'{method} {url.split("?")[0]} devolvió HTTP {response.status}, se esperaba {expected}')
        body = response.read()
        if body and response.headers.get_content_type() == 'application/json':
            return json.loads(body)
        return body


def run(root, auth, include_frontend=True):
    if include_frontend:
        homepage = request(root + '/', 200)
        assert b'EcoRAEE Cloud' in homepage and b'/app.js' in homepage
        assert b'refreshEvidence' in request(root + '/app.js', 200)
        request(root + '/style.css', 200)
    request(root + '/api/lotes', 401)
    request(root + '/api/openapi.json', 200)
    base = root + '/api/'
    counts = {table: len(request(base + table, 200, auth)) for table in ('actores', 'lotes', 'movimientos')}
    active = []
    try:
        actor = {'nombre': 'Validación técnica', 'tipo': 'Gestor', 'municipio': 'Bogotá'}
        actor_id = request(base + 'actores', 201, auth, 'POST', actor)['id']
        actor_path = f'{base}actores/{actor_id}'
        active.append(actor_path)
        actor['municipio'] = 'Soacha'
        request(actor_path, 200, auth, 'PUT', actor)
        assert request(actor_path, 200, auth)['municipio'] == 'Soacha'
        lot = {'codigo': 'VALIDACION-' + uuid4().hex, 'categoria': 'Computo',
               'peso_kg': 1.5, 'actor_id': actor_id, 'fecha': '2026-11-23'}
        lot_id = request(base + 'lotes', 201, auth, 'POST', lot)['id']
        lot_path = f'{base}lotes/{lot_id}'
        active.append(lot_path)
        request(base + 'lotes', 409, auth, 'POST', {**lot, 'codigo': lot['codigo'].lower()})
        lot['peso_kg'] = 2.25
        request(lot_path, 200, auth, 'PUT', lot)
        assert request(lot_path, 200, auth)['peso_kg'] == 2.25

        movement = {'lote_id': lot_id, 'actor_id': actor_id, 'etapa': 'Acopio',
                    'fecha': '2026-11-23', 'nota': 'Validación en AWS'}
        move_id = request(base + 'movimientos', 201, auth, 'POST', movement)['id']
        move_path = f'{base}movimientos/{move_id}'
        active.append(move_path)
        movement['etapa'] = 'Valorizacion'
        request(move_path, 200, auth, 'PUT', movement)
        assert request(move_path, 200, auth)['etapa'] == movement['etapa']
        request(lot_path, 409, auth, 'DELETE')
        request(actor_path, 409, auth, 'DELETE')

        collection = lot_path + '/evidencias'
        boundary = uuid4().hex
        body = (f'--{boundary}\r\nContent-Disposition: form-data; name="archivo"; filename="validacion.png"\r\n'
                'Content-Type: image/png\r\n\r\n').encode() + PNG + f'\r\n--{boundary}--\r\n'.encode()
        evidence = request(collection, 201, auth, 'POST', body, f'multipart/form-data; boundary={boundary}')
        evidence_path = collection + '/' + evidence['id']
        active.append(evidence_path)
        assert [entry['id'] for entry in request(collection, 200, auth)] == [evidence['id']]
        signed = request(evidence_path + '?enlace=true', 200, auth)['url']
        assert request(signed, 200) == PNG
        request(signed.split('?')[0], 403)
        for path in tuple(reversed(active)):
            request(path, 204, auth, 'DELETE')
            active.remove(path)
            request(path, 404, auth)
        request(signed, (403, 404))
        assert {table: len(request(base + table, 200, auth)) for table in counts} == counts
    finally:
        for path in reversed(active):
            try:
                request(path, 204, auth, 'DELETE')
            except Exception:
                print(f'Revisar limpieza de registro temporal: {path}')
    print(json.dumps({'frontend': '200' if include_frontend else 'omitido en prueba interna', 'api_anonima': '401', 'crud': 'ok',
                      's3_evidencias': 'carga, lectura firmada, lectura pública 403 y eliminación verificados',
                      'registros_preservados': counts}, ensure_ascii=True))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('url')
    parser.add_argument('acceso', type=Path)
    args = parser.parse_args()
    parts = [line.split(': ', 1)[1] for line in args.acceso.read_text(encoding='utf-8').splitlines()[:2]]
    token = base64.b64encode(':'.join(parts).encode()).decode()
    run(args.url.rstrip('/'), 'Basic ' + token)


if __name__ == '__main__':
    main()



