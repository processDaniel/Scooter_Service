"""Flujo reproducible de los notebooks 07–10, basado exclusivamente en LSCP."""
from pathlib import Path
from dataclasses import replace
import json, hashlib, sys
import numpy as np
import pandas as pd
from carga import Bateria, simular_carga
from equipos import leer_equipos, comprobar_diseno, parametros_bateria
from energia import (PANEL_M2, produccion_solar, precios_horarios, despachar,
                     costes_diseno, anualidad, temperatura_2021, auxiliares_suministro)

HORARIOS = {'noche': [23,0,1,2,3,4,5,6], 'solar': list(range(9,16)),
            'mixto': [23,0,1,2,3,4,5,6]+list(range(9,16))}
POLITICAS = {'reposicion_90': (90,90), 'banda_20_80': (20,80), 'banda_30_90': (30,90), 'banda_50_80': (50,80), 'banda_50_90': (50,90)}
OBJETIVO_AUTONOMIA = 95.


def bateria_estudio(**kwargs):
    # 42 V × 2 A: envolvente máxima de salida documentada. La rampa CV es
    # una aproximación explícita: la curva de fabricante no está publicada.
    return Bateria(potencia_carga_w=84.,rendimiento_carga=.90,
                   soc_inicio_cv_pct=80.,factor_final_cv=.5,**kwargs)


def carpeta(raiz, nombre):
    p = Path(raiz)/'results/tables/fase3_lscp'/nombre
    p.mkdir(parents=True,exist_ok=True)
    return p


def guardar_json(ruta, datos):
    def convertir(x):
        if isinstance(x,np.generic): return x.item()
        if isinstance(x,Path): return str(x)
        raise TypeError(type(x).__name__)
    Path(ruta).write_text(json.dumps(datos,ensure_ascii=False,indent=2,default=convertir)+'\n')


def preparar(raiz):
    raiz=Path(raiz)
    mov=raiz/'results/tables/dimensionamiento_slots_lscp'
    viajes=pd.read_csv(mov/'viajes_simulados.csv',parse_dates=['tsO','tsD'])
    originales=pd.read_csv(raiz/'data/processed/viajes_validos.csv',usecols=['viaje_id','dis','price'])
    viajes=viajes.merge(originales,on='viaje_id',validate='one_to_one')
    altura=pd.read_csv(raiz/'results/tables/consumo_lscp/consumo_estaciones_sin.csv').set_index('estacion_id').altura_m
    dh=viajes.estacionD.map(altura)-viajes.estacionO.map(altura)
    viajes['consumo_Wh']=(13.5*viajes.dis/1000+97.5*9.81*dh/(.8*3600)).clip(lower=0)
    assert viajes.consumo_Wh.notna().all()
    disenos={k:pd.read_csv(mov/f'estaciones_slots{sufijo}.csv')
             for k,sufijo in [('sin',''),('redistribucion','_redistribucion')]}
    costes=json.loads((raiz/'data/processed/costes.json').read_text())
    return viajes,disenos,costes


def repetir(viajes, veces):
    partes=[]
    for k in range(veces):
        t=viajes.copy()
        t['viaje_id']=t.viaje_id.astype(str)+f'_mes{k}'
        for c in ['tsO','tsD']:t[c]=t[c]+pd.to_timedelta(k*28,unit='D')
        partes.append(t)
    return pd.concat(partes,ignore_index=True)


def auditar_movilidad(raiz):
    viajes,disenos,_=preparar(raiz)
    sys.path.insert(0,str(Path(raiz)/'G02-P3_code/1_movilidad'))
    from slots import preparar_eventos, simular, instantes_redistribucion
    filas=[]
    b=Bateria(minimo_alquiler_pct=0,reserva_llegada_pct=0,fin_urgente_pct=0,
              objetivo_pct=0,inicio_carga_pct=0)
    for modo,est in disenos.items():
        p=preparar_eventos(viajes,est.estacion_id.tolist())
        noches=instantes_redistribucion(p,1,3) if modo=='redistribucion' else None
        original=simular(p,est,redistribuciones=noches)
        nuevo=simular_carga(viajes.assign(consumo_Wh=0.),est,[],b,
                            redistribucion=modo=='redistribucion',auxiliares_w=0)
        esperado=p.viajes[['viaje_id']].copy()
        esperado['resultado']=[{1:'atendido',2:'rechazado_sin_patinete',3:'rechazado_sin_slot_destino'}[int(x)] for x in original['estados']]
        unido=nuevo['viajes'][['viaje_id','resultado']].merge(esperado,on='viaje_id',suffixes=('_nuevo','_original'))
        coincide=unido.resultado_nuevo.eq(unido.resultado_original)
        assert coincide.all(), f'No reproduce movilidad {modo}: {(~coincide).sum()} diferencias'
        filas.append({'movilidad':modo,'viajes':len(unido),'coincidencia_pct':100*coincide.mean(),
                      'viajes_atendidos':nuevo['resumen']['viajes_atendidos'],
                      'movidos':nuevo['resumen']['patinetes_movidos']})
    tabla=pd.DataFrame(filas)
    tabla.to_csv(carpeta(raiz,'07_demanda')/'auditoria_movilidad.csv',index=False)
    return tabla


