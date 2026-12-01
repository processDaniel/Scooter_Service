"""Balance energético, coherencia del DEM y topología de calles, sin red externa."""
import gzip,json,tempfile,unittest
from pathlib import Path
import numpy as np
import networkx as nx
from geografia import Relieve,construir_red,distancia_m,permitir,interpolar_estructuras
from modelo_fisico import energia_perfil,perfiles_bateria

P=json.loads((Path(__file__).parent/'parametros.json').read_text())

class ConsumoTest(unittest.TestCase):
    def test_ejemplo_docente_936Wh_y_30h(self):
        p={**P,'masa_vehiculo_kg':0.,'masa_conductor_kg':0.,'area_frontal_m2':0.,
           'potencia_auxiliar_W':36*.26,'eta_descarga':1.}
        r=energia_perfil([0,1000],[0,0],1000,3600,p)
        self.assertAlmostEqual(r['energia_bateria_Wh'],9.36)
        self.assertAlmostEqual(280.8/r['energia_bateria_Wh'],30)

    def test_rodadura_y_unidades(self):
        r=energia_perfil([0,1000],[0,0],1000,300,P)
        m=P['masa_vehiculo_kg']+P['masa_conductor_kg']
        self.assertAlmostEqual(r['trabajo_rodadura_rueda_Wh'],P['coef_rodadura']*m*P['g_m_s2']*1000/3600)
        self.assertAlmostEqual(r['energia_recarga_Wh']*P['eta_carga_total'],r['energia_bateria_Wh'])
        self.assertAlmostEqual(r['energia_bateria_Wh'],r['energia_traccion_bateria_Wh']+r['energia_aceleraciones_bateria_Wh']+r['energia_auxiliares_bateria_Wh'])

    def test_subida_y_bajada_no_se_cancelan(self):
        llano=energia_perfil([0,500,1000],[0,0,0],1000,300,P)
        cerro=energia_perfil([0,500,1000],[0,30,0],1000,300,P)
        self.assertAlmostEqual(cerro['trabajo_pendiente_neto_rueda_Wh'],0)
        self.assertGreater(cerro['energia_bateria_Wh'],llano['energia_bateria_Wh'])
        self.assertGreater(cerro['trabajo_frenado_rueda_Wh'],0)

    def test_descenso_y_regeneracion_sin_energia_negativa(self):
        base=energia_perfil([0,1000],[100,0],1000,300,P)
        regen=energia_perfil([0,1000],[100,0],1000,300,{**P,'eta_regeneracion_total':.15})
        self.assertGreaterEqual(regen['energia_bateria_Wh'],0)
        self.assertLessEqual(regen['energia_bateria_Wh'],base['energia_bateria_Wh'])

    def test_reescalado_conserva_desnivel(self):
        r=energia_perfil([0,500,1000],[10,20,30],2000,600,P)
        m=P['masa_vehiculo_kg']+P['masa_conductor_kg']
        self.assertAlmostEqual(r['trabajo_pendiente_neto_rueda_Wh'],m*P['g_m_s2']*20/3600)

    def test_no_suma_baterias_de_ejemplos_distintos(self):
        bs=perfiles_bateria()
        for b in bs:self.assertAlmostEqual(b['capacidad_Wh'],b['tension_V']*b['capacidad_Ah'])
        self.assertEqual(bs[2]['capacidad_Wh'],5244)
        self.assertNotEqual(bs[0]['capacidad_Wh'],bs[1]['capacidad_Wh'])

    def test_parametros_invalidos(self):
        for p in [{**P,'eta_motor':0},{**P,'eta_descarga':1.2},{**P,'masa_conductor_kg':-1}]:
            with self.assertRaises(ValueError):energia_perfil([0,10],[0,0],10,10,p)
        for x,z,d,t in [([0,0],[0,0],10,10),([0,10],[0,np.nan],10,10),([0,10],[0,0],10,0)]:
            with self.assertRaises(ValueError):energia_perfil(x,z,d,t,P)

    def test_dem_bilineal_y_nodata(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'dem.gz'
            with gzip.open(p,'wb') as f:f.write(np.arange(9,dtype='>i2').reshape(3,3).tobytes())
            dem=Relieve(p)
            self.assertEqual(float(dem.alturas(42,12)),0)
            self.assertEqual(float(dem.alturas(41,13)),8)
            self.assertAlmostEqual(float(dem.alturas(41.75,12.25)),2)
            with self.assertRaises(ValueError):dem.alturas(43,12)
            a=np.arange(9,dtype='>i2');a[0]=-32768
            with gzip.open(p,'wb') as f:f.write(a.tobytes())
            self.assertTrue(np.isnan(Relieve(p).alturas(41.75,12.25)))

    def test_red_curva_dirigida_y_no_recta(self):
        elementos=[{'type':'node','id':1,'lat':41.9,'lon':12.48},
                   {'type':'node','id':2,'lat':41.91,'lon':12.48},
                   {'type':'node','id':3,'lat':41.91,'lon':12.5},
                   {'type':'way','id':10,'nodes':[1,2],'tags':{'highway':'residential','oneway':'yes'}},
                   {'type':'way','id':11,'nodes':[2,3],'tags':{'highway':'residential'}}]
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'osm.gz'
            with gzip.open(p,'wt') as f:json.dump({'elements':elementos},f)
            g=construir_red(p)
            camino=nx.shortest_path(g,1,3,weight='length')
            longitud=nx.path_weight(g,camino,'length')
            self.assertGreater(longitud,float(distancia_m(41.9,12.48,41.91,12.5)))
            self.assertFalse(g.has_edge(2,1))
            self.assertTrue(g.has_edge(3,2))

    def test_exclusiones_de_acceso(self):
        self.assertFalse(permitir({'highway':'steps'}))
        self.assertFalse(permitir({'highway':'residential','bicycle':'no'}))
        self.assertFalse(permitir({'highway':'service','access':'private'}))
        self.assertFalse(permitir({'highway':'footway'}))
        self.assertTrue(permitir({'highway':'footway','bicycle':'designated'}))

    def test_puente_no_sigue_el_cauce_y_conserva_accesos(self):
        x=np.array([0,30,60,90,120],dtype=float)
        z=np.array([20,20,0,20,20],dtype=float)
        c=interpolar_estructuras(x,z,[(30,90)])
        self.assertTrue(np.allclose(c,20))
        self.assertEqual(c[0],z[0]);self.assertEqual(c[-1],z[-1])

if __name__=='__main__':unittest.main()
