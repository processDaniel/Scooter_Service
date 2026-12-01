"""Pipeline reproducible: fuentes cacheadas, 25.186 viajes y balance físico."""
from pathlib import Path
from datetime import datetime, timezone
from importlib.metadata import version
import argparse
import gzip
import hashlib
import json
import time

import numpy as np
import pandas as pd

from geografia import Relieve, Rutas, construir_red, distancia_m
from modelo_fisico import energia_perfil, perfiles_bateria

BASE = Path(__file__).resolve().parent
RAIZ = BASE.parents[1]

def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def leer_rutas():
    with gzip.open(BASE/'resultados/rutas_perfiles.jsonl.gz','rt',encoding='utf-8') as f:
        for linea in f:
            yield json.loads(linea)

def obtener_ruta(viaje_id):
    for r in leer_rutas():
        if r['viaje_id'] == int(viaje_id): return r
    raise KeyError(viaje_id)

def escenarios(p):
    bajo = {**p,'masa_conductor_kg':60.,'coef_rodadura':.010,'coef_aerodinamico':.7,
            'eta_motor':.9,'eta_descarga':.98,'potencia_auxiliar_W':3.,'paradas_adicionales_por_km':0.}
    alto = {**p,'masa_conductor_kg':95.,'coef_rodadura':.025,'area_frontal_m2':.6,
            'coef_aerodinamico':1.,'eta_motor':.7,'eta_descarga':.9,
            'potencia_auxiliar_W':8.,'paradas_adicionales_por_km':1.5,
            'fraccion_tiempo_movimiento':.85,'viento_contrario_m_s':2.}
    return bajo,alto

