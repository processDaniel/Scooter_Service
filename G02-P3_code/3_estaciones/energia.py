"""Producción PVWatts, balance FV–batería–red y costes incrementales.

La producción AC ya incluye pérdidas PVWatts y conversión del inversor.
El almacenamiento se modela en un bus AC equivalente. PVGIS ERA5 2021 es
la fuente histórica modelada y PVWatts se conserva como contraste climático.
"""
from pathlib import Path
import json
import numpy as np
import pandas as pd

PANEL_W = 400.
PANEL_M2 = 1.708 * 1.044
PRECIO_PANEL_IVA = 198.
IVA_PANEL = .21  # hipótesis explícita para convertir la cotización aportada
FUENTE_PANEL = 'https://fusionenergiasolar.es/placas-solares-monocristalinas/2415-placa-solar-fotovoltaica-eleksol-400w-monocristalina-full-black.html'
FUENTE_PVWATTS = 'https://developer.nlr.gov/docs/solar/pvwatts/v8/'


def _serie_pvgis(raiz, tilt=45):
    p=Path(raiz)/f'data/external/fase3/pvgis_roma_2021_tilt{tilt}.json'
    data=json.loads(p.read_text())
    tabla=pd.DataFrame(data['outputs']['hourly'])
    # ERA5 etiqueta la media horaria en el centro (:30 UTC). Se asigna a la
    # hora que contiene ese centro y después se convierte a hora local.
    fechas=pd.to_datetime(tabla.time,format='%Y%m%d:%H%M',utc=True).dt.floor('h').dt.tz_convert('Europe/Rome')
    tabla.index=pd.DatetimeIndex(fechas)
    if len(tabla)!=8760 or not tabla.index.is_unique or not np.isfinite(tabla.P).all():
        raise ValueError('Serie PVGIS 2021 incompleta.')
    return tabla


def _horas_solares(indice):
    local=indice.tz_localize('Europe/Rome') if indice.tz is None else indice.tz_convert('Europe/Rome')
    return local.tz_convert('UTC').floor('h').tz_convert('Europe/Rome')


def produccion_solar(raiz, indice, tilt=45, fuente='pvgis_2021'):
    if fuente=='pvgis_2021':
        serie=_serie_pvgis(raiz,tilt).P
        salida=serie.reindex(_horas_solares(indice)).to_numpy(float)*PANEL_W/1000
    elif fuente=='pvwatts':
        p=Path(raiz)/f'data/external/pvwatts_roma_1kw_tilt{tilt}.json'
        data=json.loads(p.read_text())
        if data.get('errors') or len(data['outputs']['ac'])!=8760:
            raise ValueError('PVWatts debe aportar 8760 horas válidas.')
        serie=pd.Series(data['outputs']['ac'],index=pd.date_range('2021-01-01',periods=8760,freq='h'))
        claves=pd.to_datetime([f'2021-{t.month:02}-{t.day:02} {t.hour:02}:00' for t in indice])
        salida=serie.reindex(claves).to_numpy(float)*PANEL_W/1000
    else:raise ValueError('Fuente solar desconocida.')
    if not np.isfinite(salida).all() or (salida<0).any():
        raise ValueError('Producción solar incompleta o negativa.')
    return pd.Series(salida,index=indice,name='potencia_1panel_W')


def temperatura_2021(raiz,indice,tilt=45):
    t=_serie_pvgis(raiz,tilt).T2m.reindex(_horas_solares(indice)).to_numpy(float)
    if not np.isfinite(t).all():raise ValueError('Faltan temperaturas.')
    return pd.Series(t,index=indice,name='temperatura_C')


def auxiliares_suministro(raiz,indice,paneles,bateria_kwh,inversor_w=None,UA=None):
    from equipos import leer_equipos
    e=leer_equipos(raiz);s=e['estacion']
    extra=np.zeros(len(indice))
    if paneles:
        extra+=e['inversor']['consumo_modelado_W'] if inversor_w is None else inversor_w
    if bateria_kwh:
        temp=temperatura_2021(raiz,indice)
        coef=s['UA_modelado_W_K'] if UA is None else UA
        modulos=bateria_kwh/4
        extra+=modulos*(s['BMS_modelado_W']+coef*np.maximum(e['bateria']['temp_min_C']-temp.to_numpy(),0))
    return pd.Series(extra,index=indice,name='auxiliares_suministro_W')



