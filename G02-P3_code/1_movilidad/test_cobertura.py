"""Casos pequeños del LSCP voraz y de la asignación a estaciones."""

import unittest

import numpy as np
import pandas as pd

from cobertura import (agrupar, asignar, cobertura_pct, lscp_voraz,
                       pares_cobertura, proyectar, quitar_redundantes,
                       ubicar_estaciones)


def nodos(puntos):
    """puntos: lista de (x, y) en metros; lat/lon ficticias para el candidato."""
    x, y = np.array(puntos, dtype=float).T
    return pd.DataFrame({"x": x, "y": y, "lat": y, "lon": x})


class CoberturaTest(unittest.TestCase):
    def test_proyeccion_de_un_grado_de_latitud(self):
        x, y = proyectar([41.0, 42.0], [12.0, 12.0], 41.0, 12.0)
        self.assertAlmostEqual(y[1] - y[0], 110_540)
        self.assertEqual(x[1], 0)

    def test_candidato_es_un_punto_observado(self):
        celdas = agrupar(nodos([(1, 1), (9, 9), (5, 6)]), lado_m=50)
        self.assertEqual(len(celdas), 1)
        self.assertEqual(celdas.nodos.iloc[0], 3)
        self.assertEqual((celdas.cand_x.iloc[0], celdas.cand_y.iloc[0]), (5, 6))

    def test_dos_grupos_lejanos_necesitan_dos_estaciones(self):
        puntos = [(0, 0)] * 3 + [(1000, 0)] * 2
        celdas = agrupar(nodos(puntos), lado_m=50)
        c, d = pares_cobertura(celdas, celdas, radio_m=300)
        elegidas, curva = lscp_voraz(celdas.nodos, c, d, objetivo_pct=100)
        self.assertEqual(len(elegidas), 2)
        self.assertAlmostEqual(curva[0], 60.0)   # primero el grupo con más demanda
        self.assertAlmostEqual(curva[-1], 100.0)

    def test_objetivo_parcial_deja_fuera_el_grupo_pequeno(self):
        puntos = [(0, 0)] * 9 + [(1000, 0)]
        celdas = agrupar(nodos(puntos), lado_m=50)
        c, d = pares_cobertura(celdas, celdas, radio_m=300)
        elegidas, _ = lscp_voraz(celdas.nodos, c, d, objetivo_pct=90)
        self.assertEqual(len(elegidas), 1)

    def test_quitar_redundantes_mantiene_el_objetivo(self):
        puntos = [(0, 0), (100, 0), (200, 0)]
        celdas = agrupar(nodos(puntos), lado_m=50)
        c, d = pares_cobertura(celdas, celdas, radio_m=300)
        todas = list(range(len(celdas)))
        quedan = quitar_redundantes(celdas.nodos, c, d, todas, objetivo_pct=100)
        self.assertEqual(len(quedan), 1)
        self.assertEqual(cobertura_pct(celdas.nodos, c, d, quedan), 100)

    def test_ubicar_numera_por_actividad_y_asigna_todo(self):
        puntos = [(1000, 0)] * 4 + [(0, 0)] * 2
        n = nodos(puntos).assign(tipo=["O", "D"] * 3)
        candidatos, demanda = agrupar(n, lado_m=50), agrupar(n, lado_m=10)
        estaciones, asignaciones = ubicar_estaciones(n, candidatos, demanda, radio_m=300, objetivo_pct=100)
        self.assertEqual(estaciones.estacion_id.tolist(), ["E0001", "E0002"])
        self.assertEqual(estaciones.total.tolist(), [4, 2])
        self.assertEqual(estaciones.x.iloc[0], 1000)
        self.assertEqual(asignaciones.estacion_id.notna().sum(), 6)

    def test_la_demanda_fina_mide_la_distancia_real(self):
        # Un punto a 295 m del candidato queda cubierto aunque su celda de 50 m
        # tenga el centro a más de 300 m.
        n = nodos([(0, 0), (295, 0), (340, 0)])
        candidatos = agrupar(n.iloc[[0]], lado_m=50)
        demanda = agrupar(n, lado_m=10)
        c, d = pares_cobertura(candidatos, demanda, radio_m=300)
        self.assertAlmostEqual(cobertura_pct(demanda.nodos, c, d, [0]), 100 * 2 / 3)

    def test_asignar_a_la_estacion_mas_cercana(self):
        estaciones = pd.DataFrame({"estacion_id": ["E1", "E2"], "x": [0.0, 1000.0], "y": [0.0, 0.0]})
        ids, dist = asignar(nodos([(100, 0), (900, 0)]), estaciones)
        self.assertEqual(ids.tolist(), ["E1", "E2"])
        np.testing.assert_allclose(dist, [100, 100])


if __name__ == "__main__":
    unittest.main()