def _fila_coste(r, costes, est, modo, precios):
    s=r['resumen'].copy()
    v=r['viajes']
    perdida=float(v.loc[v.estado.ne(1),'price'].sum()/1.22)  # supuesto IVA del piloto de la fase 1
    electricidad=float((r['energia_horaria'].sum(axis=1)*precios).sum())
    dias=len(r['energia_horaria'])/24
    coste_recursos=(int(est.patinetes_iniciales.sum())*costes['coste_patinete_dia']['base']
                    +int(est.slots.sum())*costes['coste_slot_dia']['base']
                    +len(est)*costes['coste_estacion_fijo_dia']['base'])
    s.update({'coste_recursos_EUR_dia':coste_recursos,'ingresos_perdidos_EUR_dia':perdida/dias,
              'electricidad_variable_EUR_dia':electricidad/dias,
              'redistribucion_EUR_dia':s['patinetes_movidos']*costes['coste_movimiento_redistribucion']['base']/dias})
    s['ajuste_inventario_energia_EUR_dia']=-s['variacion_bateria_flota_kWh']*1000/.9*float(precios.mean())/dias
    s['criterio_operativo_EUR_dia']=s['ajuste_inventario_energia_EUR_dia']+sum(s[k] for k in ['coste_recursos_EUR_dia','ingresos_perdidos_EUR_dia','electricidad_variable_EUR_dia','redistribucion_EUR_dia'])
    s['cumple_servicio']=s['servicio_pct']>=90 and s['servicio_local_min_pct']>=75
    return s