def ejecutar(rehacer_rutas=False):
    t0=time.monotonic()
    p=json.loads((BASE/'parametros.json').read_text(encoding='utf-8'))
    for carpeta in ['resultados','figuras','mapas']:(BASE/carpeta).mkdir(parents=True,exist_ok=True)
    fuentes=BASE/'fuentes'
    for nombre in ['red_roma_osm.json.gz','N41E012.hgt.gz','procedencia.json']:
        if not (fuentes/nombre).is_file():
            raise FileNotFoundError(f'Falta {nombre}; ejecuta primero python preparar_fuentes.py desde 2_consumo/.')
    datos=pd.read_csv(RAIZ/'data/raw/rome_u_journeys.csv',dtype={'idS':'string'})
    datos.insert(0,'viaje_id',np.arange(len(datos)))
    for campo in ['tsO','tsD']:datos[campo]=pd.to_datetime(datos[campo],format='%d/%m/%Y %H:%M:%S')
    ids_validos=set(pd.read_csv(RAIZ/'data/processed/viajes_validos.csv',usecols=['viaje_id']).viaje_id)
    datos['valido_eda']=datos.viaje_id.isin(ids_validos)
    firma={'csv':sha(RAIZ/'data/raw/rome_u_journeys.csv'),'osm':sha(fuentes/'red_roma_osm.json.gz'),
           'dem':sha(fuentes/'N41E012.hgt.gz'),'geografia':sha(BASE/'geografia.py'),
           'paso_m':p['paso_perfil_m'],'sigma':p['suavizado_sigma_muestras'],
           'interpolar_estructuras':p.get('interpolar_puentes_tuneles',True)}
    dem=Relieve(fuentes/'N41E012.hgt.gz')
    print('Construyendo red dirigida OSM...',flush=True)
    g=construir_red(fuentes/'red_roma_osm.json.gz')
    (BASE/'resultados/red_resumen.json').write_text(json.dumps(g.graph,indent=2)+'\n')
    cache=BASE/'resultados/rutas_perfiles.jsonl.gz'
    meta=BASE/'resultados/firma_rutas.json'
    reutilizar=cache.is_file() and meta.is_file() and json.loads(meta.read_text()) == firma and not rehacer_rutas
    if not reutilizar:
        motor=Rutas(g,dem,p)
        n_o=motor.snap(datos.latO.to_numpy(),datos.lonO.to_numpy())
        n_d=motor.snap(datos.latD.to_numpy(),datos.lonD.to_numpy())
        temporal=cache.with_suffix('.temporal.gz')
        with gzip.open(temporal,'wt',encoding='utf-8') as f:
            for i,fila in enumerate(datos.itertuples(index=False)):
                r=motor.perfil(fila,n_o[i],n_d[i])
                f.write(json.dumps(r,separators=(',',':'),ensure_ascii=False)+'\n')
                if (i+1)%500 == 0:print(f'Rutas: {i+1:,}/{len(datos):,}; {time.monotonic()-t0:.1f} s',flush=True)
        temporal.replace(cache)
        meta.write_text(json.dumps(firma,indent=2)+'\n')
    else:print('Reutilizando todos los perfiles geográficos cacheados.',flush=True)
    bajo,alto=escenarios(p)
    tabla=[]
    registros=datos.set_index('viaje_id')
    for i,r in enumerate(leer_rutas()):
        fila=registros.loc[r['viaje_id']]
        d,t=float(fila.dis),float(fila.tt)
        salida={k:v for k,v in r.items() if k not in ['coordenadas_latlon','x_m','z_m','z_bruta_m']}
        salida['distancia_recta_m']=float(distancia_m(fila.latO,fila.lonO,fila.latD,fila.lonD))
        salida['energia_contrafactual_plano_Wh']=energia_perfil([0,d],[0,0],d,t,p)['energia_bateria_Wh']
        salida['altura_dem_origen_m']=float(dem.alturas(fila.latO,fila.lonO))
        salida['altura_dem_destino_m']=float(dem.alturas(fila.latD,fila.lonD))
        if r['estado_ruta']=='ruta_estimada_osm':
            x,z=r['x_m'],r['z_m']
            salida.update(energia_perfil(x,z,d,t,p))
            salida['energia_ruta_vial_Wh']=energia_perfil(x,z,r['distancia_ruta_conectores_m'],t,p)['energia_bateria_Wh']
            salida['energia_escenario_bajo_Wh']=energia_perfil(x,z,d,t,bajo)['energia_bateria_Wh']
            salida['energia_escenario_alto_Wh']=energia_perfil(x,z,d,t,alto)['energia_bateria_Wh']
            salida['energia_regeneracion_15pct_Wh']=energia_perfil(x,z,d,t,{**p,'eta_regeneracion_total':.15})['energia_bateria_Wh']
            salida['impacto_relieve_Wh']=salida['energia_bateria_Wh']-salida['energia_contrafactual_plano_Wh']
            salida['ratio_distancia_registrada_ruta']=d/r['distancia_ruta_conectores_m']
            salida['diferencia_registrada_ruta_m']=d-r['distancia_ruta_conectores_m']
        tabla.append(salida)
        if (i+1)%5000==0:print(f'Consumo físico: {i+1:,}/{len(datos):,}',flush=True)
    viajes=datos.merge(pd.DataFrame(tabla),on='viaje_id',validate='one_to_one')
    asignados=pd.read_csv(RAIZ/'results/tables/ubicacion_estaciones/viajes_estaciones.csv',
                         usecols=['viaje_id','estacionO','estacionD'])
    viajes=viajes.merge(asignados,on='viaje_id',how='left',validate='one_to_one')
    viajes['estimacion_disponible']=viajes.energia_bateria_Wh.notna()
    viajes['distancia_incoherente_recta']=viajes.dis < viajes.distancia_recta_m-50
    viajes['snap_lejano']=viajes[['snapO_m','snapD_m']].max(axis=1)>p['snap_advertencia_m']
    viajes['distancia_ruta_discrepante']=~viajes.ratio_distancia_registrada_ruta.between(.7,1.5)
    viajes['pendiente_extrema_proxy']=viajes.pendiente_max_ruta_pct>p['pendiente_advertencia_pct']
    viajes['perfil_puentes_tuneles']=viajes.fraccion_puentes_tuneles.gt(0)
    viajes['velocidad_modelada_sobre_26']=viajes.velocidad_modelada_kmh.gt(26)
    banderas=['distancia_incoherente_recta','snap_lejano','distancia_ruta_discrepante',
              'pendiente_extrema_proxy','perfil_puentes_tuneles','velocidad_modelada_sobre_26']
    viajes['advertencias']=viajes.apply(lambda r:';'.join(k for k in banderas if r[k]),axis=1)
    validos=viajes[viajes.valido_eda].copy()
    validos['fecha']=validos.tsO.dt.strftime('%Y-%m-%d')
    def agrupar(df,claves):
        a=df.groupby(claves,dropna=False).agg(
            viajes=('viaje_id','size'),viajes_modelados=('estimacion_disponible','sum'),
            distancia_registrada_km=('dis',lambda s:s.sum()/1000),
            energia_bateria_Wh=('energia_bateria_Wh',lambda s:s.sum(min_count=1)),
            energia_recarga_Wh=('energia_recarga_Wh',lambda s:s.sum(min_count=1)),
            energia_baja_Wh=('energia_escenario_bajo_Wh',lambda s:s.sum(min_count=1)),
            energia_alta_Wh=('energia_escenario_alto_Wh',lambda s:s.sum(min_count=1)),
            ascenso_proxy_m=('ascenso_ruta_m',lambda s:s.sum(min_count=1)),
        ).reset_index()
        a['cobertura_modelo_pct']=100*a.viajes_modelados/a.viajes
        # El denominador de intensidad energética incluye solo los viajes modelados.
        dist_modelada=df[df.estimacion_disponible].groupby(claves,dropna=False).dis.sum()/1000
        dm=a.set_index(claves).index.map(dist_modelada)
        a['consumo_ponderado_Wh_km']=np.divide(a.energia_bateria_Wh,np.asarray(dm,dtype=float),
                                            out=np.full(len(a),np.nan),where=np.asarray(dm,dtype=float)>0)
        return a
    tablas={
        'viajes_consumo':viajes,'consumo_patinetes':agrupar(validos,'idS'),
        'consumo_diario':agrupar(validos,'fecha'),
        'consumo_patinete_dia':agrupar(validos,['idS','fecha']),
    }
    validos['hora_salida']=validos.tsO.dt.hour
    tablas['consumo_hora_dia']=agrupar(validos,'hora_salida')
    auditoria_pat=viajes.groupby('idS').size().rename('viajes_originales').reset_index()
    auditoria_pat=auditoria_pat.merge(tablas['consumo_patinetes'],on='idS',how='left',validate='one_to_one')
    auditoria_pat['viajes_validos_eda']=auditoria_pat.viajes.fillna(0).astype(int)
    auditoria_pat['viajes_descartados_eda']=auditoria_pat.viajes_originales-auditoria_pat.viajes_validos_eda
    tablas['auditoria_patinetes_todos']=auditoria_pat
    calidad=validos.copy()
    calidad['grupo_calidad']=np.select([~calidad.estimacion_disponible,calidad.advertencias.fillna('').ne('')],
                                      ['sin_perfil','perfil_con_advertencias'],default='perfil_sin_advertencias')
    tablas['consumo_por_calidad']=agrupar(calidad,'grupo_calidad')
    estaciones=agrupar(validos[validos.estacionD.notna()],'estacionD').rename(columns={'estacionD':'estacion_id'})
    coords=pd.read_csv(RAIZ/'results/tables/ubicacion_estaciones/estaciones.csv',
                       usecols=['estacion_id','estacion_lat','estacion_lon'])
    estaciones=coords.merge(estaciones,on='estacion_id',how='left',validate='one_to_one')
    sin_llegadas=estaciones.viajes.isna()
    for columna in ['viajes','viajes_modelados','distancia_registrada_km','energia_bateria_Wh','energia_recarga_Wh','energia_baja_Wh','energia_alta_Wh','ascenso_proxy_m']:
        estaciones.loc[sin_llegadas,columna]=0
    estaciones['energia_recarga_media_dia_Wh']=estaciones.energia_recarga_Wh/validos.fecha.nunique()
    tablas['consumo_estaciones_destino']=estaciones
    porhora=validos.copy();porhora['hora_llegada']=porhora.tsD.dt.floor('h')
    tablas['energia_a_reponer_por_hora']=agrupar(porhora,['estacionD','hora_llegada'])
    tablas['auditoria_rutas']=viajes.groupby(['valido_eda','estado_ruta']).size().rename('viajes').reset_index()
    tablas['advertencias_calidad']=pd.DataFrame([
        {'advertencia':k,'todos_viajes':int(viajes[k].sum()),'viajes_validos_eda':int(validos[k].sum())}
        for k in banderas])
    baterias=pd.DataFrame(perfiles_bateria())
    principal=validos[validos.estimacion_disponible]
    energia=principal.energia_bateria_Wh.sum()
    intensidad=energia/(principal.dis.sum()/1000)
    baterias['energia_util_Wh']=baterias.capacidad_Wh*(p['soc_max']-p['soc_min'])
    baterias['autonomia_equivalente_modelo_km']=baterias.energia_util_Wh/intensidad
    baterias['ciclos_equivalentes_flota_piloto']=energia/baterias.capacidad_Wh
    tablas['perfiles_bateria']=baterias
    docente_cap=280.8*(p['soc_max']-p['soc_min'])
    viajes['soc_equivalente_ejemplo_docente_pct']=100*viajes.energia_bateria_Wh/280.8
    viajes['soc_equivalente_Lime_36V_hipotesis_pct']=100*viajes.energia_bateria_Wh/572.4
    for potencia in [50,100,150]:viajes[f'tiempo_recarga_entrada_{potencia}W_min']=viajes.energia_recarga_Wh/potencia*60
    ventanas=validos.sort_values(['idS','tsO']).copy()
    siguiente=ventanas.groupby('idS')[['tsO','latO','lonO','estacionO']].shift(-1)
    ventanas['hueco_horas']=(siguiente.tsO-ventanas.tsD).dt.total_seconds()/3600
    ventanas['salto_siguiente_origen_m']=distancia_m(ventanas.latD,ventanas.lonD,siguiente.latO,siguiente.lonO)
    ventanas['misma_estacion_propuesta']=ventanas.estacionD.eq(siguiente.estacionO)
    ventanas['ventana_continua_proxy']=(ventanas.hueco_horas.gt(0)&ventanas.salto_siguiente_origen_m.le(200)
                                         &ventanas.misma_estacion_propuesta)
    ventanas['potencia_media_min_recarga_W']=np.where(
        ventanas.ventana_continua_proxy,ventanas.energia_recarga_Wh/ventanas.hueco_horas,np.nan)
    tablas['ventanas_recarga_proxy']=ventanas[['viaje_id','idS','tsD','hueco_horas','salto_siguiente_origen_m',
        'misma_estacion_propuesta','ventana_continua_proxy','energia_recarga_Wh','potencia_media_min_recarga_W']]
    # Sensibilidad de parámetros individuales sobre una muestra reproducible, nunca llamada intervalo de confianza.
    ids_muestra=set(principal.sample(n=min(1000,len(principal)),random_state=26).viaje_id)
    cambios={'masa_conductor_95kg':{'masa_conductor_kg':95.},'rodadura_0_025':{'coef_rodadura':.025},
        'viento_contrario_2m_s':{'viento_contrario_m_s':2.},'motor_eta_0_7':{'eta_motor':.7},
        'paradas_1_5_por_km':{'paradas_adicionales_por_km':1.5},'movimiento_85pct':{'fraccion_tiempo_movimiento':.85},
        'sin_paradas_adicionales':{'paradas_adicionales_por_km':0.},'regeneracion_15pct':{'eta_regeneracion_total':.15}}
    sumas={k:0. for k in cambios};suma_base=0.;muestras={}
    ids_mapas=set(principal.nlargest(10,'energia_bateria_Wh').viaje_id)|set(principal.nlargest(10,'ascenso_ruta_m').viaje_id)|set(principal.sample(n=min(10,len(principal)),random_state=1).viaje_id)|{int(principal.iloc[0].viaje_id)}
    for r in leer_rutas():
        if r['viaje_id'] in ids_mapas:muestras[r['viaje_id']]=r
        if r['viaje_id'] not in ids_muestra:continue
        f=registros.loc[r['viaje_id']];x,z=r['x_m'],r['z_m']
        suma_base+=energia_perfil(x,z,f.dis,f.tt,p)['energia_bateria_Wh']
        for k,c in cambios.items():sumas[k]+=energia_perfil(x,z,f.dis,f.tt,{**p,**c})['energia_bateria_Wh']
    tablas['sensibilidad_univariante']=pd.DataFrame([
        {'escenario':k,'viajes_muestra':len(ids_muestra),'energia_muestra_Wh':v,
         'diferencia_respecto_base_pct':100*(v/suma_base-1)} for k,v in sumas.items()])
    try:
        atendidos=pd.read_csv(RAIZ/'results/tables/dimensionamiento_slots/viajes_simulados.csv',usecols=['viaje_id','estado'])
        meta_slots=json.loads((RAIZ/'results/tables/dimensionamiento_slots/escenario.json').read_text())
        if meta_slots['sha256_entradas']['viajes_estaciones.csv']==sha(RAIZ/'results/tables/ubicacion_estaciones/viajes_estaciones.csv'):
            sub=validos.merge(atendidos,on='viaje_id',validate='one_to_one')
            tablas['consumo_servicio_slots']=agrupar(sub[sub.estado==1],'estacionD')
    except (FileNotFoundError,KeyError):pass
    for nombre,tabla in tablas.items():tabla.to_csv(BASE/'resultados'/f'{nombre}.csv',index=False)
    pendientes=validos[~validos.estimacion_disponible]
    resumen={
        'viajes_csv':len(viajes),'viajes_validos_eda':len(validos),'patinetes_validos':validos.idS.nunique(),
        'viajes_validos_con_perfil':len(principal),'viajes_validos_sin_perfil':len(pendientes),
        'patinetes_originales_auditados':viajes.idS.nunique(),
        'viajes_validos_perfil_sin_advertencias':int(principal.advertencias.fillna('').eq('').sum()),
        'cobertura_distancia_modelada_pct':100*principal.dis.sum()/validos.dis.sum(),
        'cobertura_topografica_viajes_pct':100*len(principal)/len(validos),
        'distancia_registrada_validos_km':validos.dis.sum()/1000,
        'distancia_recta_validos_km':validos.distancia_recta_m.sum()/1000,
        'distancia_ruta_hipotetica_validos_km':validos.distancia_ruta_conectores_m.sum()/1000,
        'ratio_registrada_recta_ponderado':validos.dis.sum()/validos.distancia_recta_m.sum(),
        'energia_modelada_bateria_kWh':energia/1000,
        'energia_modelada_recarga_kWh':principal.energia_recarga_Wh.sum()/1000,
        'energia_escenario_bajo_kWh':principal.energia_escenario_bajo_Wh.sum()/1000,
        'energia_escenario_alto_kWh':principal.energia_escenario_alto_Wh.sum()/1000,
        'energia_contrafactual_plano_kWh':principal.energia_contrafactual_plano_Wh.sum()/1000,
        'consumo_ponderado_Wh_km':intensidad,
        'energia_mediana_viaje_Wh':principal.energia_bateria_Wh.median(),
        'energia_p95_viaje_Wh':principal.energia_bateria_Wh.quantile(.95),
        'ruta_ratio_mediano_registrada_sugerida':principal.ratio_distancia_registrada_ruta.median(),
        'viajes_sobre_capacidad_util_ejemplo_docente':int(principal.energia_bateria_Wh.gt(docente_cap).sum()),
        'dem_muestras_lado':dem.n,'dem_paso_grados':dem.paso_grados,
        'energia_no_estimada_pendientes':'No se imputa cero a los viajes sin perfil; no están incluidos en el total energético',
        'alcance':'Estimaciones de escenarios físicos condicionadas a rutas y parámetros no medidos, no consumo eléctrico observado',
    }
    manifiesto={'resumen':resumen,'parametros':p,'escenarios_bajo_alto':{'bajo':bajo,'alto':alto},
        'firma_rutas':firma,'fuentes':json.loads((fuentes/'procedencia.json').read_text()),
        'sha256_modelo':sha(BASE/'modelo_fisico.py'),'sha256_pipeline':sha(__file__),
        'sha256_parametros':sha(BASE/'parametros.json'),
        'sha256_visualizaciones':sha(BASE/'visualizaciones.py'),
        'sha256_entradas':{nombre:sha(RAIZ/nombre) for nombre in [
            'data/raw/rome_u_journeys.csv','data/processed/viajes_validos.csv',
            'results/tables/ubicacion_estaciones/viajes_estaciones.csv',
            'results/tables/ubicacion_estaciones/estaciones.csv']},
        'versiones':{k:version(k) for k in ['numpy','pandas','networkx','scipy','folium']},
        'fecha_ejecucion_utc':datetime.now(timezone.utc).isoformat()}
    (BASE/'resultados/resumen.json').write_text(json.dumps(manifiesto,ensure_ascii=False,indent=2,default=lambda v:v.item())+'\n',encoding='utf-8')
    from visualizaciones import generar_figuras_mapas
    generar_figuras_mapas(viajes,validos,estaciones,dem,muestras,p,BASE)
    print(json.dumps(resumen,ensure_ascii=False,indent=2,default=lambda v:v.item()),flush=True)
    print('Pipeline completo en',round(time.monotonic()-t0,1),'s',flush=True)
    return manifiesto

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--rehacer-rutas',action='store_true')
    args=parser.parse_args()
    ejecutar(args.rehacer_rutas)
