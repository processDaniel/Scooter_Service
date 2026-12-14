"""Comprobaciones del reparto de nodos y de los límites del refinamiento."""

import unittest

import h3
import numpy as np
import pandas as pd

from hexagonos import (agregar_hexagonos, crear_nodos, geojson_hexagonos, hexagonos_adaptativos,
                       revisar_estaciones)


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

    def test_revision_elimina_fusiona_y_conserva_los_nodos(self):
        # Cuatro grupos separados unos 5 km, cada uno en su propia celda
        lat = [41.90] * 6 + [41.95] * 4 + [42.00] * 2 + [42.05] * 2
        nodos = nodos_sinteticos(lat, [12.5] * len(lat))
        estaciones, asignaciones = hexagonos_adaptativos(nodos, umbral=10, res_max=8)
        a, b, c, d = [asignaciones.celda_h3[i] for i in (0, 6, 10, 12)]
        self.assertEqual(len({a, b, c, d}), 4)
        tabla, base = revisar_estaciones(
            estaciones, asignaciones, eliminar=[d], fusiones=[[a, b]], umbral=10)
        por_celda = tabla.set_index("celda_h3")
        self.assertEqual(set(por_celda.index), {a, c})
        # La fusión conserva el identificador de la primera celda y suma sus nodos
        original = estaciones.set_index("celda_h3")
        self.assertEqual(por_celda.estacion_id[a], original.estacion_id[a])
        self.assertEqual(por_celda.total[a], 10)
        self.assertEqual(por_celda.celdas_h3[a].split(), [a, b])
        # Los nodos de la eliminada pasan a la más cercana y no se pierde ninguno
        self.assertEqual(por_celda.total[c], 4)
        self.assertTrue((base.celda_h3[12:] == c).all())
        self.assertEqual(tabla.total.sum(), len(nodos))
        self.assertEqual(tabla.balance.sum(), nodos.tipo.eq("D").sum() - nodos.tipo.eq("O").sum())
        # La tabla de entrada no se modifica
        self.assertEqual(len(estaciones), 4)

    def test_revision_vacia_no_cambia_nada_y_valida_celdas(self):
        nodos = nodos_sinteticos([41.90] * 4 + [41.95] * 4, [12.5] * 8)
        estaciones, asignaciones = hexagonos_adaptativos(nodos, umbral=10, res_max=8)
        tabla, base = revisar_estaciones(estaciones, asignaciones, umbral=10)
        pd.testing.assert_frame_equal(tabla[estaciones.columns], estaciones, check_dtype=False)
        pd.testing.assert_frame_equal(base, asignaciones)
        celda = estaciones.celda_h3[0]
        for eliminar, fusiones in ((["no_existe"], []), ([celda], [[celda, estaciones.celda_h3[1]]]),
                                   ([], [[celda]]), (list(estaciones.celda_h3), [])):
            with self.assertRaises(ValueError):
                revisar_estaciones(estaciones, asignaciones, eliminar, fusiones)


if __name__ == "__main__":
    unittest.main()
