# Estudio de consumo de los patinetes de Roma

## 1. Objetivo y alcance

Se analiza **cada registro del CSV original**, conservando su identificador de fila como `viaje_id`. Se estiman distancias, perfiles altimétricos, fuerzas, trabajo mecánico, energía extraída de batería y energía eléctrica necesaria para reponerla. Los resultados se desglosan por viaje, patinete, día, hora y estación propuesta.

La energía es una **estimación condicionada a hipótesis**, no una lectura del BMS: no hay corriente, tensión instantánea, estado de carga ni GPS intermedio en la base. El código no transforma una ruta calculada en una supuesta trayectoria observada.

## 2. Qué distancia conocemos

El CSV contiene `dis` en metros y `tt` en segundos. `vel` se contrasta con `3.6 * dis / tt`. Por tanto, no es necesario sustituir `dis` por la línea recta entre coordenadas. Tampoco se debe sumar a `dis` un factor de rodeo o la distancia de otra ruta: duplicaría desplazamiento que puede estar ya registrado.

Se conservan tres magnitudes distintas:

| Magnitud | Interpretación |
|---|---|
| `dis` | Distancia registrada por el dataset; fuente principal de longitud del viaje |
| `distancia_recta_m` | Distancia de gran círculo entre extremos, usada para auditoría |
| `distancia_ruta_conectores_m` | Longitud de una ruta candidata por calles más los accesos desde las coordenadas al grafo |

Las sumas de distancias se comparan sobre cohortes iguales. El total de rutas candidatas solo incluye viajes con perfil; la tabla `comparacion_distancias_cohortes.csv` muestra por separado todos los validados y el subconjunto modelado. No debe compararse una suma parcial de rutas con toda la distancia registrada sin informar de la cobertura.

La línea recta es únicamente un contraste geométrico. El consumo principal usa la distancia registrada y un perfil topográfico proxy; se calcula también una estimación independiente con toda la distancia de la ruta candidata.

Sin puntos intermedios no se pueden identificar de forma única desvíos, calles realmente elegidas, paradas, recorridos circulares ni obras. Una ruta más corta de la red es una candidata, no prueba de que el conductor la siguiera.

## 3. Datos originales, limpieza y cobertura

Se reutilizan los identificadores validados por el EDA para mantener la coherencia con movilidad y estaciones. El archivo final contiene también los registros descartados allí, señalados por `valido_eda=False`. Los agregados principales utilizan los viajes validados; no se cambia silenciosamente la limpieza previa. `auditoria_patinetes_todos.csv` incluye todos los identificadores originales, también los que solo tienen viajes descartados; no les atribuye energía válida cero. `consumo_por_calidad.csv` separa perfiles sin advertencias, perfiles con advertencias y viajes sin perfil.

Las advertencias distinguen distancia registrada incompatible con la recta, acceso lejano a la red, discrepancia entre longitudes registrada/candidata, pendientes extremas del proxy, puentes/túneles y velocidades modeladas superiores a la especificación de referencia. Los umbrales son criterios exploratorios de auditoría, no una calibración GPS.

Si no existe ruta dirigida, ambos extremos se ajustan al mismo nodo o faltan alturas, el viaje conserva su distancia y diagnóstico. **Su energía topográfica queda sin estimación, no se imputa cero.** El contrafactual plano se almacena aparte y no sustituye silenciosamente un perfil ausente. Cada agregado informa de la cobertura del modelo.

## 4. Red de calles y rutas

