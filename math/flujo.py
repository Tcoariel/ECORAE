"""Flujo máximo y corte mínimo con el algoritmo de Edmonds-Karp.

La red es un grafo dirigido G = (V, E) con capacidad c(u, v) en kg por mes.
Edmonds-Karp es Ford-Fulkerson usando BFS para elegir el camino de aumento más
corto; así termina en O(V · E²).
"""
from collections import deque

FUENTE = 'S'
SUMIDERO = 'T'


def flujo_maximo(aristas, fuente, sumidero):
    """aristas: lista de (u, v, capacidad). Devuelve un diccionario con:
    valor (flujo máximo), flujo por arista, aristas saturadas y corte mínimo."""
    residual = {}
    for u, v, c in aristas:
        if c < 0:
            raise ValueError('Las capacidades no pueden ser negativas.')
        residual.setdefault(u, {}).setdefault(v, 0)
        residual.setdefault(v, {}).setdefault(u, 0)
        residual[u][v] += c
    if fuente not in residual or sumidero not in residual:
        return {'valor': 0, 'flujos': {}, 'saturadas': [], 'corte': [], 'alcanzables': [fuente]}

    valor = 0
    while True:
        # BFS: buscar un camino de la fuente al sumidero con capacidad residual positiva.
        padre = {fuente: None}
        cola = deque([fuente])
        while cola and sumidero not in padre:
            u = cola.popleft()
            for v, cap in residual[u].items():
                if cap > 0 and v not in padre:
                    padre[v] = u
                    cola.append(v)
        if sumidero not in padre:
            break
        # Cuello de botella del camino encontrado.
        camino = []
        v = sumidero
        while padre[v] is not None:
            camino.append((padre[v], v))
            v = padre[v]
        aumento = min(residual[u][v] for u, v in camino)
        for u, v in camino:
            residual[u][v] -= aumento
            residual[v][u] += aumento
        valor += aumento

    # Los nodos alcanzables desde la fuente en la red residual forman el lado S del corte mínimo.
    alcanzables = {fuente}
    cola = deque([fuente])
    while cola:
        u = cola.popleft()
        for v, cap in residual[u].items():
            if cap > 0 and v not in alcanzables:
                alcanzables.add(v)
                cola.append(v)

    flujos, saturadas, corte = {}, [], []
    for u, v, c in aristas:
        f = max(0, c - residual[u][v]) if c else 0
        f = min(f, c)
        flujos[(u, v)] = f
        if c > 0 and f == c:
            saturadas.append((u, v))
        if u in alcanzables and v not in alcanzables:
            corte.append((u, v))
    return {'valor': valor, 'flujos': flujos, 'saturadas': saturadas, 'corte': corte,
            'alcanzables': sorted(map(str, alcanzables))}


def red_ecoraee(centros, rutas):
    """Convierte la red de la base de datos en una red con una sola fuente y un solo sumidero.

    centros: [{'id', 'nombre', 'tipo', 'capacidad_kg'}]
    rutas:   [{'origen_id', 'destino_id', 'capacidad_kg'}]
    La superfuente S alimenta cada centro de acopio con su capacidad; cada destino final
    entrega al supersumidero T hasta su capacidad.
    """
    aristas = [(r['origen_id'], r['destino_id'], float(r['capacidad_kg'])) for r in rutas]
    for c in centros:
        if c['tipo'] == 'acopio':
            aristas.append((FUENTE, c['id'], float(c['capacidad_kg'])))
        else:
            aristas.append((c['id'], SUMIDERO, float(c['capacidad_kg'])))
    return aristas


def analizar(centros, rutas):
    """Resultado listo para la API: flujo máximo y cuellos de botella con nombres de centros."""
    nombres = {c['id']: c['nombre'] for c in centros}
    nombres[FUENTE] = 'Entrada a la red'
    nombres[SUMIDERO] = 'Destinos finales'
    resultado = flujo_maximo(red_ecoraee(centros, rutas), FUENTE, SUMIDERO)

    def ruta(par):
        return {'origen': nombres[par[0]], 'destino': nombres[par[1]]}

    capacidades = {(u, v): c for u, v, c in red_ecoraee(centros, rutas)}
    return {
        'flujo_maximo': round(resultado['valor'], 2),
        'rutas': [
            {**ruta(par), 'flujo': round(f, 2), 'capacidad': capacidades[par],
             'saturada': par in resultado['saturadas'], 'en_corte': par in resultado['corte']}
            for par, f in resultado['flujos'].items()
        ],
        'cuellos_de_botella': [ruta(par) for par in resultado['corte']],
    }
