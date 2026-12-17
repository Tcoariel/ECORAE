"""Recorre el ciclo completo de un equipo a través de los microservicios (CP-13 y CP-16).

    python infrastructure/demo_ciclo.py http://localhost:8080 --clave ecoraee2026 --compose
    python infrastructure/demo_ciclo.py https://xxxx.cloudfront.net --clave <clave de Acceso-demo.txt>

Usa EQ-001 de los datos de ejemplo, así que corre una sola vez por base nueva.
Con --compose además detiene y vuelve a encender el contenedor de evidencias para demostrar
el manejo de errores de comunicación (503) sin pérdida de datos.
"""
import argparse
import base64
import subprocess
import time

import httpx

PNG = base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADElEQVR4nGOQLLEAAAFvAMbqWTArAAAAAElFTkSuQmCC')


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('url')
    parser.add_argument('--clave', required=True)
    parser.add_argument('--compose', action='store_true', help='detener evidencias a mitad del ciclo (docker-compose)')
    args = parser.parse_args()
    api, cliente, tokens = args.url.rstrip('/') + '/api', httpx.Client(timeout=30), {}

    def pedir(usuario, metodo, ruta, esperado, **opciones):
        if usuario not in tokens:
            tokens[usuario] = cliente.post(api + '/login', json={'usuario': usuario, 'clave': args.clave}).json()['token']
        r = cliente.request(metodo, api + ruta, headers={'Authorization': 'Bearer ' + tokens[usuario]}, **opciones)
        cuerpo = r.json() if r.headers.get('content-type', '').startswith('application/json') else None
        error = cuerpo.get('error', '') if isinstance(cuerpo, dict) else ''
        print(f'{usuario:12} {metodo:6} {ruta:40} {r.status_code} {error}')
        if r.status_code != esperado:
            raise SystemExit(f'Se esperaba {esperado}: {r.text}')
        return cuerpo

    foto = lambda: {'archivo': ('foto.png', PNG, 'image/png')}
    lote = next(l['id'] for l in pedir('operador', 'GET', '/lotes', 200) if l['codigo'] == 'LOTE-001')
    pedir('operador', 'POST', f'/lotes/{lote}/recibir', 200)
    d = next(x['id'] for x in pedir('admin', 'GET', '/dispositivos', 200) if x['codigo'] == 'EQ-001')
    pedir('tecnico', 'POST', f'/dispositivos/{d}/evaluaciones', 201,
          json={'condicion': 'falla_menor', 'clasificacion': 'reparable', 'borrado_datos': 'borrado_seguro'})
    centros = {c['nombre']: c['id'] for c in pedir('admin', 'GET', '/centros', 200)}
    t = pedir('coordinador', 'POST', f'/dispositivos/{d}/transferencias', 201,
              json={'destino_id': centros['Taller Segunda Vida']})['id']
    # Saga: evidencias guarda la foto, la base rechaza (RN-03) y trazabilidad pide borrarla.
    pedir('escuela', 'POST', f'/transferencias/{t}/recibir', 400, files=foto())
    assert pedir('admin', 'GET', f'/dispositivos/{d}', 200)['evidencias'] == [], 'Quedó una evidencia huérfana'
    if args.compose:
        subprocess.run(['docker', 'compose', 'stop', 'evidencias'], check=True, capture_output=True)
        pedir('taller', 'POST', f'/transferencias/{t}/recibir', 503, files=foto())
        subprocess.run(['docker', 'compose', 'start', 'evidencias'], check=True, capture_output=True)
        time.sleep(4)
    pedir('taller', 'POST', f'/transferencias/{t}/recibir', 200, files=foto())
    t2 = pedir('coordinador', 'POST', f'/dispositivos/{d}/transferencias', 201,
               json={'destino_id': centros['Escuela Comunitaria Luz']})['id']
    pedir('escuela', 'POST', f'/transferencias/{t2}/recibir', 200, files=foto())
    pedir('coordinador', 'POST', f'/dispositivos/{d}/cerrar', 200, files=foto())
    detalle = pedir('generador', 'GET', f'/dispositivos/{d}', 200)
    print('historial:', ' -> '.join(h['hacia'] for h in detalle['historial']), '| evidencias:', len(detalle['evidencias']))
    print('flujo máximo:', pedir('coordinador', 'POST', '/escenarios/1/flujo', 200)['flujo_maximo'], 'kg/mes')


if __name__ == '__main__':
    main()
