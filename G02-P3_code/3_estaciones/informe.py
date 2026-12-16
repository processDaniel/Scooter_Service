"""Memoria y figuras de la fase 3, generadas desde los resultados comprobados."""
from pathlib import Path
import json,textwrap
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
from matplotlib.backends.backend_pdf import PdfPages


def tabla_md(t):
    def valor(x):
        if isinstance(x,(float,np.floating)):return f'{x:,.3f}'
        return str(x).replace('|','/')
    lineas=['| '+' | '.join(map(str,t.columns))+' |','| '+' | '.join(['---']*len(t.columns))+' |']
    lineas+=['| '+' | '.join(valor(x) for x in fila)+' |' for fila in t.itertuples(index=False,name=None)]
    return '\n'.join(lineas)


def generar_informe(raiz):
    raiz=Path(raiz);base=raiz/'results/tables/fase3_lscp'
    figdir=raiz/'results/figures/fase3_lscp';figdir.mkdir(parents=True,exist_ok=True)
    report=raiz/'results/reports';report.mkdir(parents=True,exist_ok=True)
    folder=raiz/'G02-P3_code/3_estaciones'
    cfg=json.loads((base/'07_demanda/configuracion.json').read_text())
    solarcfg=json.loads((base/'08_fotovoltaica/configuracion.json').read_text())
    e=json.loads((raiz/'data/external/fase3/equipos.json').read_text())
    fuentes=json.loads((raiz/'data/external/fase3/fuentes.json').read_text())
    decision=json.loads((base/'10_decision/decision_final.json').read_text())
    final=pd.read_csv(base/'10_decision/comparacion_final.csv')
    robusta=decision['opcion_autonomia_95_robusta']
    if robusta is None:raise ValueError('No hay alternativa robusta para cerrar la memoria.')
    geometria=json.loads((base/'10_decision/compatibilidad_diseno_robusto.json').read_text())
    demandas=pd.read_csv(base/'07_demanda/demanda_estacion_minuto.csv',index_col=0,parse_dates=True)
    perfil=pd.read_csv(base/'09_almacenamiento/balance_diseno_autonomo_minuto.csv',index_col=0,parse_dates=True)
    clima=pd.read_csv(base/'09_almacenamiento/sensibilidad_clima.csv')
    estable=pd.read_csv(base/'07_demanda/evaluacion_estable.csv')
    anual=pd.read_csv(base/'10_decision/extension_anual_sintetica.csv')
    cuadros=[]
    def guardar(fig,nombre,titulo):
        fig.tight_layout();fig.savefig(figdir/f'{nombre}.png',dpi=180,bbox_inches='tight')
        fig.savefig(figdir/f'{nombre}.svg',bbox_inches='tight')
        cuadros.append((fig,titulo))
    fig,axs=plt.subplots(2,1,figsize=(11,6))
    demandas.resample('h').mean().plot(ax=axs[0],linewidth=.8)
    axs[0].set(ylabel='Potencia media horaria (W)',title=f"Demanda de recarga y control: {cfg['estacion_id']}")
    (demandas.resample('D').sum()/60/1000).plot(ax=axs[1])
    axs[1].set(ylabel='Energía diaria (kWh)',xlabel='Fecha de febrero de 2021')
    guardar(fig,'01_demanda','Demanda temporal de recarga y control, antes de auxiliares del suministro')
    fig,axs=plt.subplots(1,2,figsize=(11,4.5))
    incl=pd.read_csv(base/'08_fotovoltaica/comparacion_inclinaciones.csv')
    incl.set_index('inclinacion_grados')[['energia_febrero_1panel_kWh','PVWatts_referencia_1panel_kWh']].rename(columns={'energia_febrero_1panel_kWh':'PVGIS ERA5 2021','PVWatts_referencia_1panel_kWh':'PVWatts, clima de referencia'}).plot.bar(ax=axs[0])
    axs[0].set(xlabel='Inclinación (grados)',ylabel='kWh/panel/febrero')
    axs[1].add_patch(Rectangle((0,0),4,2.7,facecolor='#eee',edgecolor='black'))
    tilt=solarcfg['inclinacion_grados']
    wm=1.708 if geometria['orientacion_modulos']=='horizontal' else 1.044
    lm=(1.044 if geometria['orientacion_modulos']=='horizontal' else 1.708)*np.cos(np.deg2rad(tilt))
    for j in range(geometria['paneles']):
        x=(j%geometria['columnas_modulos'])*(wm+.02)
        y=(j//geometria['columnas_modulos'])*(lm+.02*np.cos(np.deg2rad(tilt)))
        axs[1].add_patch(Rectangle((x,y),wm,lm,facecolor='#2878b5',edgecolor='white'))
    axs[1].set(xlim=(-.1,4.1),ylim=(-.1,2.8),xlabel='m',ylabel='m',title='Plano paramétrico, sin levantamiento')
    axs[1].set_aspect('equal')
    guardar(fig,'02_solar_y_geometria','Recurso solar y geometría de módulos del diseño comercial')
    fig,axs=plt.subplots(2,1,figsize=(11,6))
    periodo=perfil.iloc[:7*1440]
    periodo[['demanda_Wh','solar_Wh','red_Wh']].resample('h').sum().plot(ax=axs[0])
    axs[0].set_ylabel('Wh/h')
    (periodo.SOC_bateria_Wh.resample('h').last()/1000).plot(ax=axs[1],color='#258672')
    axs[1].set(ylabel='Energía de apoyo (kWh)',xlabel='Fecha')
    guardar(fig,'03_balance_y_bateria','Desfase FV–demanda y energía almacenada, primera semana')
    fig,ax=plt.subplots(figsize=(11,4.5))
    clima.set_index('escenario')[['autonomia_energia_pct','tiempo_sin_red_pct']].plot.barh(ax=ax)
    ax.axvline(95,color='black',linestyle='--');ax.set(xlabel='Porcentaje (%)',ylabel='')
    guardar(fig,'04_robustez','Robustez del diseño elegido: peor ventana de 48 horas y condiciones combinadas')
    fig,ax=plt.subplots(figsize=(11,4.5))
    final.set_index('alternativa').coste_anual_equivalente_EUR.plot.barh(ax=ax,color='#2878b5')
    ax.set(xlabel='Coste anual equivalente local (€/año), batería a precio estimado',ylabel='')
    guardar(fig,'05_costes','Comparación de suministro con referencias de equipos y tarifa')
    tramos=pd.read_csv(base/'07_demanda/tramos_carga_SOC_estacion.csv')
    fig,ax=plt.subplots(figsize=(9,4))
    ax.hist(tramos.SOC_inicio_pct,bins=30,color='#2878b5')
    ax.set(xlabel='SOC al inicio de cada tramo de carga (%)',ylabel='Tramos',title='Son intervalos de control, no inicios de sesiones completas')
    guardar(fig,'06_soc_recarga','SOC durante los intervalos reales simulados de recarga')
    fuentes_md='\n'.join(f"- **{k}**: [{f['titulo']}]({f['url']}). Consulta: {f['consulta']}. {f['estado']}" for k,f in fuentes.items())
    seleccion=estable[estable.horario.eq(cfg['horario_operativo'])].iloc[0]
    cols=['alternativa','horario','paneles','bateria_kWh','autonomia_energia_pct','tiempo_sin_red_pct','coste_anual_equivalente_EUR']
    fijo=e['tarifa']['fijo_red_EUR_anio']+e['tarifa']['potencia_EUR_kW_anio']*e['tarifa']['contrato_kW']+e['tarifa']['comercializacion_EUR_anio']
    texto=f'''# Estaciones de recarga: memoria de cierre de la fase 3

## 1. Alcance y decisión calculada

Este capítulo cierra el análisis académico de la fase 3 con las 140 estaciones LSCP y el diseño de una estación concreta, **{cfg['estacion_id']}**, en {cfg['lat']:.6f}, {cfg['lon']:.6f}. Se conservan las fases 1 y 2. El periodo observado es febrero de 2021, 28 días; las solicitudes y distancias proceden del piloto validado.

La opción de menor coste del caso de conexión existente es **{decision['decision_coste']['alternativa']}**, con **{decision['decision_coste']['coste_anual_equivalente_EUR']:.2f} €/año equivalente de suministro incremental**. El importe utiliza una referencia de tarifa variable con cargos, sin impuestos, y no incluye una factura fija ya existente.

La alternativa comercial de alta autonomía usa **{int(robusta['paneles'])} paneles Eleksol de 400 W ({robusta['potencia_FV_kWp']:.1f} kWp), una BeeBattery Home de {robusta['bateria_kWh']:g} kWh nominales ({robusta['energia_util_bateria_kWh']:g} kWh útiles) y un Ingeteam INGECON SUN STORAGE 1Play 3TL M**. En el caso base cubre {robusta['autonomia_energia_pct']:.2f} % de la energía y {robusta['tiempo_sin_red_pct']:.2f} % de los minutos sin importación. Su coste es **{robusta['coste_anual_equivalente_EUR']:.2f} €/año equivalente**, condicionado al precio de batería estimado, no cotizado por BeePlanet.

La decisión económica no impone instalar FV. El diseño solar se entrega como alternativa técnica y se mantiene el respaldo cuando un escenario presenta déficit. El análisis compara la familia de equipos y políticas evaluada; no afirma un óptimo universal ni certifica una instalación física.

## 2. Flujo reproducible

1. [07_carga_estaciones.ipynb](07_carga_estaciones.ipynb): demanda de la red, políticas de recarga, estado de batería e instrumentación SOC.
2. [08_dimensionamiento_fotovoltaico.ipynb](08_dimensionamiento_fotovoltaico.ipynb): recurso 2021, paneles, MPPT y plano paramétrico.
3. [09_dimensionamiento_bateria_apoyo.ipynb](09_dimensionamiento_bateria_apoyo.ipynb): batería comercial, balance y pruebas robustas.
4. [10_decision_estacion_recarga.ipynb](10_decision_estacion_recarga.ipynb): costes, conexiones, precios de equilibrio y extensión anual sintética.

Los módulos `carga.py`, `energia.py`, `equipos.py` y `estudio.py` conservan la lógica. `data/external/fase3/equipos.json` contiene los parámetros y su carácter documentado o supuesto; `fuentes.json` identifica los documentos, precios y estados de descarga. Los resultados están en `results/tables/fase3_lscp/`.

## 3. Movilidad, SOC y recarga

Se utiliza la flota de movilidad **{cfg['movilidad']}**. La simulación asigna identidad a cada vehículo de esa flota; `idS` conserva el identificador original del piloto, pero no sustituye al vehículo simulado. Se reevalúan todas las solicitudes, porque la batería puede cambiar los viajes atendidos.

Se exige vehículo disponible, slot de destino reservable y energía de viaje más reserva de llegada. Un viaje rechazado no produce una llegada posterior. Los vehículos en ruta no cargan ni se redistribuyen. La redistribución diaria conserva identidad y batería, y no añade energía.

Se cruzan dos diseños, cinco bandas de carga y tres franjas: 30 casos iniciales. Se vuelven a comparar las políticas factibles después de repetir dos meses de calentamiento; no se reinician los inventarios ni las baterías. Se corrige el criterio económico por la variación de energía almacenada. Ese calentamiento no convierte los datos en una previsión futura ni garantiza un ciclo periódico individual de cada patinete.

La selección de referencia usa **{cfg['politica_operativa']}**, franja **{cfg['horario_operativo']}** y **{cfg['cargadores_base']} canal simultáneo por estación**. El resultado es **{seleccion.servicio_pct:.3f} % de servicio**, mínimo local de **{seleccion.servicio_local_min_pct:.3f} %** y **{int(seleccion.rechazos_bateria)} rechazos por batería**. La protección local se aplica a estaciones con al menos 20 solicitudes.

La capacidad nominal de cada patinete es 572,4 Wh, heredada como supuesto de la fase 2. El mínimo para alquilar es 20 % y se reserva 5 % al llegar. La carga urgente actúa por debajo de 20 % hasta 30 %. La carga normal inicia por debajo del umbral elegido y continúa hasta el objetivo aunque supere ese umbral durante la sesión.

La salida eléctrica de referencia es **42 V × 2 A = 84 W máximos**, documentada para cargadores Modiary de esa familia. El rendimiento del 90 % sigue siendo una hipótesis: la entrada modelada puede alcanzar 93,33 W por canal. No se usa la corriente máxima de entrada de etiqueta como consumo constante. Se aproxima una fase CV desde 80 % SOC, reduciendo linealmente la potencia hasta la mitad al 100 %. Esa rampa no es una curva publicada por el fabricante.

Para mantener la operación sin cambiar enchufes manualmente, se requiere distribución conmutada hacia los conectores de los anclajes. Un canal simultáneo no significa un único conector físico. El acceso al SOC y el mando de carga se formulan como requisitos del gestor de flota/BMS; la búsqueda pública no ha proporcionado el protocolo privado de Lime ni una integración ensayada del conector concreto.

El archivo `07_demanda/tramos_carga_SOC_estacion.csv` contiene **{len(tramos):,} intervalos**, con vehículo, estación, inicio, fin, SOC inicial/final y energía. Los SOC de inicio son los de cada tramo de control, no los de inicio de una sesión completa. Por eso aparecen valores superiores al umbral de inicio de carga mientras una sesión continúa.

![Demanda temporal](../../results/figures/fase3_lscp/01_demanda.png)

## 4. Recurso solar del año 2021

La fuente principal es **PVGIS 5.3 ERA5, 2021**, consultada en la estación de referencia, no una medición in situ. Se descargan 8.760 horas de potencia modelada de 1 kWp para cuatro inclinaciones. Los registros ERA5 en `:30 UTC` se asignan al intervalo que contiene su centro y se convierten a Roma. El índice conserva zona horaria en la extensión anual para respetar los cambios de hora.

Se usa sur, montaje fijo libre y 14 % de pérdidas agregadas de sistema. La producción de un panel es 0,4 veces la del sistema de 1 kWp. No se multiplican de nuevo el 14 % ni la eficiencia de módulo. PVWatts International se conserva como contraste climático independiente, sin presentarlo como observación del tiempo de 2021.

La inclinación seleccionada por producción de febrero entre las admisibles es **{tilt}°**. La potencia se mantiene uniforme dentro de cada hora para el balance por minuto; no se representa nubosidad subhoraria. El horizonte topográfico de la fuente no sustituye a las sombras de edificios de Roma.

## 5. Panel, inversor y comprobación geométrica

El panel de referencia es Eleksol PSFM-ELEK400BLACK: 400 W nominales, 1708 × 1044 × 30 mm, 18 kg y 198 € con IVA aportados por el usuario. La ficha y la web contienen valores eléctricos contradictorios. Se conserva la discrepancia y se utiliza una envolvente: Vmp mínimo 33,4 V, Voc máximo 42,1 V, Imp máximo 11,68 A e Isc máximo 12,87 A. El caso 390,1/400 W comprueba el efecto de la inconsistencia Vmp×Imp.

El inversor de referencia es la revisión de 80–480 V MPPT del **1Play 3TL M**, 3 kW AC, batería 40–460 V, máximo FV 550 V, límite de entrada 13,5 A e Isc 18 A por MPPT. Se verifica la lista de baterías aprobadas, incluidas versiones de firmware. No se mezclan las características de revisiones con MPPT mínimo de 125 V.

La envolvente contempla celda de −10 a 70 °C. Como no está publicado beta Vmp, se usa −0,5 %/K como hipótesis conservadora; para Voc se utiliza el extremo documentado −0,38 %/K. Bajo esa envolvente, un número de módulos suficiente por energía puede no alcanzar el MPPT.

El diseño elegido forma **{geometria['modulos_serie']} módulos en serie y {geometria['ramas_paralelo']} rama**, con:

| Comprobación | Resultado |
|---|---|
| Vmp en la envolvente caliente | {geometria['Vmp_caliente_envolvente_V']:.2f} V, frente a mínimo 80 V |
| Voc en la envolvente fría | {geometria['Voc_frio_envolvente_V']:.2f} V, inferior a 550 V |
| Isc en caliente | {geometria['Isc_caliente_A']:.2f} A, inferior a 18 A |
| Área real de los módulos | {geometria['superficie_paneles_m2']:.3f} m² |
| Peso de módulos | {geometria['peso_paneles_kg']:.0f} kg |
| Disposición | {geometria['filas_modulos']} filas × {geometria['columnas_modulos']} columnas, {geometria['orientacion_modulos']} |
| Proyección | {geometria['ancho_modulos_m']:.3f} × {geometria['fondo_proyectado_m']:.3f} m |
| Borde alto de la hipótesis geométrica | {geometria['altura_borde_alto_m']:.3f} m |

La marquesina se define con 4 × 2,7 m, borde inferior a 2,4 m y límite de altura de 4,5 m. Es un plano paramétrico de proyecto, no una medición de la acera ni un cálculo estructural. La batería va en suelo, protegida, no sobre la cubierta.

![Solar y geometría](../../results/figures/fase3_lscp/02_solar_y_geometria.png)

## 6. BeeBattery y sincronización generación–consumo

Se comparan **4/8/12 kWh, Li-ion LMO de segunda vida, 90 V nominales y 4/5/5 kW nominales**, con potencia AC limitada por el inversor a 3 kW. La capacidad comercial se usa tal como se declara, sin descontar una segunda vez el estado previo de segunda vida. La degradación se estudia por separado.

La ficha del modelo 4 kWh documenta 72–100 V, DoD admisible 90 %, IP43, 5–40 °C y ubicación preferente interior. La operación del estudio conserva SOC 10–90 %: ventana del 80 %, por debajo del DoD máximo. Se requieren armarios protegidos y acondicionados si la instalación es exterior.

Se incluyen 10 W continuos del inversor como cota de modelado a partir del standby publicado <10 W, 1 W de BMS y calefacción UA×max(5−Tamb,0), UA=3 W/K por módulo equivalente de 4 kWh. Consumo BMS, UA, aislamiento, precio y solución de armario son hipótesis con sensibilidad. Este cálculo cuasiestático de invierno no certifica el control térmico real ni la refrigeración de verano.

El flujo prioriza FV directa, después carga desde excedentes y descarga para el déficit; la red cubre lo que falta. No se carga el almacenamiento desde red ni se venden excedentes. Los rendimientos de ruta del 95 % por sentido son hipótesis diferenciadas de la ficha. El SOC comienza en el mínimo y el mes se repite hasta ciclo periódico, sin energía inicial gratuita. Se comprueban balance, capacidad y potencia.

El diseño robusto añade **{robusta['auxiliares_suministro_kWh']:.3f} kWh** de auxiliares del suministro a **{robusta['demanda_recarga_control_kWh']:.3f} kWh** de recarga y control del mes. El total que debe cubrir es **{robusta['demanda_kWh']:.3f} kWh**.

![Balance](../../results/figures/fase3_lscp/03_balance_y_bateria.png)

## 7. Autonomía y pruebas

Se fija como hipótesis de estudio «la mayor parte del tiempo» en **al menos 95 % de energía y de minutos sin importación**. No basta con energía solar mensual mayor que demanda: se comprueba su coincidencia temporal mediante almacenamiento, pérdidas y potencia.

Se evalúan −25 % de FV, capacidad retenida al 70 %, recurso PVWatts y nominal de 390,1 W. Se ensayan las **27 posiciones posibles de 48 horas sin generación** en febrero, solas y combinadas con −25 % de FV y SoH70. Se guardan los mínimos de energía y tiempo aunque correspondan a ventanas distintas. Son escenarios definidos, no una probabilidad de fallo ni una garantía anual.

{tabla_md(clima[['escenario','autonomia_energia_pct','tiempo_sin_red_pct']])}

![Robustez](../../results/figures/fase3_lscp/04_robustez.png)

## 8. Presupuesto y tarifa

El precio de batería BeePlanet no está publicado: el catálogo consultado lo indica a consultar y la referencia Home es histórica. Se conserva **711 €/kWh como estimación base del proyecto**, con 259,47 €/kWh y batería gratuita como sensibilidad. No se presenta como cotización del fabricante. La vida económica base de 5 años es una hipótesis conservadora, distinta de garantía y de ciclos estimados.

Los importes genéricos conservan la base de euros 2025 de `costes.json`, mientras las cotizaciones y tarifa son referencias de 2026. No se aplica una actualización de inflación: se mantiene esta limitación y se ensayan rangos de costes.

El inversor tiene referencia de catálogo de 1.649,96 € con impuestos, sin disponibilidad confirmada. Se homogeneiza con IVA supuesto del 21 %. El montaje FV se estima en 500 € y el armario acondicionado en 600 € por módulo de 4 kWh. No se vuelve a sumar el coste completo €/kWp al de paneles e inversor. Los cargadores y la distribución son infraestructura común cuyo presupuesto definitivo requiere conector y control validados.

El CSV del usuario se conserva intacto. A su precio mayorista proxy se aplican pérdidas de 1,10 y componentes variables adicionales documentadas de 0,1091182 €/kWh. La referencia de contador dedicado BTA1/STG añade **{fijo:.3f} €/año** para contrato supuesto de 1,5 kW. No se afirma elegibilidad ni contrato real. Los importes de energía se comparan netos de impuestos; la convención fiscal de equipos y los euros de referencia se declaran como aproximaciones.

Se comparan red incremental existente, contador dedicado y sistema aislado sin déficit en el periodo. La acometida se ensaya en 0/500/1.500/3.000/6.000 €, sin atribuirlos al distribuidor. Se publica el precio de equilibrio de la batería, incluido cuando es negativo: en ese caso la alternativa FV no igualaría al caso base ni con una batería gratuita.

{tabla_md(final[cols])}

El coste coordinado añade al coste local las diferencias operativas del resto de la red entre franjas. No se premia una estación que traslada sus recargas a otras mediante la redistribución. La comparación principal expresa un año equivalente de febrero repetido 365/28, no un año de datos observados.

![Costes](../../results/figures/fase3_lscp/05_costes.png)

## 9. Extensión anual separada

Se utiliza el clima modelado de las 8.760 horas UTC de 2021, convertido a hora local con cambio horario, y una demanda sintética obtenida de la media por minuto de semana de febrero. Los precios de febrero también se repiten por día de semana/hora. El resultado prueba esa proyección, no un año de movilidad medido ni una garantía de operación futura.

{tabla_md(anual[['alternativa_origen','paneles','bateria_kWh','autonomia_energia_pct','tiempo_sin_red_pct']])}

## 10. Cierre y condiciones de ejecución

Quedan calculados los tres requisitos: energía y potencia temporal de cada estación; número de paneles para la estación concreta; capacidad de apoyo para el desfase entre generación y consumo. Se incluye comparación económica independiente para decidir si adoptar FV. La autonomía energética no elimina la redistribución nocturna de vehículos.

Para pasar del estudio académico a una instalación construible se necesitan datos que la búsqueda pública no certifica: oferta y disponibilidad del proveedor; revisión exacta de equipos y firmware; superficie, sombras y estructura levantadas en campo; y acceso real al SOC, conector y mando de carga del patinete. La ficha comercial no proporciona un protocolo privado de Lime. Estos puntos se mantienen explícitos y no se sustituyen por datos inventados.

La conclusión económica es condicional al escenario de conexión y tarifa. La alternativa solar comercial queda dimensionada y validada dentro de las condiciones simuladas; no se afirma que la red sea siempre mejor en cualquier ubicación o contrato.

## 11. Verificación y entregables

Las pruebas físicas cubren reservas, energía insuficiente, CV, tiempos parciales, final de carga urgente, conservación de flota, redistribución y registro SOC. Las de equipos comprueban MPPT, gama de batería, potencia y alineamiento solar. La auditoría sin restricciones energéticas reproduce el 100 % de los viajes de ambos diseños LSCP. Los resultados de la validación final están en `results/tables/fase3_lscp/10_decision/validacion.json`.

- Tablas: `results/tables/fase3_lscp/07_demanda/` a `10_decision/`.
- Figuras exportadas PNG y SVG: `results/figures/fase3_lscp/`.
- Capítulo PDF: `results/reports/fase3_estaciones.pdf`.
- Fuentes y equipos: `data/external/fase3/`.
- Esta memoria: `G02-P3_code/3_estaciones/estaciones.md`.

```sh
python -m unittest discover -s G02-P3_code/3_estaciones -p 'test_*.py' -v
```

Para regenerar las tablas, ejecutar 07 → 08 → 09 → 10. Para regenerar las figuras y el capítulo desde esas tablas:

```sh
python G02-P3_code/3_estaciones/informe.py
```

## 12. Referencias y estado de los datos

{fuentes_md}
'''
    (folder/'estaciones.md').write_text(texto)
    # Capítulo breve en PDF, sin dependencias fuera del proyecto.
    with PdfPages(report/'fase3_estaciones.pdf') as pdf:
        def pagina(titulo,parrafos):
            fig=plt.figure(figsize=(8.27,11.69));fig.patch.set_facecolor('white')
            fig.text(.08,.94,titulo,fontsize=17,weight='bold',va='top')
            y=.88
            for parrafo in parrafos:
                for linea in textwrap.wrap(parrafo,width=91):
                    fig.text(.08,y,linea,fontsize=10,va='top');y-=.020
                y-=.016
            fig.text(.08,.035,'PIDS · Fase 3 · LSCP · Roma · Resultados y supuestos documentados',fontsize=8,color='#555')
            pdf.savefig(fig);plt.close(fig)
        pagina('Estaciones de recarga: cierre de fase 3',[
            f"Caso de estudio: {cfg['estacion_id']}, {cfg['lat']:.6f}, {cfg['lon']:.6f}. Periodo observado: febrero de 2021. Se calcula demanda para las 140 estaciones y se dimensiona una estación concreta.",
            f"La operación seleccionada mantiene {seleccion.servicio_pct:.3f} % de servicio, sin rechazos por batería. Se utiliza la banda {cfg['politica_operativa']} en franja {cfg['horario_operativo']}, con {cfg['cargadores_base']} canal simultáneo de carga.",
            f"El diseño comercial de autonomía usa {int(robusta['paneles'])} paneles de 400 W y BeeBattery Home de {robusta['bateria_kWh']:g} kWh nominales, {robusta['energia_util_bateria_kWh']:g} kWh útiles. Se verifican MPPT, tensión/corriente, geometría paramétrica, energía, potencia y almacenamiento.",
            f"La opción de menor coste del caso de conexión existente es red: {decision['decision_coste']['coste_anual_equivalente_EUR']:.2f} €/año de suministro incremental. La opción solar cuesta {robusta['coste_anual_equivalente_EUR']:.2f} €/año equivalente con batería a precio estimado.",
            'El precio BeePlanet está a consultar. Las sensibilidades incluyen batería gratuita y precios de equilibrio. La conclusión no atribuye al fabricante precios no publicados.',
            'La fuente solar principal es PVGIS ERA5 2021; PVWatts es contraste climático. La extensión anual utiliza demanda semanal sintética, no movilidad anual observada.',
            'Las siguientes páginas contienen figuras exportadas. Métodos, tablas y referencias completas están en estaciones.md y en los cuatro notebooks.'])
        for fig,titulo in cuadros:
            fig.suptitle(titulo,fontsize=11)
            pdf.savefig(fig,bbox_inches='tight');plt.close(fig)
        pagina('Condiciones del estudio y de su ejecución',[
            'Los valores medidos del piloto son viajes, horarios, distancias y coordenadas. Consumos, SOC, recargas y generación son resultados modelados.',
            'El cargador tiene referencia eléctrica 42 V/2 A. Eficiencia del 90 % y rampa CV son hipótesis. El gestor necesita acceso al SOC y control del canal; el protocolo concreto del patinete no está verificado.',
            'La batería de referencia es de instalación interior, IP43 y 5–40 °C. Para exterior se requiere armario protegido y acondicionado. El cálculo de calefacción es cuasiestático; no certifica climatización real ni refrigeración de verano.',
            'La geometría de la marquesina es un plano paramétrico. No se han certificado sombras urbanas, estructura, permisos ni disponibilidad de superficie.',
            'Los precios de catálogo, montajes y costes genéricos no son una oferta vinculante. La tarifa BTA1/STG es un escenario documentado, no un contrato conseguido.',
            'Se conservan las fases 1 y 2. La trazabilidad y los balances se comprueban con huellas y pruebas; no se modifica el CSV de precios aportado por el usuario.'])
        pagina('Referencias de consulta',[
            'PVGIS JRC: series horarias ERA5 2021, 1 kWp, cuatro inclinaciones. Datos originales y metadatos conservados.',
            'Eleksol PSFM-ELEK400BLACK: ficha PDF del fabricante distribuida por Distribuciones Solares; precio aportado desde Fusión Energía Solar.',
            'Ingeteam: ficha INGECON SUN STORAGE 1Play TL M, revisión MPPT 80 V; lista de baterías aprobadas ABH2010IMB09_N, 01/09/2025.',
            'BeeBattery Home: ficha del fabricante indexada y catálogo Gabyl mayo 2024, p.45. El documento Home es histórico y no demuestra stock actual.',
            'Modiary: certificado de modelos BC238360020/BC257360020 en manual de KAMA. Compatibilidad Lime Gen 3 en fuente secundaria; precio de sustituto Lime-S en escootervision.',
            'Tarifas: e-distribuzione 2026 BTA1–BTA5 y Magis STG microempresas febrero 2026. Se conserva el CSV mayorista de precios del usuario.',
            'URL, fecha, estados de descarga y parámetros: data/external/fase3/fuentes.json y equipos.json. Referencias completas enlazadas en estaciones.md.'])
    return folder/'estaciones.md',report/'fase3_estaciones.pdf'

if __name__=='__main__':
    raiz=next(p for p in (Path.cwd(),*Path.cwd().parents) if (p/'requirements.txt').exists())
    print(*generar_informe(raiz),sep='\n')