def precios_horarios(raiz, indice):
    datos = pd.read_csv(Path(raiz) / 'data/external/precio_electricidad_italia_feb2026.csv')
    fecha = pd.to_datetime(datos.unix_seconds, unit='s', utc=True).dt.tz_convert('Europe/Rome').dt.tz_localize(None)
    serie = pd.Series(datos.precio_EUR_MWh.to_numpy(float), index=fecha)
    serie = serie[(serie.index.year == 2026) & (serie.index.month == 2)].resample('h').mean()
    if len(serie) != 672 or serie.isna().any():
        raise ValueError('Se necesitan las 672 horas de precios de febrero de 2026.')
    tipo = serie.groupby([serie.index.dayofweek, serie.index.hour]).mean()
    claves = pd.MultiIndex.from_arrays([indice.dayofweek, indice.hour])
    salida = tipo.reindex(claves).to_numpy(float) / 1e6  # €/Wh; mayorista sin impuestos
    if not np.isfinite(salida).all():
        raise ValueError('Faltan precios para un día de semana/hora.')
    return pd.Series(salida, index=indice, name='precio_EUR_Wh')


def despachar(demanda_w, solar_panel_w, paneles=0, bateria_kwh=0.,
              eta_c=.95, eta_d=.95, soc_min=.10, soc_max=.90, c_rate=1.,
              factor_solar=1., detalle=False, potencia_bateria_w=None, factor_capacidad=1.):
    """Autoconsumo primero, excedente a batería, déficit a red; sin arbitraje.

    Paso de un minuto; potencia solar uniforme dentro de cada hora PVWatts.
    La batería arranca en su SOC mínimo y se repite el mes hasta estado periódico.
    No recibe energía de red. La red cubre el déficit; se informa también como
    energía que faltaría si la estación estuviera aislada.
    """
    load = np.asarray(demanda_w, float)
    pv = np.asarray(solar_panel_w, float) * paneles * factor_solar
    if (len(load) != len(pv) or not np.isfinite(load).all() or not np.isfinite(pv).all()
            or (load < 0).any() or (pv < 0).any() or paneles < 0 or int(paneles) != paneles
            or bateria_kwh < 0 or not 0 < eta_c <= 1 or not 0 < eta_d <= 1
            or not 0 <= soc_min < soc_max <= 1 or c_rate <= 0):
        raise ValueError('Entradas del balance inválidas.')
    if not 0 < factor_capacidad <= 1:
        raise ValueError('Factor de capacidad inválido.')
    capacidad = bateria_kwh * 1000 * factor_capacidad
    minimo, maximo = capacidad * soc_min, capacidad * soc_max
    power = capacidad * c_rate if potencia_bateria_w is None else float(potencia_bateria_w)
    if power < 0:raise ValueError('Potencia negativa.')
    dt = 1 / 60
    demanda, generacion = load * dt, pv * dt
    neto = generacion - demanda
    directa = np.minimum(generacion, demanda)
    registros = np.zeros((len(load), 5))  # carga, descarga, red, vertido, SOC Wh
    estado = minimo
    convergencia = False
    for ciclo in range(1, 41):
        inicial = estado
        for k, saldo in enumerate(neto):
            carga = descarga = red = vertido = 0.
            if saldo >= 0:
                carga = min(saldo, power * dt, max(0., maximo - estado) / eta_c)
                estado += carga * eta_c
                vertido = saldo - carga
            else:
                descarga = min(-saldo, power * dt, max(0., estado - minimo) * eta_d)
                estado -= descarga / eta_d
                red = -saldo - descarga
            registros[k] = carga, descarga, red, vertido, estado
        if abs(estado - inicial) < .01:
            convergencia = True
            break
    if not convergencia:
        raise RuntimeError('No converge el SOC de la batería de apoyo al repetir el periodo.')
    carga, descarga, red, vertido, estados = registros.T
    diferencia = float(estado - inicial)
    perdidas = float(carga.sum() - descarga.sum() - diferencia)
    residuo = float(generacion.sum() + red.sum() - demanda.sum() - vertido.sum() - perdidas - diferencia)
    assert abs(residuo) < 1e-5
    assert (estados >= minimo - 1e-7).all() and (estados <= maximo + 1e-7).all()
    resumen = {'paneles': int(paneles), 'bateria_kWh': float(bateria_kwh),
        'potencia_FV_kWp': paneles * .4, 'superficie_paneles_m2': paneles * PANEL_M2,
        'demanda_kWh': float(demanda.sum()/1000), 'generacion_kWh': float(generacion.sum()/1000),
        'red_kWh': float(red.sum()/1000), 'vertido_kWh': float(vertido.sum()/1000),
        'perdidas_bateria_kWh': perdidas/1000,
        'autonomia_energia_pct': float(100 * (1 - red.sum()/demanda.sum())) if demanda.sum() else 100.,
        'tiempo_sin_red_pct': float(100 * (red <= 1e-7).mean()),
        'pico_red_W': float((red/dt).max()),
        'potencia_bateria_W': power, 'energia_util_bateria_kWh': bateria_kwh * factor_capacidad * (soc_max-soc_min),
        'ciclos_equivalentes_periodo': float(descarga.sum()/eta_d/capacidad) if capacidad else 0.,
        'residuo_balance_Wh': residuo, 'delta_SOC_periodo_Wh': diferencia,
        'iteraciones_SOC': ciclo, 'factor_capacidad':factor_capacidad}
    if detalle:
        tabla = pd.DataFrame({'demanda_Wh': demanda, 'solar_Wh': generacion,
            'solar_directa_Wh': directa, 'carga_bateria_Wh': carga,
            'descarga_bateria_Wh': descarga, 'red_Wh': red,
            'excedente_Wh': vertido, 'SOC_bateria_Wh': estados}, index=demanda_w.index)
        return resumen, tabla
    return resumen


