"""Prueba de humo contra un despliegue real (local o AWS). Solo lee datos y sube/borra una evidencia.

    python infrastructure/smoke.py https://xxxx.cloudfront.net Acceso-demo.txt
    python infrastructure/smoke.py http://127.0.0.1:8000 --clave ecoraee2026
"""
import argparse
import base64
import json
from pathlib import Path
import urllib.error
import urllib.request
from uuid import uuid4

PNG = base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADElEQVR4nGOQLLEAAAFvAMbqWTArAAAAAElFTkSuQmCC')


def pedir(url, esperado, token=None, metodo='GET', datos=None, tipo='application/json'):
    cabeceras = {'Accept': '*/*'}
    if token:
        cabeceras['Authorization'] = 'Bearer ' + token
    if datos is not None:
        cabeceras['Content-Type'] = tipo
        if isinstance(datos, dict):
            datos = json.dumps(datos).encode()
    try:
        respuesta = urllib.request.urlopen(urllib.request.Request(url, datos, cabeceras, method=metodo), timeout=25)
    except urllib.error.HTTPError as error:
        respuesta = error
    with respuesta:
        if respuesta.status != esperado:
            raise RuntimeError(f'{metodo} {url.split("?")[0]} devolvió {respuesta.status}, se esperaba {esperado}')
        cuerpo = respuesta.read()
        if cuerpo and respuesta.headers.get_content_type() == 'application/json':
            return json.loads(cuerpo)
        return cuerpo


def ejecutar(raiz, clave):
    api = raiz + '/api'
    pagina = pedir(raiz + '/', 200)
    assert b'EcoRAEE Cloud' in pagina and b'/app.js' in pagina
    pedir(raiz + '/app.js', 200)
    pedir(api + '/resumen', 401)
    pedir(api + '/login', 401, datos={'usuario': 'admin', 'clave': 'incorrecta'}, metodo='POST')

    token = pedir(api + '/login', 200, datos={'usuario': 'tecnico', 'clave': clave}, metodo='POST')['token']
    assert pedir(api + '/yo', 200, token)['rol'] == 'tecnico'
    resumen = pedir(api + '/resumen', 200, token)
    equipos = pedir(api + '/dispositivos', 200, token)
    assert equipos, 'No hay dispositivos de ejemplo'

    # Evidencia: subir, ver en la página (archivo o enlace firmado de S3) y eliminar.
    destino = f"{api}/dispositivos/{equipos[0]['id']}/evidencias"
    limite = uuid4().hex
    cuerpo = (f'--{limite}\r\nContent-Disposition: form-data; name="proposito"\r\n\r\nevaluacion\r\n'
              f'--{limite}\r\nContent-Disposition: form-data; name="archivo"; filename="humo.png"\r\n'
              'Content-Type: image/png\r\n\r\n').encode() + PNG + f'\r\n--{limite}--\r\n'.encode()
    evidencia = pedir(destino, 201, token, 'POST', cuerpo, f'multipart/form-data; boundary={limite}')
    try:
        archivo = pedir(f"{api}/evidencias/{evidencia['id']}/archivo", 200, token)
        if isinstance(archivo, dict):  # nube: enlace firmado de S3
            assert pedir(archivo['url'], 200) == PNG
            pedir(archivo['url'].split('?')[0], 403)
        else:
            assert archivo == PNG
    finally:
        pedir(f"{api}/evidencias/{evidencia['id']}", 204, token, 'DELETE')
    pedir(api + '/logout', 204, token, 'POST')
    pedir(api + '/yo', 401, token)
    print(json.dumps({'frontend': 'ok', 'login': 'ok', 'dispositivos': len(equipos),
                      'indicadores': resumen['indicadores'], 'evidencia': 'subida, vista y eliminada'},
                     ensure_ascii=False, default=str))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('url')
    parser.add_argument('acceso', type=Path, nargs='?', help='archivo generado por deploy.py')
    parser.add_argument('--clave', help='clave demo, si no se usa el archivo de acceso')
    args = parser.parse_args()
    clave = args.clave
    if not clave:
        lineas = args.acceso.read_text(encoding='utf-8').splitlines()
        clave = next(l.split(':', 1)[1].strip() for l in lineas if l.startswith('Clave:'))
    ejecutar(args.url.rstrip('/'), clave)


if __name__ == '__main__':
    main()
