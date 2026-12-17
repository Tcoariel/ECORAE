"""Pruebas del flujo máximo (CP-07, CP-08). Ejecutar: python test_flujo.py"""
import unittest

from flujo import analizar, flujo_maximo


class FlujoMaximo(unittest.TestCase):
    def test_red_pequena_calculada_a_mano(self):
        # s→a (3), s→b (2), a→b (1), a→t (2), b→t (3).
        # A mano: s→a→t = 2, s→b→t = 2, s→a→b→t = 1. Flujo máximo = 5.
        red = [('s', 'a', 3), ('s', 'b', 2), ('a', 'b', 1), ('a', 't', 2), ('b', 't', 3)]
        r = flujo_maximo(red, 's', 't')
        self.assertEqual(r['valor'], 5)
        # Corte mínimo {s} | {a, b, t}: capacidad 3 + 2 = 5 (teorema flujo máximo = corte mínimo).
        self.assertEqual(sorted(r['corte']), [('s', 'a'), ('s', 'b')])

    def test_red_clasica_cormen(self):
        red = [('s', 'v1', 16), ('s', 'v2', 13), ('v2', 'v1', 4), ('v1', 'v3', 12), ('v3', 'v2', 9),
               ('v2', 'v4', 14), ('v4', 'v3', 7), ('v3', 't', 20), ('v4', 't', 4)]
        r = flujo_maximo(red, 's', 't')
        self.assertEqual(r['valor'], 23)
        self.assertEqual(sum(c for u, v, c in red if (u, v) in r['corte']), 23)

    def test_conservacion_y_capacidad(self):
        red = [('s', 'a', 10), ('a', 'b', 4), ('a', 't', 5), ('b', 't', 10)]
        r = flujo_maximo(red, 's', 't')
        for (u, v), f in r['flujos'].items():
            self.assertTrue(0 <= f <= dict(((x, y), c) for x, y, c in red)[(u, v)])
        entra = sum(f for (u, v), f in r['flujos'].items() if v == 'a')
        sale = sum(f for (u, v), f in r['flujos'].items() if u == 'a')
        self.assertEqual(entra, sale)

    def test_sin_camino(self):
        self.assertEqual(flujo_maximo([('s', 'a', 5), ('b', 't', 5)], 's', 't')['valor'], 0)

    def test_escenarios_ecoraee(self):
        centros = [
            {'id': 1, 'nombre': 'Acopio', 'tipo': 'acopio', 'capacidad_kg': 100},
            {'id': 2, 'nombre': 'Taller', 'tipo': 'reacondicionamiento', 'capacidad_kg': 100},
            {'id': 3, 'nombre': 'Planta', 'tipo': 'reciclaje', 'capacidad_kg': 100},
        ]
        base = [{'origen_id': 1, 'destino_id': 2, 'capacidad_kg': 20},
                {'origen_id': 1, 'destino_id': 3, 'capacidad_kg': 30}]
        r = analizar(centros, base)
        self.assertEqual(r['flujo_maximo'], 50)
        self.assertEqual(len(r['cuellos_de_botella']), 2)
        # Escenario 2: duplicar la ruta al taller sube el flujo en 20 kg.
        ampliado = [dict(base[0], capacidad_kg=40), base[1]]
        self.assertEqual(analizar(centros, ampliado)['flujo_maximo'], 70)


if __name__ == '__main__':
    unittest.main(verbosity=2)