def anualidad(capital, vida, tasa=.04):
    return capital / vida if tasa == 0 else capital * tasa / (1 - (1+tasa)**(-vida))


def costes_diseno(resumen, red_wh, precios, costes, factor_tarifa=1.,
                   bateria_eur_kwh=None, coste_conexion=0., fijo_red_anual=0.,
                   raiz=None, vida_bateria=None, modo_red='incremental', dias_periodo=28):
    """Equipos de referencia y tarifa neta de impuestos, con supuestos trazables.

    No se presenta la estimación €/kWh del proyecto como precio de BeePlanet.
    BTA1/STG es un escenario tarifario documentado, no un contrato obtenido.
    """
    from equipos import leer_equipos
    if raiz is None:
        raiz=next(p for p in (Path.cwd(),*Path.cwd().parents) if (p/'requirements.txt').exists())
    e=leer_equipos(raiz);sup=e['supuestos'];iva=sup['IVA_homogeneizacion']
    n,c=int(resumen['paneles']),float(resumen['bateria_kWh'])
    panel=n*e['panel']['precio_IVA_EUR']/(1+iva)
    inversor=e['inversor']['precio_IVA_EUR']/(1+iva) if n else 0.
    instalacion=sup['coste_instalacion_FV_EUR'] if n else 0.
    armario=sup['coste_armario_acondicionado_EUR']*(c/4) if c else 0.
    eur_bat=e['bateria']['precio_base_estimado_EUR_kWh'] if bateria_eur_kwh is None else bateria_eur_kwh
    capital_bat=c*eur_bat
    red_wh=np.asarray(red_wh,float);precios=np.asarray(precios,float)
    t=e['tarifa'];fraccion_anual=365/dias_periodo
    energia_mayorista=float(np.dot(red_wh,precios))
    coste_variable=(energia_mayorista*t['factor_perdidas']+red_wh.sum()/1000*t['adicional_EUR_kWh'])*factor_tarifa
    # El coste fijo solo desaparece en la alternativa aislada, identificada
    # expresamente: un 95 % de autonomía no permite eliminar el respaldo.
    cuota=(t['fijo_red_EUR_anio']+t['potencia_EUR_kW_anio']*t['contrato_kW']+t['comercializacion_EUR_anio']) if modo_red=='dedicada' else 0.
    if modo_red not in ['incremental','dedicada','aislada']:raise ValueError('Modo de conexión inválido.')
    cuota+=fijo_red_anual
    if modo_red=='aislada':
        if red_wh.sum()>1e-3:raise ValueError('La alternativa aislada no cubre toda la demanda.')
        cuota=0.;coste_conexion=0.
    vida=e['bateria']['vida_calendario_base_anios'] if vida_bateria is None else vida_bateria
    tasa=sup['descuento']
    anual_cap=(anualidad(panel,25,tasa)+anualidad(inversor,10,tasa)
        +anualidad(instalacion+armario,10,tasa)+anualidad(capital_bat,vida,tasa)+anualidad(coste_conexion,20,tasa))
    om=.4*n*costes['om']['fv_eur_kw_anio']+.01*capital_bat
    total=anual_cap+om+coste_variable*fraccion_anual+cuota
    return {'capex_suministro_EUR':panel+inversor+instalacion+armario+capital_bat+coste_conexion,
        'capex_modulos_EUR':panel,'capex_inversor_EUR':inversor,'capex_instalacion_EUR':instalacion,
        'capex_armario_EUR':armario,'capex_BOS_EUR':inversor+instalacion+armario,
        'capex_bateria_EUR':capital_bat,'precio_bateria_estimado_EUR_kWh':eur_bat,
        'electricidad_mayorista_periodo_EUR':energia_mayorista,'electricidad_periodo_EUR':coste_variable,
        'electricidad_anual_equivalente_EUR':coste_variable*fraccion_anual,
        'cuota_red_anual_EUR':cuota,'anualidad_equipos_EUR':anual_cap,'OM_anual_EUR':om,
        'coste_anual_equivalente_EUR':total,'coste_equivalente_EUR_kWh':total/(resumen['demanda_kWh']*fraccion_anual),
        'factor_tarifa':factor_tarifa,'vida_bateria_anios':vida,'modo_red':modo_red,
        'estado_precio_bateria':'Estimación del proyecto; precio BeePlanet no publicado.'}
