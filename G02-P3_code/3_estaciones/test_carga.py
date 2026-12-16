"""Casos pequeños que comprueban las reglas de carga y alquiler."""

import unittest
from datetime import datetime, timedelta

import numpy as np
import pandas as pd

from carga import Bateria, simular_carga

CAP = 100.0  # batería de 100 Wh para que los porcentajes se lean directamente


def viajes(filas):
    """filas: (origen, destino, minuto de salida, minuto de llegada, consumo en Wh)."""
    base = datetime(2021, 2, 1)
    return pd.DataFrame([
        {"viaje_id": i, "estacionO": o, "estacionD": d, "consumo_Wh": c,
         "tsO": base + timedelta(minutes=sal), "tsD": base + timedelta(minutes=lle)}
        for i, (o, d, sal, lle, c) in enumerate(filas)
    ])


def estaciones(slots, stock):
    ids = [chr(ord("A") + i) for i in range(len(slots))]
    return pd.DataFrame({"estacion_id": ids, "slots": slots, "patinetes_iniciales": stock})


def bateria(inicial_pct, potencia_w=60.0):
    return Bateria(capacidad_wh=CAP, potencia_carga_w=potencia_w, rendimiento_carga=0.5,
                   inicial_pct=inicial_pct)


class CargaTest(unittest.TestCase):
    def test_no_se_alquila_por_debajo_del_minimo(self):
        r = simular_carga(viajes([("A", "B", 0, 10, 5)]), estaciones([1, 1], [1, 0]),
                          horas_franja=[], auxiliares_w=0, bateria=bateria(15))
        self.assertEqual(r["viajes"].resultado.tolist(), ["rechazado_sin_bateria"])

    def test_carga_urgente_se_detiene_en_30_fuera_de_franja(self):
        r = simular_carga(viajes([("A", "A", 600, 601, 0)]), estaciones([1], [1]),
                          horas_franja=[], auxiliares_w=0, bateria=bateria(10))
        self.assertAlmostEqual(r["bateria_final_pct"][0], 30.0)
        # 20 Wh en batería con rendimiento 0,5 son 40 Wh pedidos a la estación.
        self.assertAlmostEqual(r["energia_horaria"].to_numpy().sum(), 40.0)

    def test_en_franja_carga_hasta_el_objetivo_y_no_mas(self):
        r = simular_carga(viajes([("A", "A", 0, 1, 0)]), estaciones([1], [1]),
                          horas_franja=range(24), auxiliares_w=0, bateria=bateria(50))
        self.assertAlmostEqual(r["bateria_final_pct"][0], 90.0)
        self.assertAlmostEqual(r["energia_horaria"].to_numpy().sum(), 80.0)
        self.assertAlmostEqual(r["estaciones"].pico_W.iloc[0], 120.0)

    def test_fuera_de_franja_no_carga_por_encima_del_minimo(self):
        r = simular_carga(viajes([("A", "A", 0, 1, 0)]), estaciones([1], [1]),
                          horas_franja=[], auxiliares_w=0, bateria=bateria(50))
        self.assertAlmostEqual(r["bateria_final_pct"][0], 50.0)
        self.assertEqual(r["energia_horaria"].to_numpy().sum(), 0)

    def test_se_elige_el_patinete_con_mas_bateria(self):
        r = simular_carga(viajes([("A", "A", 0, 10, 30), ("A", "B", 20, 30, 5)]),
                          estaciones([2, 1], [2, 0]), horas_franja=[], auxiliares_w=0, bateria=bateria(90))
        v = r["viajes"]
        self.assertEqual(v.resultado.tolist(), ["atendido", "atendido"])
        self.assertNotEqual(v.patinete.iloc[0], v.patinete.iloc[1])
        self.assertAlmostEqual(v.bateria_salida_pct.iloc[1], 90.0)

    def test_reserva_de_slot_en_destino(self):
        r = simular_carga(viajes([("A", "B", 0, 10, 5), ("C", "B", 5, 15, 5)]),
                          estaciones([1, 1, 1], [1, 0, 1]), horas_franja=[], auxiliares_w=0, bateria=bateria(90))
        self.assertEqual(r["viajes"].resultado.tolist(), ["atendido", "rechazado_sin_slot_destino"])

    def test_viaje_sin_energia_suficiente_se_rechaza(self):
        r = simular_carga(viajes([("A", "B", 0, 10, 50)]), estaciones([1, 1], [1, 0]),
                          horas_franja=[], auxiliares_w=0, bateria=bateria(25))
        v = r["viajes"].iloc[0]
        self.assertEqual(v.resultado, "rechazado_sin_bateria")
        self.assertFalse(v.bateria_agotada)
        self.assertTrue(np.isnan(v.bateria_llegada_pct))

    def test_se_conserva_la_flota(self):
        r = simular_carga(viajes([("A", "B", 0, 10, 5), ("B", "A", 30, 40, 5)]),
                          estaciones([2, 2], [1, 1]), horas_franja=[], auxiliares_w=0, bateria=bateria(90))
        self.assertEqual(r["estaciones"].patinetes_finales.sum(), 2)
        self.assertTrue(np.isfinite(r["bateria_final_pct"]).all())


    def test_umbral_no_recarga_bateria_alta(self):
        b = Bateria(capacidad_wh=100, inicial_pct=70, inicio_carga_pct=30, objetivo_pct=80)
        r = simular_carga(viajes([("A", "A", 0, 1, 0)]), estaciones([1], [1]),
                          range(24), b, auxiliares_w=0)
        self.assertAlmostEqual(r["energia_horaria"].to_numpy().sum(), 0)
        self.assertAlmostEqual(r["bateria_final_pct"][0], 70)

    def test_no_carga_vehiculo_en_ruta_ni_minutos_ficticios(self):
        v = viajes([("A", "A", 0, 1, 10)])
        v.loc[0,"tsD"] = v.loc[0,"tsO"] + timedelta(seconds=30)
        b = Bateria(capacidad_wh=100, inicial_pct=90, potencia_carga_w=60,
                    inicio_carga_pct=90, objetivo_pct=90, rendimiento_carga=1)
        r = simular_carga(v, estaciones([1],[1]), range(24), b, auxiliares_w=0)
        self.assertAlmostEqual(r["energia_horaria"].iloc[0,0], 10)
        self.assertAlmostEqual(r["potencia_minuto"].iloc[0,0], 30)
        self.assertAlmostEqual(r["resumen"]["residuo_balance_Wh"], 0, places=4)

    def test_un_cargador_limita_el_pico_de_varios_vehiculos(self):
        b = Bateria(capacidad_wh=100, inicial_pct=25, potencia_carga_w=60, rendimiento_carga=.5)
        r = simular_carga(viajes([("A","A",600,601,0)]), estaciones([3],[3]),
                          range(24), b, cargadores_por_estacion=1, auxiliares_w=2)
        self.assertLessEqual(r["estaciones"].pico_W.max(),122)
        self.assertLessEqual(r["potencia_minuto"].to_numpy().max(),122.001)

    def test_redistribucion_conserva_identidad_y_energia(self):
        b = Bateria(capacidad_wh=100, inicial_pct=90)
        v = viajes([("A","B",10,20,10),("A","B",24*60+200,24*60+210,10)])
        r = simular_carga(v, estaciones([1,1],[1,0]), [], b,
                          redistribucion=True, auxiliares_w=0)
        self.assertEqual(r["viajes"].resultado.tolist(),["atendido","atendido"])
        self.assertEqual(len(r["movimientos"]),1)
        self.assertEqual(r["movimientos"].energia_Wh.iloc[0],80)
        self.assertEqual(r["viajes"].patinete.nunique(),1)
        self.assertAlmostEqual(r["bateria_final_pct"][0],70)


    def test_salida_al_alcanzar_fin_de_carga_urgente(self):
        b = Bateria(capacidad_wh=100, inicial_pct=10, potencia_carga_w=60,
                    inicio_carga_pct=50, objetivo_pct=90, rendimiento_carga=1)
        r = simular_carga(viajes([("A","A",20,21,5)]), estaciones([1],[1]), [], b,
                          auxiliares_w=0)
        self.assertEqual(r["viajes"].resultado.iloc[0], "atendido")
        self.assertAlmostEqual(r["viajes"].bateria_salida_pct.iloc[0],30)
        self.assertAlmostEqual(r["bateria_final_pct"][0],25)


if __name__ == "__main__":
    unittest.main()
