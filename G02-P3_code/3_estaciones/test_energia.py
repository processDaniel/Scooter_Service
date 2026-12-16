"""Balances físicos y tratamiento del SOC inicial del almacenamiento."""
import unittest
import numpy as np
import pandas as pd
from energia import despachar

class BalanceTest(unittest.TestCase):
    def test_bateria_sin_solar_no_aporta_energia_gratis(self):
        idx=pd.date_range('2021-02-01',periods=120,freq='min')
        carga=pd.Series(100.,index=idx)
        r=despachar(carga,carga*0,paneles=0,bateria_kwh=1)
        self.assertAlmostEqual(r['red_kWh'],.2)
        self.assertAlmostEqual(r['autonomia_energia_pct'],0)

    def test_desfase_solar_y_carga_con_perdidas_y_soc_periodico(self):
        idx=pd.date_range('2021-02-01',periods=120,freq='min')
        carga=pd.Series(np.r_[np.zeros(60),np.full(60,100)],index=idx)
        solar=pd.Series(np.r_[np.full(60,200),np.zeros(60)],index=idx)
        r,t=despachar(carga,solar,paneles=1,bateria_kwh=1,detalle=True)
        self.assertAlmostEqual(r['red_kWh'],0)
        self.assertGreater(r['perdidas_bateria_kWh'],0)
        self.assertLess(abs(r['delta_SOC_periodo_Wh']),.01)
        self.assertLess(abs(r['residuo_balance_Wh']),1e-6)
        np.testing.assert_allclose(t.solar_Wh+t.red_Wh+t.descarga_bateria_Wh,
                                   t.demanda_Wh+t.carga_bateria_Wh+t.excedente_Wh)

    def test_capacidad_grande_no_elimina_limite_de_potencia(self):
        idx=pd.date_range('2021-02-01',periods=120,freq='min')
        carga=pd.Series(np.r_[np.zeros(60),np.full(60,200)],index=idx)
        solar=pd.Series(np.r_[np.full(60,400),np.zeros(60)],index=idx)
        r=despachar(carga,solar,paneles=1,bateria_kwh=1,c_rate=.1)
        self.assertGreaterEqual(r['red_kWh'],.1-1e-8)

    def test_solar_directa_se_utiliza_sin_bateria(self):
        idx=pd.date_range('2021-02-01',periods=60,freq='min')
        carga=pd.Series(100.,index=idx)
        r=despachar(carga,carga*2,paneles=1,bateria_kwh=0)
        self.assertAlmostEqual(r['autonomia_energia_pct'],100)
        self.assertAlmostEqual(r['vertido_kWh'],.1)

if __name__ == '__main__':
    unittest.main()
