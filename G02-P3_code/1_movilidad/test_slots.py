"""Casos de red que detectan pérdidas de flota, reservas y llegadas ficticias."""

import unittest
from datetime import datetime, timedelta

import numpy as np
import pandas as pd

from slots import (dimensionar_referencia, elegir_diseno, explorar_disenos,
                   instantes_redistribucion, preparar_eventos, simular)


def viajes(filas):
    base = datetime(2021, 2, 1)
    return pd.DataFrame([
        {"viaje_id": i, "estacionO": o, "estacionD": d,
         "tsO": base + timedelta(seconds=sal),
         "tsD": base + timedelta(seconds=lle)}
        for i, (o, d, sal, lle) in enumerate(filas)
    ])


def diseno(ids, slots, stock):
    return pd.DataFrame({"estacion_id": ids, "slots": slots, "patinetes_iniciales": stock})


class SlotsTest(unittest.TestCase):
    def test_referencia_fisica_y_reserva_son_diferentes(self):
        plan = preparar_eventos(viajes([("A", "B", 0, 10), ("B", "C", 8, 20)]), ["A", "B", "C"])
        ref = dimensionar_referencia(plan).set_index("estacion_id")
        self.assertEqual(ref.loc["B", "slots_fisicos_min"], 1)
        self.assertEqual(ref.loc["B", "slots_reserva_min"], 2)
        fisico = diseno(plan.estaciones, ref.slots_fisicos_min, ref.patinetes_iniciales_min)
        self.assertEqual(simular(plan, fisico)["estados"].tolist(), [3, 1])
        reservado = diseno(plan.estaciones, ref.slots_reserva_min, ref.patinetes_iniciales_min)
        self.assertEqual(simular(plan, reservado)["resumen"]["servicio_pct"], 100)

    def test_viaje_rechazado_no_crea_llegada(self):
        plan = preparar_eventos(viajes([("A", "B", 0, 10), ("B", "A", 20, 30)]), ["A", "B"])
        resultado = simular(plan, diseno(plan.estaciones, [1, 1], [0, 0]))
        self.assertEqual(resultado["estados"].tolist(), [2, 2])
        self.assertEqual(resultado["por_estacion"].patinetes_finales.sum(), 0)

    def test_reserva_impide_promesas_incompatibles(self):
        plan = preparar_eventos(viajes([("A", "B", 0, 10), ("C", "B", 5, 15)]), ["A", "B", "C"])
        resultado = simular(plan, diseno(plan.estaciones, [1, 1, 1], [1, 0, 1]),
                            registrar_estaciones=plan.estaciones, tiempos_ocupacion=True)
        self.assertEqual(resultado["estados"].tolist(), [1, 3])
        self.assertEqual(resultado["resumen"]["devoluciones_fallidas"], 0)
        self.assertEqual(resultado["por_estacion"].patinetes_finales.sum(), 2)
        traza = resultado["traza"]
        self.assertTrue((traza.ocupados + traza.reservados <= traza.slots).all())
        self.assertTrue(traza.disponibles.between(0, traza.ocupados).all())

    def test_llegada_y_disponibilidad_antes_de_salida_simultanea(self):
        v = viajes([("A", "B", 0, 10), ("B", "C", 10, 20)])
        plan = preparar_eventos(v, ["A", "B", "C"])
        d = diseno(plan.estaciones, [1, 1, 1], [1, 0, 0])
        self.assertEqual(simular(plan, d)["estados"].tolist(), [1, 1])
        lento = preparar_eventos(v, plan.estaciones, recarga_min=1)
        resultado = simular(lento, d)
        self.assertEqual(resultado["estados"].tolist(), [1, 2])
        self.assertEqual(resultado["por_estacion"].cargando_finales.sum(), 1)

    def test_viaje_interno_libera_y_reserva_su_propio_anclaje(self):
        plan = preparar_eventos(viajes([("A", "A", 0, 10)]), ["A"])
        resultado = simular(plan, diseno(["A"], [1], [1]), tiempos_ocupacion=True)
        self.assertEqual(resultado["resumen"]["servicio_pct"], 100)
        self.assertEqual(resultado["por_estacion"].patinetes_finales.iloc[0], 1)
        self.assertEqual(resultado["por_estacion"].tiempo_sin_patinete_pct.iloc[0], 100)

    def test_referencia_reproduce_todos_los_viajes_con_indisponibilidad(self):
        v = viajes([("A", "B", 0, 10), ("B", "A", 20, 30),
                    ("A", "A", 40, 50), ("A", "B", 45, 70)])
        for minutos in [0, 1, 10]:
            plan = preparar_eventos(v, ["A", "B", "C"], recarga_min=minutos)
            ref = dimensionar_referencia(plan)
            d = ref.rename(columns={"slots_reserva_min": "slots", "patinetes_iniciales_min": "patinetes_iniciales"})
            r = simular(plan, d)
            self.assertEqual(r["resumen"]["servicio_pct"], 100)
            self.assertEqual(r["por_estacion"].patinetes_finales.sum(), d.patinetes_iniciales.sum())

    def test_stock_no_se_reinicia_al_cambiar_de_dia(self):
        plan = preparar_eventos(viajes([("A", "B", 0, 10), ("A", "B", 86400, 86410)]), ["A", "B"])
        r = simular(plan, diseno(["A", "B"], [1, 2], [1, 0]))
        self.assertEqual(r["estados"].tolist(), [1, 2])

    def test_redistribucion_nocturna_devuelve_el_inventario(self):
        dia = 86400
        v = viajes([("A", "B", 36000, 36600), ("A", "B", dia + 36000, dia + 36600),
                    ("A", "B", 2 * dia + 36000, 2 * dia + 36600)])
        plan = preparar_eventos(v, ["A", "B"])
        noches = instantes_redistribucion(plan, cada_dias=1, hora=3)
        self.assertEqual(len(noches), 2)
        d = diseno(["A", "B"], [1, 3], [1, 0])
        self.assertEqual(simular(plan, d)["estados"].tolist(), [1, 2, 2])
        r = simular(plan, d, registrar_estaciones=["A", "B"], redistribuciones=noches)
        self.assertEqual(r["estados"].tolist(), [1, 1, 1])
        self.assertEqual(r["resumen"]["patinetes_redistribuidos"], 2)
        self.assertEqual(r["por_estacion"].patinetes_finales.sum(), 1)
        traza = r["traza"]
        self.assertTrue((traza.ocupados + traza.reservados <= traza.slots).all())
        ref = dimensionar_referencia(plan, noches).set_index("estacion_id")
        self.assertEqual(ref.loc["A", "patinetes_iniciales_min"], 1)
        self.assertEqual(ref.loc["A", "balance_final"], -3)
        self.assertEqual(dimensionar_referencia(plan).set_index("estacion_id")
                         .loc["A", "patinetes_iniciales_min"], 3)

    def test_redistribucion_no_mueve_patinetes_en_transito_ni_llena_de_mas(self):
        dia = 86400
        v = viajes([("A", "B", dia - 600, dia + 4 * 3600), ("B", "A", dia + 5 * 3600, dia + 5 * 3600 + 60)])
        plan = preparar_eventos(v, ["A", "B"])
        noches = instantes_redistribucion(plan, cada_dias=1, hora=3)
        r = simular(plan, diseno(["A", "B"], [1, 1], [1, 0]), redistribuciones=noches)
        self.assertEqual(r["resumen"]["patinetes_redistribuidos"], 0)
        self.assertEqual(r["estados"].tolist(), [1, 1])

    def test_seleccion_cumple_servicio_y_modulos(self):
        plan = preparar_eventos(viajes([("A", "B", 0, 10), ("B", "A", 20, 30)]), ["A", "B"])
        ref = dimensionar_referencia(plan)
        tabla, disenos = explorar_disenos(plan, ref, [.5, 1], modulo_slots=3, minimo_solicitudes_local=1)
        elegido, d = elegir_diseno(tabla, disenos, objetivo_pct=100, objetivo_local_pct=100)
        self.assertEqual(elegido.servicio_pct, 100)
        self.assertTrue((d.slots % 3 == 0).all())
        self.assertEqual(simular(plan, d)["resumen"]["servicio_pct"], 100)
        for fila in tabla.itertuples():
            compacto = simular(plan, disenos[fila.diseno_id])
            self.assertEqual(compacto["resumen"]["servicio_pct"], fila.servicio_pct)
            self.assertEqual(compacto["resumen"]["slots_totales"], fila.slots_totales)

    def test_rechaza_disenos_y_eventos_invalidos(self):
        v = viajes([("A", "B", 0, 10)])
        plan = preparar_eventos(v, ["A", "B"])
        for d in [diseno(["A", "B"], [1, 1], [2, 0]),
                  diseno(["A", "B"], [1.5, 1], [1, 0]),
                  diseno(["A", "B"], [1, 1], [np.nan, 0])]:
            with self.assertRaises(ValueError):
                simular(plan, d)
        with self.assertRaises(ValueError):
            preparar_eventos(v, ["A"])
        with self.assertRaises(ValueError):
            preparar_eventos(pd.concat([v, v]), ["A", "B"])
        with self.assertRaises(ValueError):
            preparar_eventos(v.assign(tsD=v.tsO), ["A", "B"])
        with self.assertRaises(ValueError):
            preparar_eventos(v, ["A", "B"], recarga_min=-1)


if __name__ == "__main__":
    unittest.main()
