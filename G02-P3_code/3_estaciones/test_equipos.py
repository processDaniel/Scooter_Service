"""Comprobaciones de compatibilidad que cambian el dimensionamiento comercial."""
import unittest
from pathlib import Path
import pandas as pd
import numpy as np
from equipos import comprobar_diseno, parametros_bateria
from energia import produccion_solar, temperatura_2021, auxiliares_suministro
from carga import Bateria, simular_carga

RAIZ=next(p for p in (Path.cwd(),*Path.cwd().parents) if (p/'requirements.txt').exists())

class EquiposTest(unittest.TestCase):
    def test_panel_unico_no_arranca_el_mppt(self):
        self.assertFalse(comprobar_diseno(RAIZ,1,45,4)['factible_electrica'])
    def test_cuatro_modulos_caben_y_respetan_envolvente(self):
        r=comprobar_diseno(RAIZ,4,60,4)
        self.assertTrue(r['factible'])
        self.assertGreaterEqual(r['Vmp_caliente_envolvente_V'],80)
        self.assertLess(r['Voc_frio_envolvente_V'],550)
    def test_no_se_acepta_bateria_teorica_de_dos_kwh(self):
        with self.assertRaises(ValueError):parametros_bateria(RAIZ,2)
    def test_potencia_limitada_por_inversor(self):
        self.assertEqual(parametros_bateria(RAIZ,8)['potencia_bateria_w'],3000)
    def test_horas_2021_completas_y_convertidas(self):
        idx=pd.date_range('2021-02-01',periods=672,freq='h')
        p=produccion_solar(RAIZ,idx,45)
        self.assertEqual(len(p),672)
        self.assertTrue(np.isfinite(p).all())
        self.assertTrue((p[p.index.hour==0]==0).all())
    def test_armario_necesita_calefaccion_con_menos_de_cinco_grados(self):
        idx=pd.date_range('2021-02-01',periods=672,freq='h')
        t=temperatura_2021(RAIZ,idx)
        a=auxiliares_suministro(RAIZ,idx,4,4)
        self.assertTrue((a[t<5]>11).all())
        self.assertTrue((a[t>=5]==11).all())
    def test_fase_cv_reduce_la_potencia_con_soc_alto(self):
        base=pd.Timestamp('2021-02-01')
        v=pd.DataFrame({'viaje_id':[0],'tsO':[base+pd.Timedelta(hours=23)],'tsD':[base+pd.Timedelta(hours=23,minutes=1)],
                        'estacionO':['A'],'estacionD':['A'],'consumo_Wh':[0.]})
        est=pd.DataFrame({'estacion_id':['A'],'slots':[1],'patinetes_iniciales':[1]})
        b=Bateria(inicial_pct=85,soc_inicio_cv_pct=80,potencia_carga_w=84)
        r=simular_carga(v,est,range(24),b,auxiliares_w=0)
        self.assertLess(r['estaciones'].pico_W.max(),84/.9)
        self.assertAlmostEqual(r['bateria_final_pct'][0],90)

    def test_registro_soc_conserva_energia_de_recarga(self):
        base=pd.Timestamp('2021-02-01')
        v=pd.DataFrame({'viaje_id':[0],'tsO':[base],'tsD':[base+pd.Timedelta(minutes=1)],
            'estacionO':['A'],'estacionD':['A'],'consumo_Wh':[10.]})
        est=pd.DataFrame({'estacion_id':['A'],'slots':[1],'patinetes_iniciales':[1]})
        r=simular_carga(v,est,range(24),Bateria(),auxiliares_w=0,registrar_cargas_estaciones=['A'])
        t=r['tramos_carga']
        self.assertAlmostEqual(t.energia_bateria_Wh.sum(),10,places=5)
        self.assertAlmostEqual(t.energia_entrada_Wh.sum(),10/.9,places=5)
        self.assertTrue(t.SOC_fin_pct.ge(t.SOC_inicio_pct).all())

if __name__=='__main__':unittest.main()
