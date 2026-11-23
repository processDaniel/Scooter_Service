"""Comprobaciones del reparto de nodos y de los límites del refinamiento."""

import unittest

import h3
import numpy as np
import pandas as pd

from hexagonos import agregar_hexagonos, crear_nodos, geojson_hexagonos, hexagonos_adaptativos


def nodos_sinteticos(lat, lon):
    n = len(lat)
    return pd.DataFrame({
        "nodo_id": [f"n{i}" for i in range(n)], "viaje_id": range(n),
        "idS": [f"p{i % 3}" for i in range(n)],
        "tipo": ["O" if i % 2 == 0 else "D" for i in range(n)],
        "lat": lat, "lon": lon,
    })


class HexagonosTest(unittest.TestCase):
    def test_cada_extremo_cuenta_aunque_se_repita_el_patinete(self):
        viajes = pd.DataFrame({
            "idS": ["p1", "p1"], "tsO": ["2021-02-01"] * 2,
            "tsD": ["2021-02-01"] * 2,
            "latO": [41.9] * 2, "lonO": [12.5] * 2,
            "latD": [41.9] * 2, "lonD": [12.5] * 2,
        })
        nodos = crear_nodos(viajes)
        self.assertEqual(len(nodos), 4)
        fijo = agregar_hexagonos(nodos)
        self.assertEqual(fijo.total.sum(), 4)
        self.assertEqual(fijo.patinetes_distintos.iloc[0], 1)
        self.assertEqual(fijo.salidas.sum(), 2)
        self.assertEqual(fijo.llegadas.sum(), 2)

    def test_conservacion_y_hojas_sin_ancestros_activos(self):
        rng = np.random.default_rng(20)
        nodos = nodos_sinteticos(41.9 + rng.normal(0, .01, 150),
                                 12.5 + rng.normal(0, .01, 150))
        estaciones, asignaciones = hexagonos_adaptativos(nodos, umbral=8, res_min=7, res_max=13)
        self.assertEqual(estaciones.total.sum(), len(nodos))
        self.assertEqual(len(asignaciones), len(nodos))
        self.assertFalse(asignaciones.nodo_id.duplicated().any())
        self.assertFalse(asignaciones.estacion_id.isna().any())
        self.assertTrue((estaciones.total <= 8).all())
        self.assertEqual(estaciones.balance.sum(), 0)
        self.assertTrue((asignaciones.distancia_estacion_m >= 0).all())
        activas = set(estaciones.celda_h3)
        for celda in activas:
            for res in range(7, h3.get_resolution(celda)):
                self.assertNotIn(h3.cell_to_parent(celda, res), activas)
        for e in estaciones.itertuples():
            grupo = asignaciones[asignaciones.estacion_id == e.estacion_id]
            self.assertEqual(len(grupo), e.total)
            self.assertTrue(((grupo.lat == e.estacion_lat) & (grupo.lon == e.estacion_lon)).any())

    def test_mismo_numero_de_nodos_distinto_tamano_por_densidad(self):
        celda = h3.latlng_to_cell(41.9, 12.5, 7)
        lat, lon = h3.cell_to_latlng(celda)
        angulos = np.linspace(0, 2 * np.pi, 10, endpoint=False)
        densos = nodos_sinteticos(lat + .000005 * np.sin(angulos),
                                  lon + .000005 * np.cos(angulos))
        dispersos = nodos_sinteticos(lat + .003 * np.sin(angulos),
                                     lon + .004 * np.cos(angulos))
        pequenos, _ = hexagonos_adaptativos(densos, umbral=10)
        grandes, _ = hexagonos_adaptativos(dispersos, umbral=10)
        self.assertEqual(len(pequenos), 1)
        self.assertEqual(len(grandes), 1)
        self.assertGreater(pequenos.resolucion.iloc[0], grandes.resolucion.iloc[0])
        self.assertLess(pequenos.area_m2.iloc[0], grandes.area_m2.iloc[0])

    def test_coincidentes_no_se_pierden_y_se_informa_el_exceso(self):
        nodos = nodos_sinteticos([41.9] * 30, [12.5] * 30)
        estaciones, asignaciones = hexagonos_adaptativos(nodos, umbral=10, res_max=10)
        self.assertEqual(len(estaciones), 1)
        self.assertEqual(estaciones.total.iloc[0], 30)
        self.assertEqual(estaciones.resolucion.iloc[0], 10)
        self.assertTrue(estaciones.supera_umbral.iloc[0])
        self.assertEqual(len(asignaciones), 30)

    def test_geojson_longitud_latitud_y_cierre(self):
        nodos = nodos_sinteticos([41.9] * 2, [12.5] * 2)
        tabla = agregar_hexagonos(nodos)
        geo = geojson_hexagonos(tabla)
        anillo = geo['features'][0]['geometry']['coordinates'][0]
        self.assertEqual(anillo[0], anillo[-1])
        self.assertEqual(len(anillo), 7)
        self.assertTrue(all(12 < lon < 13 and 41 < lat < 43 for lon, lat in anillo))

    def test_parametros_y_coordenadas_invalidos(self):
        nodos = nodos_sinteticos([41.9], [12.5])
        for umbral in (0, -1, 2.5, True):
            with self.assertRaises(ValueError):
                hexagonos_adaptativos(nodos, umbral=umbral)
        with self.assertRaises(ValueError):
            hexagonos_adaptativos(nodos, res_min=10, res_max=9)
        with self.assertRaises(ValueError):
            agregar_hexagonos(nodos, resolucion=16)
        with self.assertRaises(ValueError):
            agregar_hexagonos(nodos.assign(lat=np.nan))
        with self.assertRaises(ValueError):
            agregar_hexagonos(nodos.assign(lat=95))


if __name__ == "__main__":
    unittest.main()