Se utiliza el [extracto histórico Centro de Italia de Geofabrik](https://download.geofabrik.de/europe/italy/centro/index.html), archivo `centro-210101.osm.pbf`, con información de OpenStreetMap anterior al piloto. Es preferible temporalmente a emplear sin advertencia una red de 2026, pero no identifica cambios de enero/febrero de 2021.

`preparar_fuentes.py` descarga el archivo y recorta la zona de Roma en dos lecturas con Pyosmium. Guarda solo las calles y nodos de la zona en un JSON comprimido. El PBF regional se conserva en el directorio temporal; la URL, la huella SHA-256, el recorte y la fecha del snapshot quedan documentados en `fuentes/procedencia.json`.

El grafo conserva los vértices que describen curvas de las calles, por lo que su longitud suma tramos de la vía, no la cuerda entre extremos. Se respetan sentidos únicos y excepciones de bicicleta representadas en etiquetas simples. Se excluyen autopistas, vías rápidas, escaleras, vías propuestas/en construcción y accesos explícitamente incompatibles con el perfil. Las vías peatonales solo se admiten con permiso explícito para bicicletas.

Este es un **perfil de aproximación ciclable**, no una certificación de circulación legal del VMP. No interpreta todas las restricciones de giro mediante relaciones OSM, obras temporales, semáforos ni reglas específicas del servicio. Se utiliza la componente débil principal y se registra su tamaño. Se informa de la separación entre el origen/destino real y el nodo más próximo: los conectores son segmentos de ajuste, no calles observadas.

La búsqueda A* minimiza longitud. La heurística utiliza coordenadas planas locales con un factor calculado de los arcos para que nunca supere su coste; se conserva así la condición de cota inferior. El enrutamiento se ejecuta localmente, sin miles de solicitudes a una API pública.

## 5. Elevación, ascensos y descensos

Se descarga [Mapzen Terrain Tiles, disponible en AWS Open Data](https://registry.opendata.aws/terrain-tiles/), tesela Skadi `N41E012.hgt.gz`. La [documentación del proveedor](https://github.com/tilezen/joerd/blob/master/docs/use-service.md) describe el formato. Las [atribuciones de sus fuentes originales](https://github.com/tilezen/joerd/blob/master/docs/attribution.md) se conservan también en `fuentes/atribucion_dem.md`.

La tesela tiene 3.601 × 3.601 muestras, con paso de un segundo de arco: aproximadamente 31 m en dirección norte-sur y 23 m este-oeste a la latitud de Roma. Ese espaciado **no equivale a exactitud vertical ni permite detectar bordillos**. El DEM representa terreno, no necesariamente la altura del tablero de un puente o del interior de un túnel.

Se interpola bilinealmente la altura sobre puntos equiespaciados de la ruta candidata. En puentes/túneles etiquetados se aproxima el perfil entre los accesos mediante interpolación lineal, evitando seguir artificialmente el cauce o la colina superior. Es una corrección proxy configurable (`interpolar_puentes_tuneles`), no una cota medida del tablero/galería; estas rutas siguen señaladas para revisión. El muestreo se fija en 30 m. Un filtro gaussiano de sigma igual a una muestra reduce ondulaciones de ruido; se conserva la altura de los extremos. Se exportan perfil bruto, perfil suavizado, ascenso bruto, ascenso/descenso suavizados y pendientes. El valor nodata `-32768` nunca se interpreta como una altura real.

Para cada segmento: `alpha = atan2(Delta_z, Delta_x)`. El ascenso acumula únicamente diferencias positivas y el descenso las negativas en valor absoluto. La suma algebraica del relieve coincide con el desnivel de los extremos. Ascender 30 m y descender 30 m no implica gasto cero.

El mapa `mapas/mapa_alturas_y_rutas.html` muestra el relieve y una capa alternable con rutas destacadas. El mapa no dibuja los 25.186 recorridos a la vez: todos los perfiles disponibles permanecen accesibles en la caché. La figura `figuras/relieve_roma.png` permite exportar el mapa topográfico.

## 6. Relación entre distancia registrada y relieve candidato

Para estimar energía usando `dis`, se reescala la abscisa del perfil vial hasta esa distancia, conservando las alturas y el desnivel de los extremos. Este **perfil proxy reescalado** no se representa como una nueva calle realmente recorrida. No permite conocer colinas adicionales de un desvío que no está en la ruta candidata.

Se exporta por separado `energia_ruta_vial_Wh`, calculada con la longitud completa de la ruta por calles. La comparación entre ambas estimaciones y la razón `dis / distancia_ruta_conectores_m` permiten identificar casos en que el perfil puede no representar bien el viaje. No se fuerza la coincidencia entre longitudes ni se escoge automáticamente la mayor como si fuera la verdad.

## 7. Modelo longitudinal y conversión a Wh

Se implementan las fuerzas indicadas en las diapositivas facilitadas:

\[
F_{rr}=C_{rr}mg\cos\alpha,\quad
F_a=\tfrac12\rho AC_d(v+v_{viento})^2,\quad
F_h=mg\sin\alpha.
\]

Aquí `m` incluye vehículo y conductor. Para la velocidad media constante del escenario, el trabajo de cada segmento es `(F_rr + F_a + F_h) * Delta_s`. Se divide entre 3.600 para pasar de julios a Wh. La longitud tridimensional se calcula como `hypot(Delta_x, Delta_z)`.

Se separan segmentos de trabajo de tracción positivo y segmentos donde la gravedad permite rodar/frenar. **Se recorta el trabajo combinado por segmento, no cada fuerza por separado**: en una bajada la gravedad puede compensar rodadura y aire. Sin regeneración, el trabajo negativo se disipa y no recarga la batería.

La energía cinética de arranques se aproxima mediante `0.5 * m_efectiva * v² * N_arranques`. El escenario central incluye un arranque inicial y 0,5 paradas adicionales por km, como hipótesis de tráfico. No son paradas observadas. La masa efectiva incluye un 5 % rotatorio supuesto. No se inventa una serie temporal de aceleraciones a partir de dos marcas de tiempo.

La energía extraída es la suma del trabajo positivo de tracción y arranques, dividido por `eta_motor * eta_descarga`, más los auxiliares a lo largo de toda la duración, divididos por `eta_descarga`. La energía de reposición eléctrica se calcula dividiendo la energía extraída entre `eta_carga_total`.

La regeneración central es cero, porque no se ha verificado su funcionamiento en este vehículo. El escenario exploratorio del 15 % representa una eficiencia global de recuperación, limitada para no atribuir carga neta a una batería cuyo SOC inicial no conocemos. No se presenta como equipamiento confirmado del Lime.

## 8. Parámetros conocidos y supuestos

`parametros.json` es la única configuración del modelo. Del README se toman 22,5 kg de masa del vehículo y 250 W de potencia nominal. Los valores centrales de conductor de 75 kg, rodadura de 0,015, área de 0,5 m², coeficiente aerodinámico de 0,9, rendimiento motor de 0,8, rendimiento de descarga de 0,95 y auxiliares de 5 W son **hipótesis**, no mediciones del Lime.

Se informa de la superficie etiquetada en OSM, pero no se convierte una etiqueta en un coeficiente de rodadura supuestamente calibrado. El viento central es cero; los escenarios con viento contrario no son meteorología histórica reconstruida.

La velocidad central se obtiene de longitud y duración. Si hubo esperas, la velocidad en movimiento sería mayor, de modo que usar la media puede infravalorar la resistencia aerodinámica. Se estudia también una fracción de movimiento del 85 %.

Los 250 W no se multiplican por toda la duración como si el motor consumiera siempre su potencia nominal. Se calcula potencia requerida por el perfil y se señala la distancia donde supera la referencia nominal; esto puede indicar velocidad no sostenible, otras prestaciones o hipótesis inadecuadas. El pico calculado no incluye un perfil instantáneo de aceleración ni es potencia pico medida.

Las ecuaciones son coherentes con el modelo longitudinal descrito en [Hieu y Lim, 2023](https://www.mdpi.com/2071-1050/15/11/8976), sin trasladar sus parámetros a este vehículo como si fueran datos experimentales propios.

## 9. Separación de los tres ejemplos de batería

| Perfil | Cálculo de energía | Uso en el estudio |
|---|---|---|
| Ejemplo docente: 36 V, 7,8 Ah | 280,8 Wh | Conversión de referencia; no se identifica con la batería Lime |
| README: 15,9 Ah, supuesto de 36 V | 572,4 Wh | Hipótesis explícita de tensión; requiere confirmación |
| Pack docente: 22,8 V, 230 Ah | 5.244 Wh | Pack independiente de 25 kg, no se instala en el Lime del modelo |

Los 5,3 kWh y 212 Wh/kg del pack son cifras redondeadas: 5.300/25 = 212; el producto nominal 22,8 × 230 da 5.244 Wh. Su configuración 74p6s implica 444 celdas, 6 × 3,8 V = 22,8 V y 230/74 ≈ 3,108 Ah por rama/celda implícita. Esto es comprobación aritmética de los datos facilitados, no verificación de una ficha de fabricante.

Las corrientes de 1.500 A durante 3 s, 1.000 A durante 10 s y 225 A continuos, así como el límite de carga y los rangos de temperatura, pertenecen al pack docente. **No se aplican al patinete** ni se usan para deducir su cargador. Tampoco se añade el peso de ese pack a los 22,5 kg del vehículo.

| Dato del pack docente | Valor facilitado |
|---|---|
| Celdas / configuración | CGR18650AF / 74p6s / 444 celdas |
| Tensión mínima / nominal / máxima | 18 / 22,8 / 25,2 V |
| Tensión por celda mínima / nominal / máxima | 3 / 3,8 / 4,2 V |
| Capacidad / energía declarada | 230 Ah / 5,3 kWh |
| Peso / densidad declarada | 25 kg / 212 Wh/kg |
| Descarga continua / 10 s / 3 s | 225 / 1.000 / 1.500 A |
| Carga máxima | 225 A |
| Temperatura de descarga | −20 a 60 °C |
| Temperatura de carga | 0 a 45 °C |
| Temperatura de almacenamiento | −20 a 50 °C |

A tensión nominal constante, esos límites de descarga corresponderían aritméticamente a 5,13 kW continuos, 22,8 kW durante 10 s y 34,2 kW durante 3 s. Las energías ideales de esos dos pulsos serían 63,33 y 28,5 Wh. El cociente 230/225 daría 1,02 h de carga ideal a corriente constante. Ninguno de estos cálculos incluye caída de tensión, curva de carga o límites térmicos, ni es una recomendación de carga para el patinete.

El ejemplo `36 V * 0,26 A` da 9,36 W; una hora consume 9,36 Wh y una batería de 280,8 Wh duraría idealmente 30 h a esa carga constante. No representa 30 h de conducción urbana. Se reproduce en una prueba del modelo.

Los porcentajes de SOC exportados son fracciones equivalentes de esas capacidades, no lecturas ni reconstrucciones del SOC real. Se usa una ventana supuesta del 10–90 % para ilustrar energía utilizable y autonomía equivalente. La columna de corriente a 36 V es una conversión matemática condicionada a esa tensión, no una corriente medida.

## 10. Escenarios e incertidumbre

Cada perfil disponible se evalúa con parámetros centrales, favorables y exigentes. Se varían masa, rodadura, aerodinámica, rendimientos, auxiliares, paradas, viento y fracción de tiempo en movimiento. El rango bajo–alto es un **conjunto de escenarios**, no un intervalo de confianza ni una cota garantizada del consumo real.

La sensibilidad individual utiliza una muestra fija reproducible de hasta 1.000 viajes, indicada en sus resultados. No se atribuye esa muestra al conjunto completo. Las incertidumbres de ruta, terreno de puentes, GPS, detenciones y conductor no desaparecen por obtener un número con decimales.

## 11. Agregados y uso para recarga

Se exportan energía por patinete, patinete/día, fecha, hora de salida, estación de destino y hora de llegada. La intensidad global es `sum(Wh) / sum(km)` de los viajes con estimación, no la media sin ponderar de los cocientes de viajes cortos.

La energía se asigna a la estación de llegada porque allí deberá reponerse, pero una llegada **no significa que se cargue inmediatamente**. `energia_a_reponer_por_hora.csv` describe energía de viajes que llegan, no una curva de potencia del cargador ni un balance fotovoltaico.

Se calculan tiempos ideales a potencias de entrada de 50, 100 y 150 W mediante energía eléctrica/potencia. No incluyen colas, limitación del suministro, curva CC–CV, calentamiento ni reducción de potencia al final de carga. Para obtener demanda eléctrica temporal hay que usar el simulador de estaciones.

Se revisan los huecos entre viajes del mismo identificador y la separación entre destino y siguiente origen. Solo se marca una ventana de continuidad espacial proxy si el intervalo es positivo, el salto no supera 200 m y el siguiente origen está asignado a la misma estación propuesta. Esto no demuestra una estancia cargando. Los saltos grandes no se convierten en recargas o recolocaciones observadas. Cuando la procedencia coincide se exporta además el consumo del subconjunto atendido por el escenario de slots.

## 12. Archivos y reproducibilidad

Desde la raíz del repositorio:

```bash
python -m pip install -r requirements.txt
python G02-P3_code/2_consumo/preparar_fuentes.py
python G02-P3_code/2_consumo/analizar_consumo.py
python -m unittest discover -s G02-P3_code/2_consumo -p 'test_*.py' -v
```

La primera preparación descarga las fuentes; después se reutilizan las copias con procedencia y huellas SHA-256. El cálculo local cachea los perfiles de todos los registros en `resultados/rutas_perfiles.jsonl.gz`. Cambiar parámetros físicos recalcula energía sin volver a consultar rutas externas; cambiar red, DEM o configuración geométrica invalida la firma del caché. `--rehacer-rutas` fuerza su regeneración.

`04_estudio_consumo.ipynb` presenta la metodología, tablas y figuras, y permite inspeccionar cualquier `viaje_id` con `obtener_ruta`. `resultados/viajes_consumo.csv` contiene el análisis individual completo. Los ficheros `consumo_*.csv`, `perfiles_bateria.csv`, `sensibilidad_univariante.csv`, `ventanas_recarga_proxy.csv`, `auditoria_rutas.csv`, `advertencias_calidad.csv` y `resumen.json` documentan el resto de resultados.

El DEM recortado se exporta como matriz comprimida con sus límites geográficos. Las figuras se guardan en `figuras/` y los mapas HTML en `mapas/`, con OpenStreetMap como fondo sin API key. La atribución de OSM/Geofabrik y Mapzen acompaña las fuentes y mapas. Los datos originales y los notebooks anteriores no se modifican.

## 13. Comprobaciones y límites para la siguiente fase

Las pruebas verifican el ejemplo de 9,36 Wh, conversión J/Wh, trabajo de rodadura, recarga, descenso sin consumo negativo, subida y bajada que no se cancelan, conservación del desnivel al reescalar, lectura bilineal/nodata, sentidos únicos, exclusiones y una calle curva más larga que la recta.

Antes de dimensionar fotovoltaica y baterías de estación hay que confirmar parámetros de batería y cargador, modelar SOC individual, limitar potencia de carga y evaluar disponibilidad con los flujos reales. La autonomía nominal de 40 km es un contraste, no una ecuación para obligar al modelo a coincidir mediante factores ocultos.

Los resultados numéricos de la ejecución están en la sección final del notebook y en `resultados/resumen.json`; su cobertura y advertencias deben acompañar siempre a cualquier total de consumo.

<!-- RESULTADOS_ULTIMO_NOTEBOOK -->

## 14. Resultados de la última ejecución del notebook

Esta es una instantánea del escenario guardado en `resultados/resumen.json`,
ejecutado en 2026-12-01T15:52:22.829289+00:00. Los valores son estimados, no medidos eléctricamente.

| Indicador | Valor |
|---|---:|
| Registros originales auditados | 25,186 |
| Identificadores originales auditados | 2,331 |
| Viajes validados por el EDA | 23,552 |
| Viajes validados con perfil disponible | 23,110 |
| Viajes validados sin perfil identificable | 442 |
| Cobertura de viajes / distancia registrada | 98.12 % / 98.34 % |
| Distancia registrada de viajes validados | 48,640.02 km |
| Distancia recta de esos mismos extremos | 29,225.43 km |
| Cociente ponderado registrada / recta | 1.664 |
| Energía central de batería, solo perfiles disponibles | 518.65 kWh |
| Energía eléctrica de reposición, eficiencia supuesta | 576.28 kWh |
| Escenarios favorables / exigentes de batería | 324.67 / 1149.42 kWh |
| Intensidad ponderada central | 10.84 Wh/km |
| Mediana / percentil 95 de energía por viaje modelado | 18.43 / 55.17 Wh |

La cobertura de perfiles significa que se pudo construir una ruta candidata y consultar el DEM,
no que se haya validado la trayectoria real. `consumo_por_calidad.csv` separa los perfiles
con advertencias. La distancia registrada supera la recta en el conjunto, pero muchas rutas
candidatas no coinciden en longitud con el registro: no se corrigen ni se suman automáticamente.
Los recorridos cerrados y las rutas dirigidas no encontradas se conservan en la auditoría sin
imputarles energía cero. El rango de escenarios no es un intervalo estadístico ni garantiza
que el consumo real esté comprendido entre sus extremos.
