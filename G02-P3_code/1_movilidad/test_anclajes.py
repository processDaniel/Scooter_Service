"""Comprobaciones del dimensionado de anclajes por uso horario."""

import unittest

import numpy as np
import pandas as pd

from anclajes import amplitud_diaria, amplitud_por_eventos, dimensionar_anclajes, perfiles_horarios


def eventos(*filas):
    """filas: (estacion, tipo, instante)."""
    return pd.DataFrame(filas, columns=["estacion_id", "tipo", "instante"])


class AnclajesTest(unittest.TestCase):
    def test_salidas_por_la_manana_y_llegadas_por_la_tarde(self):
        # 3 patinetes salen a las 8 y vuelven a las 18: hacen falta 3 anclajes llenos al empezar.
        datos = eventos(*[("E1", "O", "2021-02-01 08:10")] * 3,
                        *[("E1", "D", "2021-02-01 18:20")] * 3)
        salidas, llegadas, _, _ = perfiles_horarios(datos)
        amplitud, iniciales = amplitud_diaria(salidas, llegadas)
        self.assertEqual(amplitud[0, 0], 3)
        self.assertEqual(iniciales[0, 0], 3)

    def test_llegadas_netas_requieren_huecos_libres(self):
        datos = eventos(("E1", "D", "2021-02-01 09:00"), ("E1", "D", "2021-02-01 10:00"),
                        ("E1", "O", "2021-02-01 20:00"))
        salidas, llegadas, _, _ = perfiles_horarios(datos)
        amplitud, iniciales = amplitud_diaria(salidas, llegadas)
        self.assertEqual(amplitud[0, 0], 2)
        self.assertEqual(iniciales[0, 0], 0)

    def test_cota_horaria_no_subestima_el_calculo_exacto(self):
        rng = np.random.default_rng(3)
        n = 400
        instantes = (pd.Timestamp("2021-02-01")
                     + pd.to_timedelta(rng.integers(0, 7 * 24 * 3600, n), unit="s"))
        datos = eventos(*zip(["E1"] * n, rng.choice(["O", "D"], n), instantes))
        salidas, llegadas, _, dias = perfiles_horarios(datos)
        horaria, _ = amplitud_diaria(salidas, llegadas)
        exacta = amplitud_por_eventos(datos).reindex(dias, fill_value=0).to_numpy()
        self.assertTrue((horaria[0] >= exacta).all())

    def test_dias_sin_actividad_cuentan_en_el_cuantil(self):
        datos = eventos(*[("E1", "O", "2021-02-01 08:00")] * 5,
                        ("E2", "O", "2021-02-10 08:00"))
        tabla, (_, _, _, dias) = dimensionar_anclajes(datos, cuantil=.5, margen=0, anclajes_min=0)
        self.assertEqual(len(dias), 10)
        e1 = tabla.set_index("estacion_id").loc["E1"]
        self.assertEqual(e1.dias_con_actividad, 1)
        self.assertEqual(e1.anclajes, 0)
        self.assertEqual(e1.amplitud_max, 5)

    def test_margen_minimo_y_factor_demanda(self):
        datos = eventos(*[("E1", "O", "2021-02-01 08:00")] * 10)
        base, _ = dimensionar_anclajes(datos, cuantil=1, margen=.2, anclajes_min=4)
        self.assertEqual(base.anclajes.iloc[0], 12)
        minimo, _ = dimensionar_anclajes(datos.iloc[:1], cuantil=1, margen=0, anclajes_min=4)
        self.assertEqual(minimo.anclajes.iloc[0], 4)
        doble, _ = dimensionar_anclajes(datos, cuantil=1, margen=0, factor_demanda=2)
        self.assertEqual(doble.anclajes.iloc[0], 20)

    def test_parametros_invalidos(self):
        datos = eventos(("E1", "O", "2021-02-01 08:00"))
        for kwargs in ({"cuantil": 0}, {"cuantil": 1.5}, {"margen": -1}, {"factor_demanda": 0}):
            with self.assertRaises(ValueError):
                dimensionar_anclajes(datos, **kwargs)
        with self.assertRaises(ValueError):
            perfiles_horarios(datos.assign(tipo="X"))


if __name__ == "__main__":
    unittest.main()
