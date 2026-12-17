"""Prueba de rendimiento repetible (RNF-01): percentiles de las operaciones principales con carga controlada.

    python infrastructure/carga.py https://dxxxx.cloudfront.net --clave <clave demo> [--peticiones 100] [--concurrencia 5]

Hace lecturas, logins y el cálculo de flujo máximo (que solo agrega filas a resultado_flujo): no cambia
el estado de ningún equipo, así que se puede correr sobre el entorno de la demo.
Objetivos del equipo (p95, medido desde Ecuador a través de CloudFront):
  lecturas < 1 s · cálculo de flujo < 2 s (el umbral de la alarma de latencia de CloudWatch)
  login < 3 s: es lento a propósito. PBKDF2-SHA256 con 200 000 iteraciones hace caro adivinar claves;
  bajar las iteraciones para ganar velocidad sería bajar la seguridad (RNF-03).
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import statistics
import time

import httpx

OBJETIVO_MS = {'flujo': 2000, 'login': 3000}
OBJETIVO_LECTURA_MS = 1000


def percentil(valores, p):
    ordenados = sorted(valores)
    return ordenados[min(len(ordenados) - 1, round(p / 100 * (len(ordenados) - 1)))]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('url')
    parser.add_argument('--clave', required=True)
    parser.add_argument('--peticiones', type=int, default=100, help='peticiones por operación')
    parser.add_argument('--concurrencia', type=int, default=5, help='usuarios simultáneos')
    args = parser.parse_args()
    api = args.url.rstrip('/') + '/api'

    with httpx.Client(timeout=30) as cliente:
        token = cliente.post(api + '/login', json={'usuario': 'coordinador', 'clave': args.clave}).json()['token']
        dispositivo = cliente.get(api + '/dispositivos', headers={'Authorization': 'Bearer ' + token}).json()[0]['id']

    operaciones = {
        'login': ('POST', '/login', {'json': {'usuario': 'coordinador', 'clave': args.clave}}, False),
        'resumen': ('GET', '/resumen', {}, True),
        'dispositivos': ('GET', '/dispositivos', {}, True),
        'detalle': ('GET', f'/dispositivos/{dispositivo}', {}, True),
        'centros': ('GET', '/centros', {}, True),
        'flujo': ('POST', '/escenarios/1/flujo', {}, True),
    }
    print(f'{args.url} · {args.peticiones} peticiones por operación · {args.concurrencia} usuarios simultáneos\n')
    print(f'{"operación":14} {"p50 ms":>8} {"p95 ms":>8} {"p99 ms":>8} {"máx ms":>8} {"errores":>8}  objetivo p95')
    todo_ok = True
    with httpx.Client(timeout=30, limits=httpx.Limits(max_connections=args.concurrencia)) as cliente:
        for nombre, (metodo, ruta, opciones, autenticado) in operaciones.items():
            cabeceras = {'Authorization': 'Bearer ' + token} if autenticado else {}

            def una(_):
                inicio = time.perf_counter()
                r = cliente.request(metodo, api + ruta, headers=cabeceras, **opciones)
                return (time.perf_counter() - inicio) * 1000, r.status_code < 400

            cliente.request(metodo, api + ruta, headers=cabeceras, **opciones)  # calentamiento
            with ThreadPoolExecutor(args.concurrencia) as hilos:
                resultados = list(hilos.map(una, range(args.peticiones)))
            tiempos = [t for t, _ in resultados]
            errores = sum(1 for _, ok in resultados if not ok)
            objetivo = OBJETIVO_MS.get(nombre, OBJETIVO_LECTURA_MS)
            p95 = percentil(tiempos, 95)
            cumple = p95 < objetivo and errores == 0
            todo_ok &= cumple
            print(f'{nombre:14} {statistics.median(tiempos):8.0f} {p95:8.0f} {percentil(tiempos, 99):8.0f} '
                  f'{max(tiempos):8.0f} {errores:8}  < {objetivo} ms {"CUMPLE" if cumple else "NO CUMPLE"}')
    print('\nRESULTADO:', 'RNF-01 cumple' if todo_ok else 'RNF-01 no cumple')


if __name__ == '__main__':
    main()