def calcular_demanda(raiz):
    raiz=Path(raiz);out=carpeta(raiz,'07_demanda')
    viajes,disenos,costes=preparar(raiz)
    indice=pd.date_range(viajes.tsO.min().normalize(),periods=672,freq='h')
    equipos=leer_equipos(raiz)
    precios=precios_horarios(raiz,indice)*equipos['tarifa']['factor_perdidas']+equipos['tarifa']['adicional_EUR_kWh']/1000
    filas=[]
    for modo,est in disenos.items():
        for politica,(umbral,tope) in POLITICAS.items():
            for horario,horas in HORARIOS.items():
                b=bateria_estudio(inicio_carga_pct=umbral,objetivo_pct=tope)
                r=simular_carga(viajes,est,horas,b,redistribucion=modo=='redistribucion')
                fila=_fila_coste(r,costes,est,modo,precios)
                fila.update(movilidad=modo,politica=politica,horario=horario,cargadores=2)
                filas.append(fila)
                print(f"{modo} / {politica} / {horario}: {fila['servicio_pct']:.2f} %, {fila['rechazos_bateria']} rechazos de batería",flush=True)
    comparacion=pd.DataFrame(filas)
    comparacion.to_csv(out/'comparacion_politicas.csv',index=False)
    factibles=comparacion[comparacion.cumple_servicio]
    if factibles.empty:raise RuntimeError('Ninguna política cumple servicio; hay que redimensionar.')
    modo=factibles.sort_values('criterio_operativo_EUR_dia').iloc[0].movilidad
    est=disenos[modo]
    # Se calientan dos meses antes de evaluar otro febrero: evita cargar gratis
    # las bandas de 80 % con el 90 % inicial de una flota recién desplegada.
    extendidos=repetir(viajes,3)
    resultados={};filas_robustez=[];todas_estables=[]
    def normalizar(r):
        for key in ['potencia_minuto','energia_horaria']:
            r[key].index=r[key].index-pd.Timedelta(days=56)
        for col in ['tsO','tsD']:r['viajes'][col]=r['viajes'][col]-pd.Timedelta(days=56)
        r['viajes']['viaje_id']=r['viajes'].viaje_id.str.replace(r'_mes2$','',regex=True)
        if not r['movimientos'].empty:
            r['movimientos']['fecha']=r['movimientos']['fecha']-pd.Timedelta(days=56)
        return r
    for horario in HORARIOS:
        candidatas=factibles[(factibles.movilidad==modo)&(factibles.horario==horario)]
        if candidatas.empty:continue
        mejor_r=None;mejor_f=None
        # Las políticas se comparan también después del calentamiento, evitando
        # seleccionar una banda solo por el crédito de energía inicial.
        for _,candidato in candidatas.iterrows():
            politica=candidato.politica;umbral,tope=POLITICAS[politica]
            b=bateria_estudio(inicio_carga_pct=umbral,objetivo_pct=tope)
            r=normalizar(simular_carga(extendidos,est,HORARIOS[horario],b,
                   redistribucion=modo=='redistribucion',dias_calentamiento=56))
            f=_fila_coste(r,costes,est,modo,precios)
            f.update(movilidad=modo,politica=politica,horario=horario,cargadores=2,calentamiento_dias=56)
            todas_estables.append(f)
            if f['cumple_servicio'] and (mejor_f is None or f['criterio_operativo_EUR_dia']<mejor_f['criterio_operativo_EUR_dia']):
                mejor_r,mejor_f=r,f
        if mejor_r is None:continue
        umbral,tope=POLITICAS[mejor_f['politica']]
        reducido=normalizar(simular_carga(extendidos,est,HORARIOS[horario],
                 bateria_estudio(inicio_carga_pct=umbral,objetivo_pct=tope),redistribucion=modo=='redistribucion',
                 dias_calentamiento=56,cargadores_por_estacion=1))
        f1=_fila_coste(reducido,costes,est,modo,precios)
        f1.update(movilidad=modo,politica=mejor_f['politica'],horario=horario,cargadores=1,calentamiento_dias=56)
        todas_estables.append(f1)
        if f1['cumple_servicio'] and f1['viajes_atendidos']>=mejor_f['viajes_atendidos'] and f1['rechazos_bateria']<=mejor_f['rechazos_bateria']:
            mejor_r,mejor_f=reducido,f1
        filas_robustez.append(mejor_f);resultados[horario]=mejor_r
        print(f"Evaluación tras calentamiento {horario}: {mejor_f['politica']}, {mejor_f['cargadores']} cargador(es), {mejor_f['servicio_pct']:.2f} %; Δ batería {mejor_f['variacion_bateria_flota_kWh']:.3f} kWh",flush=True)
    pd.DataFrame(todas_estables).to_csv(out/'comparacion_politicas_estable.csv',index=False)
    robustez=pd.DataFrame(filas_robustez)
    robustez.to_csv(out/'evaluacion_estable.csv',index=False)
    validas=robustez[robustez.cumple_servicio]
    if validas.empty:raise RuntimeError('Las políticas no mantienen servicio tras el calentamiento.')
    mejor=validas.sort_values('criterio_operativo_EUR_dia').iloc[0]
    base=resultados[mejor.horario]
    # Estación de mayor energía en la política de menor coste operativo.
    estacion=leer_equipos(raiz)['estacion']['id']
    demandas=pd.DataFrame({h:r['potencia_minuto'][estacion] for h,r in resultados.items() if h in validas.horario.tolist()})
    demandas.to_csv(out/'demanda_estacion_minuto.csv',index_label='fecha')
    for horario,r in resultados.items():
        r['energia_horaria'].to_csv(out/f'energia_horaria_{horario}.csv',index_label='fecha')
        r['estaciones'].to_csv(out/f'estaciones_{horario}.csv',index=False)
    base['viajes'].to_csv(out/'viajes_carga_seleccion.csv',index=False)
    base['movimientos'].to_csv(out/'movimientos_seleccion.csv',index=False)
    # Reducir cargadores se comprueba, no se supone: prueba con un mes de calentamiento.
    limites=[]
    umbral,tope=POLITICAS[mejor.politica]
    for numero in [1,2,4]:
        if numero==int(mejor.cargadores):r=base
        else:
            r=simular_carga(extendidos,est,HORARIOS[mejor.horario],bateria_estudio(inicio_carga_pct=umbral,objetivo_pct=tope),
                            redistribucion=modo=='redistribucion',dias_calentamiento=56,cargadores_por_estacion=numero)
        limites.append({'cargadores_por_estacion':numero,**r['resumen']})
    pd.DataFrame(limites).to_csv(out/'sensibilidad_cargadores.csv',index=False)
    info=est.set_index('estacion_id').loc[estacion]
    superficie=.70*(2+1.12*int(info.slots))  # hipótesis de marquesina; no medición urbana
    config={'movilidad':modo,'estacion_id':estacion,'criterio_estacion':'E0004, caso de alta demanda seleccionado en el análisis previo; se conserva como estación concreta del proyecto',
        'lat':float(info.estacion_lat),'lon':float(info.estacion_lon),'slots':int(info.slots),
        'patinetes_iniciales':int(info.patinetes_iniciales),'cargadores_base':int(mejor.cargadores),
        'superficie_util_hipotesis_m2':superficie,'paneles_max_hipotesis':int(superficie//PANEL_M2),
        'horario_operativo':mejor.horario,'politica_operativa':mejor.politica,
        'auxiliares_W':2,'cargador_salida_max_W':84,'cargador_rendimiento_hipotesis':.90,'curva_CV_hipotesis':'Inicio 80 %; potencia lineal hasta 50 % de nominal al 100 % SOC','calentamiento_dias':56,'periodo':'Febrero de 2021, evaluado tras repetir dos meses de calentamiento',
        'nota':'La repetición comprueba continuidad; no constituye una previsión de demanda.'}
    guardar_json(out/'configuracion.json',config)
    hashes={str(p.relative_to(raiz)):hashlib.sha256(p.read_bytes()).hexdigest()
            for p in [raiz/'data/processed/viajes_validos.csv',raiz/'data/processed/costes.json',
                      raiz/'data/external/precio_electricidad_italia_feb2026.csv',raiz/'G02-P3_code/3_estaciones/carga.py']}
    guardar_json(out/'procedencia.json',hashes)
    exportar_tramos_carga(raiz)
    return comparacion,robustez,config


def cargar_demanda(raiz):
    out=carpeta(raiz,'07_demanda')
    return pd.read_csv(out/'demanda_estacion_minuto.csv',index_col=0,parse_dates=True),json.loads((out/'configuracion.json').read_text())


def _ajuste_resto_red(raiz, demandas, precios):
    # Las franjas se simulan sobre la red completa. Elegir la que abarata una
    # estación puede trasladar sus recargas a otras mediante la redistribución.
    # Se añade solo la diferencia de coste del resto de la red, manteniendo
    # separados el CAE local y el criterio coordinado de elección.
    estable=pd.read_csv(carpeta(raiz,'07_demanda')/'evaluacion_estable.csv').set_index('horario')
    base=estable.criterio_operativo_EUR_dia.idxmin()
    otros={}
    for h in demandas:
        f=estable.loc[h]
        electricidad_local=float(np.dot(demandas[h].to_numpy()/60,precios.to_numpy()))/28
        inventario=float(f.get('ajuste_inventario_energia_EUR_dia',0))
        electrico=float(f.electricidad_variable_EUR_dia)-electricidad_local+inventario
        no_electrico=float(f.criterio_operativo_EUR_dia)-float(f.electricidad_variable_EUR_dia)-inventario
        otros[h]=(electrico,no_electrico)
    return {h:{'delta_resto_red_electricidad_EUR_anual':365*(e-otros[base][0]),
               'delta_resto_red_noelectrico_EUR_anual':365*(n-otros[base][1])}
            for h,(e,n) in otros.items()}



def dimensionar_fv(raiz):
    demandas,config=cargar_demanda(raiz);e=leer_equipos(raiz)
    out=carpeta(raiz,'08_fotovoltaica');indice=demandas.resample('h').mean().index
    filas=[];restricciones=[]
    for tilt in [15,30,45,60]:
        solar=produccion_solar(raiz,indice,tilt)
        contraste=produccion_solar(raiz,indice,tilt,fuente='pvwatts')
        filas.append({'inclinacion_grados':tilt,'energia_febrero_1panel_kWh':solar.sum()/1000,
                      'PVWatts_referencia_1panel_kWh':contraste.sum()/1000})
        for n in range(config['paneles_max_hipotesis']+1):
            restricciones.append({'inclinacion_grados':tilt,**comprobar_diseno(raiz,n,tilt,0)})
    inclinaciones=pd.DataFrame(filas);limites=pd.DataFrame(restricciones)
    angulos=limites.loc[limites.factible & limites.paneles.gt(0),'inclinacion_grados'].unique()
    tilt=int(inclinaciones[inclinaciones.inclinacion_grados.isin(angulos)].sort_values('energia_febrero_1panel_kWh',ascending=False).iloc[0].inclinacion_grados)
    solar=produccion_solar(raiz,demandas.index,tilt)
    solar.to_csv(out/'potencia_solar_1panel_minuto.csv',index_label='fecha')
    limites.to_csv(out/'compatibilidad_electrica_geometrica.csv',index=False)
    inclinaciones.to_csv(out/'comparacion_inclinaciones.csv',index=False)
    filas=[]
    permitidos=limites[(limites.inclinacion_grados==tilt)&limites.factible].paneles.astype(int).tolist()
    for h in demandas:
        for n in permitidos:
            carga=demandas[h]+auxiliares_suministro(raiz,demandas.index,n,0)
            r=despachar(carga,solar,n,0);r['horario']=h;filas.append(r)
    directa=pd.DataFrame(filas);directa.to_csv(out/'paneles_sin_almacenamiento.csv',index=False)
    energia_panel=solar.sum()/60/1000
    resumen=pd.DataFrame([{'horario':h,'demanda_recarga_control_kWh':demandas[h].sum()/60/1000,
        'paneles_balance_energia_sin_aux_inversor':int(np.ceil((demandas[h].sum()/60/1000)/energia_panel)),
        'minimo_modulos_compatibles':min(n for n in permitidos if n>0),
        'aviso':'El cociente energético no sustituye al MPPT, el encaje ni el balance temporal.'} for h in demandas])
    resumen.to_csv(out/'balance_mensual_paneles.csv',index=False)
    guardar_json(out/'configuracion.json',{'inclinacion_grados':tilt,'azimut_grados':180,
        'perdidas_sistema_pct':14,'panel_W':400,'panel_m2':PANEL_M2,
        'fuente_principal':'PVGIS 5.3 ERA5, año 2021, potencia modelada; no medida in situ',
        'fuente_contraste':'PVWatts International, Roma-Ciampino; climatología de referencia',
        'coordenadas_consulta':[41.90127,12.501187],'paneles_compatibles':permitidos,
        'objetivo_autonomia_pct':95,'temperatura_celda_envolvente_C':[-10,70],
        'MPPT_min_V':80,'beta_Vmp_hipotesis_pct_C':-.5,
        'nota':'La ficha solo publica beta de Voc. La envolvente Vmp es hipótesis conservadora; se ensaya también el nominal 390,1 W.'})
    return inclinaciones,directa,resumen


def _simular_suministro(raiz,demanda,solar,n,c,detalle=False,factor_solar=1.,factor_capacidad=1.,
                        inversor_w=None,UA=None):
    extra=auxiliares_suministro(raiz,demanda.index,n,c,inversor_w=inversor_w,UA=UA)
    args=parametros_bateria(raiz,c)
    resultado=despachar(demanda+extra,solar,n,c,detalle=detalle,factor_solar=factor_solar,
                        factor_capacidad=factor_capacidad,**args)
    r,t=resultado if detalle else (resultado,None)
    r.update({'demanda_recarga_control_kWh':float(demanda.sum()/60/1000),
              'auxiliares_suministro_kWh':float(extra.sum()/60/1000)})
    if detalle:
        t['recarga_control_Wh']=demanda.to_numpy()/60
        t['auxiliares_suministro_Wh']=extra.to_numpy()/60
        return r,t
    return r


def dimensionar_almacenamiento(raiz):
    demandas,config=cargar_demanda(raiz);e=leer_equipos(raiz)
    out=carpeta(raiz,'09_almacenamiento');o8=carpeta(raiz,'08_fotovoltaica')
    cfg=json.loads((o8/'configuracion.json').read_text());tilt=cfg['inclinacion_grados']
    solar=pd.read_csv(o8/'potencia_solar_1panel_minuto.csv',index_col=0,parse_dates=True).iloc[:,0]
    precios=precios_horarios(raiz,demandas.index)
    precios_variable=precios*e['tarifa']['factor_perdidas']+e['tarifa']['adicional_EUR_kWh']/1000
    costes=json.loads((Path(raiz)/'data/processed/costes.json').read_text())
    ajustes=_ajuste_resto_red(raiz,demandas,precios_variable)
    filas=[]
    for h in demandas:
        for n in cfg['paneles_compatibles']:
            for c in [0,*e['bateria']['capacidades_kWh']]:
                if n==0 and c:continue
                comp=comprobar_diseno(raiz,n,tilt,c)
                if not comp['factible']:continue
                r,t=_simular_suministro(raiz,demandas[h],solar,n,c,detalle=True)
                r.update(costes_diseno(r,t.red_Wh,precios,costes,raiz=raiz))
                r.update(ajustes[h]);r['horario']=h
                r['coste_comparado_EUR_anual']=r['coste_anual_equivalente_EUR']+sum(ajustes[h].values())
                r['cumple_autonomia_95']=r['autonomia_energia_pct']>=95 and r['tiempo_sin_red_pct']>=95
                r['factible_electrica_geometrica']=True
                filas.append(r)
    tabla=pd.DataFrame(filas);tabla['cumple_robusta_95']=False
    pruebas=[];ventanas=[]
    for idx,f in tabla[tabla.cumple_autonomia_95 & tabla.bateria_kWh.gt(0)].iterrows():
        h=f.horario;n=int(f.paneles);c=f.bateria_kWh
        escenarios={
            'produccion_menos25':_simular_suministro(raiz,demandas[h],solar,n,c,factor_solar=.75),
            'capacidad_SoH70':_simular_suministro(raiz,demandas[h],solar,n,c,factor_capacidad=.7),
            'climatologia_PVWatts':_simular_suministro(raiz,demandas[h],produccion_solar(raiz,demandas.index,tilt,fuente='pvwatts'),n,c),
            'nominal_390W':_simular_suministro(raiz,demandas[h],solar,n,c,factor_solar=390.112/400)}
        peores={}
        # Se comprueban todas las posiciones de una interrupción de 48 horas,
        # también combinando -25 % de FV con capacidad al 70 % del nominal.
        for combinado in [False,True]:
            energia_min=tiempo_min=100.;dia_energia=dia_tiempo=None
            for dia in range(1,28):
                p=solar.copy();p[(p.index.day>=dia)&(p.index.day<dia+2)]=0
                r=_simular_suministro(raiz,demandas[h],p,n,c,
                       factor_solar=.75 if combinado else 1.,factor_capacidad=.7 if combinado else 1.)
                if r['autonomia_energia_pct']<energia_min:
                    energia_min=r['autonomia_energia_pct'];dia_energia=dia
                if r['tiempo_sin_red_pct']<tiempo_min:
                    tiempo_min=r['tiempo_sin_red_pct'];dia_tiempo=dia
                ventanas.append({'horario':h,'paneles':n,'bateria_kWh':c,'dia_inicio':dia,
                    'combinado':combinado,'autonomia_energia_pct':r['autonomia_energia_pct'],'tiempo_sin_red_pct':r['tiempo_sin_red_pct']})
            nombre='combinado_25_SoH70_48h' if combinado else '48h_peor_ventana'
            peores[nombre]={'autonomia_energia_pct':energia_min,'tiempo_sin_red_pct':tiempo_min,
                            'dia_energia':dia_energia,'dia_tiempo':dia_tiempo}
        escenarios.update(peores)
        cumple=all(r['autonomia_energia_pct']>=95 and r['tiempo_sin_red_pct']>=95 for r in escenarios.values())
        tabla.loc[idx,'cumple_robusta_95']=cumple
        for nombre,r in escenarios.items():
            pruebas.append({'horario':h,'paneles':n,'bateria_kWh':c,'escenario':nombre,
                'autonomia_energia_pct':r['autonomia_energia_pct'],'tiempo_sin_red_pct':r['tiempo_sin_red_pct'],
                'cumple_robusta_95':cumple,'coste_comparado_EUR_anual':f.coste_comparado_EUR_anual})
        print(f'Validación comercial: {h}, {n} paneles, {c:g} kWh; robusta={cumple}',flush=True)
    tabla.to_csv(out/'combinaciones_paneles_bateria.csv',index=False)
    pd.DataFrame(pruebas).to_csv(out/'busqueda_autonomia_robusta.csv',index=False)
    pd.DataFrame(ventanas).to_csv(out/'barrido_48h.csv',index=False)
    viables=tabla[tabla.cumple_autonomia_95]
    if viables.empty:raise RuntimeError('No hay diseño comercial con autonomía objetivo.')
    seleccion=viables.sort_values('coste_comparado_EUR_anual').iloc[0]
    guardar_json(out/'diseno_autonomia_95.json',seleccion.to_dict())
    robustos=tabla[tabla.cumple_robusta_95]
    robusto=robustos.sort_values('coste_comparado_EUR_anual').iloc[0] if not robustos.empty else None
    if robusto is not None:guardar_json(out/'diseno_robusto_95.json',robusto.to_dict())
    elegido=robusto if robusto is not None else seleccion
    r,t=_simular_suministro(raiz,demandas[elegido.horario],solar,int(elegido.paneles),elegido.bateria_kWh,detalle=True)
    t.to_csv(out/'balance_diseno_autonomo_minuto.csv',index_label='fecha')
    agregados={col:'last' if col=='SOC_bateria_Wh' else 'sum' for col in t}
    t.resample('h').agg(agregados).to_csv(out/'balance_diseno_autonomo_horario.csv',index_label='fecha')
    estres=pd.DataFrame(pruebas)
    estres=estres[(estres.horario==elegido.horario)&(estres.paneles==elegido.paneles)&(estres.bateria_kWh==elegido.bateria_kWh)]
    estres.to_csv(out/'sensibilidad_clima.csv',index=False)
    auxiliares=[]
    for inv in [0,5,10]:
        for ua in [0,3,6]:
            rr=_simular_suministro(raiz,demandas[elegido.horario],solar,int(elegido.paneles),elegido.bateria_kWh,inversor_w=inv,UA=ua)
            auxiliares.append({'inversor_W':inv,'UA_armario_W_K':ua,**rr})
    pd.DataFrame(auxiliares).to_csv(out/'sensibilidad_auxiliares.csv',index=False)
    return tabla,elegido,t


def _costear_tabla(raiz,tabla,demandas,solar,modo='incremental',factor=1.,precio_bat=None,vida=5,acometida=0.):
    e=leer_equipos(raiz);costes=json.loads((Path(raiz)/'data/processed/costes.json').read_text())
    precios=precios_horarios(raiz,demandas.index);filas=[]
    for _,f in tabla.iterrows():
        r,t=_simular_suministro(raiz,demandas[f.horario],solar,int(f.paneles),f.bateria_kWh,detalle=True)
        if modo=='aislada' and r['red_kWh']>1e-6:continue
        c=costes_diseno(r,t.red_Wh,precios,costes,factor_tarifa=factor,bateria_eur_kwh=precio_bat,
                       coste_conexion=acometida,raiz=raiz,vida_bateria=vida,modo_red=modo)
        row=f.to_dict();row.update(c)
        row['coste_comparado_EUR_anual']=c['coste_anual_equivalente_EUR']+factor*f.delta_resto_red_electricidad_EUR_anual+f.delta_resto_red_noelectrico_EUR_anual
        filas.append(row)
    return pd.DataFrame(filas)


def _categorias(tabla):
    return {'red':tabla.paneles.eq(0),'FV_sin_bateria':tabla.paneles.gt(0)&tabla.bateria_kWh.eq(0),
       'FV_bateria':tabla.bateria_kWh.gt(0),'FV_bateria_autonomia95':tabla.cumple_autonomia_95,
       'FV_bateria_autonomia95_robusta':tabla.cumple_robusta_95,
       'aislada_sin_deficit_en_periodo':tabla.red_kWh.lt(1e-6)}


def _mejores(tabla):
    filas=[]
    for categoria,mask in _categorias(tabla).items():
        if not tabla[mask].empty:
            f=tabla[mask].sort_values('coste_comparado_EUR_anual').iloc[0].to_dict()
            f['alternativa']=categoria;filas.append(f)
    return pd.DataFrame(filas)


def _extension_anual(raiz,selecciones,demandas,tilt):
    # Demanda sintética: media por minuto de semana del febrero observado.
    # Clima de las 8760 horas UTC de 2021, convertido a Roma con DST.
    from energia import _serie_pvgis
    horas=_serie_pvgis(raiz,tilt).index
    idx=pd.date_range(horas[0],periods=8760*60,freq='min')
    clave=idx.dayofweek*1440+idx.hour*60+idx.minute
    solar=produccion_solar(raiz,idx,tilt);precios=precios_horarios(raiz,idx)
    costes=json.loads((Path(raiz)/'data/processed/costes.json').read_text());filas=[];vistos=set()
    for _,f in selecciones.iterrows():
        key=(f.horario,int(f.paneles),f.bateria_kWh)
        if key in vistos:continue
        vistos.add(key)
        observado=demandas[f.horario]
        semana=observado.groupby(observado.index.dayofweek*1440+observado.index.hour*60+observado.index.minute).mean()
        base=pd.Series(semana.reindex(clave).to_numpy(),index=idx)
        r,t=_simular_suministro(raiz,base,solar,key[1],key[2],detalle=True)
        c=costes_diseno(r,t.red_Wh,precios,costes,raiz=raiz,dias_periodo=365)
        filas.append({'alternativa_origen':f.alternativa,'horario':key[0],**r,**c,
            'alcance':'Clima modelado 2021; demanda semanal sintética derivada de febrero y precio de febrero repetido. No datos anuales observados de demanda.'})
    return pd.DataFrame(filas)


def decision_final(raiz):
    demandas,config=cargar_demanda(raiz);e=leer_equipos(raiz)
    out=carpeta(raiz,'10_decision');o9=carpeta(raiz,'09_almacenamiento');o8=carpeta(raiz,'08_fotovoltaica')
    tabla=pd.read_csv(o9/'combinaciones_paneles_bateria.csv')
    cfg=json.loads((o8/'configuracion.json').read_text())
    solar=pd.read_csv(o8/'potencia_solar_1panel_minuto.csv',index_col=0,parse_dates=True).iloc[:,0]
    canales=pd.read_csv(carpeta(raiz,'07_demanda')/'evaluacion_estable.csv').set_index('horario').cargadores
    tabla['cargadores_simultaneos']=tabla.horario.map(canales).astype(int)
    comparativa=_mejores(tabla);comparativa.to_csv(out/'comparacion_final.csv',index=False)
    elegida=comparativa.sort_values('coste_comparado_EUR_anual').iloc[0]
    autonomas=comparativa[comparativa.alternativa=='FV_bateria_autonomia95']
    autonomo=autonomas.iloc[0]
    robustas=comparativa[comparativa.alternativa=='FV_bateria_autonomia95_robusta']
    robusta=robustas.iloc[0] if not robustas.empty else None
    sensibilidades=[]
    for modo in ['incremental','dedicada','aislada']:
        for factor in [1,2,3]:
            for precio in [0,e['bateria']['precio_bajo_estimado_EUR_kWh'],e['bateria']['precio_base_estimado_EUR_kWh']]:
                # El balance no depende del precio. Se reutilizan sus energías;
                # solo se actualizan adquisición, anualidades y electricidad.
                r=tabla.copy();viejo=e['bateria']['precio_base_estimado_EUR_kWh']
                delta=r.bateria_kWh*(precio-viejo)
                r['coste_anual_equivalente_EUR']+=(anualidad(1.,5)+.01)*delta+(factor-1)*r.electricidad_anual_equivalente_EUR
                r['modo_red']=modo
                if modo=='dedicada':
                    fijo=e['tarifa']['fijo_red_EUR_anio']+e['tarifa']['potencia_EUR_kW_anio']*e['tarifa']['contrato_kW']+e['tarifa']['comercializacion_EUR_anio']
                    r['coste_anual_equivalente_EUR']+=fijo
                if modo=='aislada':r=r[r.red_kWh.lt(1e-6)]
                if r.empty:continue
                r['coste_comparado_EUR_anual']=r.coste_anual_equivalente_EUR+factor*r.delta_resto_red_electricidad_EUR_anual+r.delta_resto_red_noelectrico_EUR_anual
                for _,f in _mejores(r).iterrows():
                    sensibilidades.append({'modo_red':modo,'factor_tarifa':factor,'precio_bateria_EUR_kWh':precio,
                        'alternativa':f.alternativa,'horario':f.horario,'paneles':int(f.paneles),'bateria_kWh':f.bateria_kWh,
                        'coste_anual_equivalente_EUR':f.coste_anual_equivalente_EUR,'coste_comparado_EUR_anual':f.coste_comparado_EUR_anual})
    pd.DataFrame(sensibilidades).to_csv(out/'sensibilidad_economica.csv',index=False)
    conexiones=[]
    for conexion in e['tarifa']['nueva_acometida_EUR']:
        for modo in ['dedicada','aislada']:
            r=_costear_tabla(raiz,tabla,demandas,solar,modo=modo,acometida=conexion)
            if r.empty:continue
            f=r.sort_values('coste_comparado_EUR_anual').iloc[0]
            conexiones.append({'acometida_EUR':conexion,'modo':modo,'paneles':int(f.paneles),'bateria_kWh':f.bateria_kWh,
                'horario':f.horario,'coste_anual_equivalente_EUR':f.coste_anual_equivalente_EUR,'coste_comparado_EUR_anual':f.coste_comparado_EUR_anual})
    pd.DataFrame(conexiones).to_csv(out/'sensibilidad_acometida.csv',index=False)
    # Se muestra el umbral de precio de batería, incluso si es negativo:
    # permite concluir si sería rentable aun suponiendo la batería gratuita.
    red=comparativa[comparativa.alternativa=='red'].iloc[0]
    umbrales=[]
    for _,f in tabla[tabla.cumple_robusta_95].iterrows():
        coef=f.bateria_kWh*(anualidad(1.,5)+.01)
        sin_bateria=f.coste_comparado_EUR_anual-coef*e['bateria']['precio_base_estimado_EUR_kWh']
        umbrales.append({'horario':f.horario,'paneles':int(f.paneles),'bateria_kWh':f.bateria_kWh,
                        'precio_bateria_equilibrio_EUR_kWh':(red.coste_comparado_EUR_anual-sin_bateria)/coef})
    pd.DataFrame(umbrales).to_csv(out/'umbrales_precio_bateria.csv',index=False)
    anual=_extension_anual(raiz,comparativa,demandas,cfg['inclinacion_grados'])
    anual.to_csv(out/'extension_anual_sintetica.csv',index=False)
    if robusta is not None:
        guardar_json(out/'compatibilidad_diseno_robusto.json',comprobar_diseno(raiz,int(robusta.paneles),cfg['inclinacion_grados'],robusta.bateria_kWh))
    conclusion={'estacion_id':config['estacion_id'],'movilidad':config['movilidad'],
        'politica_carga':config['politica_operativa'],'cargadores_simultaneos_por_estacion':config['cargadores_base'],
        'potencia_canal_entrada_max_W':84/.90,'auxiliares_control_W':2,
        'decision_coste':elegida.to_dict(),'opcion_autonomia_95':autonomo.to_dict(),
        'opcion_autonomia_95_robusta':robusta.to_dict() if robusta is not None else None,
        'clima':'PVGIS ERA5 2021; serie modelada para año del piloto. PVWatts como contraste climático.',
        'objetivo':'95 % de energía y de minutos sin importación; hipótesis de servicio energético explícita.',
        'equipos':'Eleksol 400 W + Ingeteam 1Play 3TL M + BeeBattery Home 4/8/12 kWh, familia limitada por compatibilidad y geometría.',
        'alcance':'Cierre del estudio académico con equipos de referencia. No certifica una instalación física.',
        'precio_bateria':'No publicado: catálogo a consultar. Se conservan estimaciones y se calcula precio de equilibrio, incluido caso batería gratuita.',
        'condiciones_pendientes':['Confirmación por proveedor de versión/disponibilidad y precio BeeBattery e inversor',
            'Verificación de campo de superficie, sombras y estructura',
            'Conector del patinete, acceso real al SOC y mando de carga del BMS/gestor de flota; protocolo Lime no publicado'],
        'tarifa':'CSV del usuario + referencia BTA1/STG febrero 2026 neta de impuestos; no se presume contrato ni elegibilidad comercial.',
        'anualizacion':'La comparación principal usa febrero repetido 365/28; extensión anual separada con clima 2021 y demanda semanal sintética.',
        'criterio':'Menor coste de la familia comercial evaluada; las alternativas del 95 % conservan respaldo cuando hay déficit.'}
    guardar_json(out/'decision_final.json',conclusion)
    archivos=[Path(raiz)/'data/processed/viajes_validos.csv',Path(raiz)/'data/processed/costes.json',
       Path(raiz)/'data/external/precio_electricidad_italia_feb2026.csv',
       *sorted((Path(raiz)/'data/external/fase3').glob('*.json')),
       *sorted((Path(raiz)/'G02-P3_code/3_estaciones').glob('*.py'))]
    guardar_json(out/'procedencia.json',{str(p.relative_to(raiz)):hashlib.sha256(p.read_bytes()).hexdigest() for p in archivos})
    texto=f"# Decisión de la estación {config['estacion_id']}\n\nLa opción de menor coste del caso de conexión existente es **{elegida.alternativa}**, con {elegida.coste_anual_equivalente_EUR:.2f} €/año equivalente de suministro incremental. La tarifa y las hipótesis de presupuesto están documentadas.\n\n"
    texto+=f"La alternativa comercial de autonomía usa **{int(autonomo.paneles)} paneles de 400 W y {autonomo.bateria_kWh:g} kWh nominales BeeBattery**, con {autonomo.autonomia_energia_pct:.2f} % de energía autónoma y {autonomo.tiempo_sin_red_pct:.2f} % de minutos sin red en febrero modelado de 2021.\n\n"
    if robusta is not None:
        texto+=f"La opción que supera las pruebas robustas usa **{int(robusta.paneles)} paneles y {robusta.bateria_kWh:g} kWh nominales**, {robusta.energia_util_bateria_kWh:g} kWh útiles, y cuesta {robusta.coste_anual_equivalente_EUR:.2f} €/año equivalente con el precio de batería estimado. El precio no es una cotización de BeePlanet.\n\n"
    texto+='Los antiguos 1 panel/2 kWh eran un dimensionamiento energético idealizado. El diseño comercial se ha recalculado con MPPT, capacidades de catálogo, consumo propio y acondicionamiento. Para construir faltan confirmación del proveedor, inspección del emplazamiento e integración del control SOC; esos datos no pueden obtenerse como medición mediante una búsqueda web.\n'
    (out/'decision_final.md').write_text(texto)
    return comparativa,conclusion


def exportar_tramos_carga(raiz):
    out=carpeta(raiz,'07_demanda');cfg=json.loads((out/'configuracion.json').read_text())
    viajes,disenos,_=preparar(raiz)
    u,tope=POLITICAS[cfg['politica_operativa']]
    r=simular_carga(repetir(viajes,3),disenos[cfg['movilidad']],HORARIOS[cfg['horario_operativo']],
         bateria_estudio(inicio_carga_pct=u,objetivo_pct=tope),redistribucion=cfg['movilidad']=='redistribucion',
         dias_calentamiento=56,cargadores_por_estacion=cfg['cargadores_base'],
         registrar_cargas_estaciones=[cfg['estacion_id']])
    tramos=r['tramos_carga'].copy()
    for c in ['inicio','fin']:tramos[c]=tramos[c]-pd.Timedelta(days=56)
    tramos.to_csv(out/'tramos_carga_SOC_estacion.csv',index=False)
    # La instrumentación no debe cambiar la demanda previamente exportada.
    anterior=pd.read_csv(out/f"energia_horaria_{cfg['horario_operativo']}.csv",index_col=0,parse_dates=True)
    medido=r['energia_horaria'].copy();medido.index=medido.index-pd.Timedelta(days=56)
    np.testing.assert_allclose(medido.to_numpy(),anterior.to_numpy(),rtol=1e-5,atol=.001)
    return tramos
