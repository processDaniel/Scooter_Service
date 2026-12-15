"""Equipos de referencia, compatibilidad eléctrica y geometría de proyecto."""
from pathlib import Path
import json
import math
import numpy as np
import pandas as pd


def leer_equipos(raiz):
    return json.loads((Path(raiz)/'data/external/fase3/equipos.json').read_text())


def comprobar_diseno(raiz, paneles, inclinacion=45, bateria_kwh=0):
    e=leer_equipos(raiz);p=e['panel'];i=e['inversor'];s=e['estacion'];b=e['bateria']
    if int(paneles)!=paneles or paneles<0 or bateria_kwh not in [0,*b['capacidades_kWh']]:
        raise ValueError('Número de módulos o capacidad comercial inválidos.')
    n=int(paneles)
    opciones=[]
    for orientacion,ancho_mod,largo_mod in [('vertical',p['ancho_m'],p['largo_m']),('horizontal',p['largo_m'],p['ancho_m'])]:
        for cols in range(1,n+1):
            rows=math.ceil(n/cols)
            w=cols*ancho_mod+max(0,cols-1)*s['separacion_modulos_m']
            largo=rows*largo_mod+max(0,rows-1)*s['separacion_modulos_m']
            fondo=largo*math.cos(math.radians(inclinacion))
            alto=s['altura_borde_bajo_m']+largo*math.sin(math.radians(inclinacion))
            cabe=w<=s['marquesina_ancho_m'] and fondo<=s['marquesina_fondo_m'] and alto<=s['altura_max_proyecto_m']
            opciones.append((not cabe,alto,w,fondo,cols,rows,orientacion))
    elegida=min(opciones) if opciones else (False,s['altura_borde_bajo_m'],0,0,0,0,'sin_modulos')
    no_cabe,altura,ancho,fondo,columnas,filas,orientacion=elegida
    area=n*p['ancho_m']*p['largo_m']
    # La ficha publica beta Voc, no beta Vmp: se usa una envolvente de -0,5 %/K
    # para Vmp, más conservadora y declarada como hipótesis, no dato fabricante.
    vmp_caliente=n*p['vmp_min_V']*(1-.005*(s['envolvente_Tcelda_max_C']-25))
    voc_frio=n*p['voc_max_V']*(1+abs(p['beta_tension_pct_C'])/100*(25-s['envolvente_Tcelda_min_C']))
    isc_caliente=p['isc_max_A']*(1+p['alfa_corriente_pct_C']/100*(s['envolvente_Tcelda_max_C']-25)) if n else 0
    geometria=(not no_cabe and area<=s['superficie_util_m2'])
    electrico=(n>0 and vmp_caliente>=i['MPPT_min_V'] and n*p['vmp_max_V']<=i['MPPT_max_V']
               and voc_frio<i['FV_max_V'] and p['imp_max_A']<=i['FV_corriente_max_A'] and isc_caliente<=i['FV_Isc_max_A'])
    compatible_bateria=(bateria_kwh==0 or i['bateria_min_V']<=b['tension_min_V']<b['tension_max_V']<=i['bateria_max_V'])
    grid=n==0 and bateria_kwh==0
    return {'paneles':n,'bateria_kWh':bateria_kwh,'modulos_serie':n,'ramas_paralelo':1 if n else 0,
      'Vmp_caliente_envolvente_V':vmp_caliente,'Voc_frio_envolvente_V':voc_frio,'Isc_caliente_A':isc_caliente,
      'superficie_paneles_m2':area,'peso_paneles_kg':n*p['peso_kg'],
      'orientacion_modulos':orientacion,'columnas_modulos':columnas,'filas_modulos':filas,
      'ancho_modulos_m':ancho,'fondo_proyectado_m':fondo,'altura_borde_alto_m':altura,
      'factible_geometria':bool(geometria),'factible_electrica':bool(grid or electrico),
      'compatible_bateria':bool(compatible_bateria),'factible':bool(grid or (geometria and electrico and compatible_bateria)),
      'nota':'Plano paramétrico y envolvente térmica; confirmar estructura y revisión del equipo antes de instalar.'}


def parametros_bateria(raiz, capacidad):
    e=leer_equipos(raiz);b=e['bateria'];i=e['inversor']
    if capacidad not in [0,*b['capacidades_kWh']]:raise ValueError('Capacidad fuera de la gama BeeBattery Home.')
    nominal=dict(zip(b['capacidades_kWh'],b['potencias_W'])).get(capacidad,0)
    return {'potencia_bateria_w':min(nominal,i['potencia_AC_W']),
            'soc_min':b['SOC_min_operativo'],'soc_max':b['SOC_max_operativo'],
            'eta_c':e['supuestos']['eta_carga_estacion'],'eta_d':e['supuestos']['eta_descarga_estacion']}
