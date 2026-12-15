# Consumo: energía de los viajes, estaciones LSCP y batería

Este documento reúne el método, las decisiones, los resultados y las limitaciones de la parte 2 del proyecto. La propuesta de estaciones de referencia es **LSCP con radio de 300 m, cobertura objetivo del 90 % y 140 estaciones**. Se analizan los escenarios sin redistribución y con redistribución diaria a las 3:00.

Los cálculos están en estos cuadernos:

| Cuaderno | Pregunta que responde | Unidad de análisis |
|---|---|---|
| [04_consumo_viajes.ipynb](04_consumo_viajes.ipynb) | ¿Cuánta energía necesita cada viaje del piloto entre sus puntos registrados de origen y destino? | Todos los viajes validados |
| [05_consumo_estaciones_lscp.ipynb](05_consumo_estaciones_lscp.ipynb) | ¿Cuánto consumen los viajes atendidos por las estaciones LSCP y cómo se reparte esa energía? | Viajes atendidos, estaciones y medias sobre la flota dimensionada |
| [06_bateria_patinetes.ipynb](06_bateria_patinetes.ipynb) | ¿Cómo evoluciona la batería sin recarga al acumular los viajes atendidos de cada identificador del piloto? | Secuencias por `idS`, independientes para cada escenario LSCP |

Las cifras de las tablas corresponden a los resultados guardados en los cuadernos para **febrero de 2021, con 28 días de datos**. Se presentan redondeadas; los cálculos conservan su precisión. Las operaciones adicionales que ayudan a interpretar esos resultados se identifican como tales.

## 1. Cómo se conecta esta parte con el proyecto

La parte de movilidad decide dónde están las estaciones, cuántos slots tienen, cuántos patinetes se necesitan inicialmente y qué solicitudes se pueden atender. La parte de consumo toma esas decisiones como entrada y añade la energía que requieren los viajes.

```mermaid
flowchart TD
    V[Viajes validados del piloto] --> N04[04: consumo entre puntos registrados]
    DEM[DEM de TINITALY] --> N04
    DEM --> N05[05 LSCP: consumo entre estaciones]
    V --> N05
    M[03 LSCP: viajes atendidos, estaciones y flota por escenario] --> N05
    N04 -->|Referencia para comparar los mismos viajes| N05
    N05 -->|Tablas de viajes y estaciones de ambos escenarios| N06[06: batería por identificador del piloto]
    N05 --> C[Datos para la fase de carga]
    N06 --> D[Diagnóstico de consumo acumulado sin recarga]
```

El notebook 04 no necesita estaciones: constituye la referencia energética de los puntos observados del piloto. Su carpeta de salida, `results/tables/consumo/`, sigue siendo válida dentro del flujo LSCP. El notebook 05 LSCP vuelve a calcular el desnivel usando las estaciones y consulta la tabla del 04 para comparar los resultados; no copia directamente su consumo por viaje. El 06 utiliza el consumo calculado por el 05 LSCP.

**Consumir energía, mover patinetes y cargar baterías son procesos distintos.** En estos tres cuadernos se estima el consumo y se sigue una batería sin recarga. La redistribución nocturna cambia la disponibilidad espacial y los viajes atendidos, pero no añade energía a las baterías.

## 2. Datos, parámetros y unidades

### 2.1. Viajes del piloto

La fuente común es `data/processed/viajes_validos.csv`, con **23.552 viajes validados**. Entre sus campos están:

| Campo | Significado y uso en consumo |
|---|---|
| `viaje_id` | Identificador del viaje; permite unir distancias, asignaciones y resultados de simulación |
| `idS` | Identificador del patinete observado en el piloto; se usa para agrupar el consumo en el 04 y seguir la batería en el 06 |
| `tsO`, `tsD` | Fechas y horas de salida y llegada |
| `latO`, `lonO` | Coordenadas del origen observado; el 04 obtiene aquí la altura inicial |
| `latD`, `lonD` | Coordenadas del destino observado; el 04 obtiene aquí la altura final |
| `dis` | Distancia recorrida registrada, en metros; se mantiene también al trabajar con estaciones LSCP |

Los datos económicos y las demás variables originales que conserva el 04 no intervienen en la fórmula energética.

### 2.2. Alturas: modelo digital de elevaciones

Los cuadernos 04 y 05 LSCP usan el mismo DEM de **TINITALY, del INGV, con celdas de 10 m**, almacenado en:

```text
data/external/tinitaly_roma.npz
```

El 04 descarga el DEM si falta, para el ámbito definido en su configuración: latitud de 41,80 a 41,965 y longitud de 12,42 a 12,555. Después lo carga y obtiene las alturas mediante interpolación entre las cuatro celdas más cercanas. El 05 LSCP carga el archivo ya preparado.

La diferencia entre ambos cuadernos es dónde se consulta la altura:

- En el **04**, en el origen y el destino registrados de cada viaje.
- En el **05 LSCP**, en las coordenadas de la estación de salida y de la estación de llegada.

En ninguno de los dos casos se reconstruye el perfil de elevación a lo largo de la ruta.

### 2.3. Parámetros del modelo energético

| Parámetro | Valor utilizado | Procedencia o interpretación en los cuadernos |
|---|---|---|
| Consumo base | **13,5 Wh/km** | Especificación del patinete utilizada por el proyecto |
| Masa del patinete | **22,5 kg** | Lime Gen 3.0, según la referencia al README |
| Masa del usuario | **75 kg** | Supuesto de usuario adulto medio |
| Masa conjunta | **97,5 kg** | Suma de patinete y usuario |
| Gravedad, `G` | **9,81 m/s²** | Parámetro de la energía potencial |
| Rendimiento batería–rueda, `RENDIMIENTO` | **0,80** | Supuesto aplicado a la componente vertical |
| Capacidad de carga de batería | **15,9 Ah** | Dato utilizado del Lime Gen 3.0 |
| Celdas en serie | **10** | Supuesto de configuración de la batería |
| Tensión nominal de celda | **3,6 V** | Supuesto para calcular la tensión del conjunto |
| Tensión nominal del conjunto | **36 V** | 10 × 3,6 V |
| Energía nominal de batería | **572,4 Wh** | 36 V × 15,9 Ah |
| Batería inicial en el 06 | **100 %** | Se aplica a cada identificador, de forma independiente en cada escenario |

Las unidades deben mantenerse separadas: **Wh y kWh son energía; W y kW son potencia**. Una energía diaria no determina por sí sola la potencia necesaria para cargar: también hacen falta los horarios y el tiempo disponible.

## 3. Modelo de consumo por viaje

### 3.1. Distancia y desnivel

Para un viaje de distancia registrada `dis`, se calcula:

$$
d_{km} = \frac{\texttt{dis}}{1000}
$$

$$
\Delta h = h_D - h_O
$$

La distancia de la componente base es la recorrida en el piloto. Al asignar estaciones LSCP no se sustituye por la distancia recta entre estaciones ni se calcula una ruta nueva.

### 3.2. Energía en llano

$$
E_{base} = 13{,}5\,d_{km}\quad [\mathrm{Wh}]
$$

Esta componente representa el consumo ordinario del desplazamiento. Los cuadernos consideran que la rodadura, la resistencia del aire y las aceleraciones están incluidas en esos 13,5 Wh/km; no añaden términos separados para cada una.

### 3.3. Energía asociada al desnivel

Se supone una pendiente constante equivalente a lo largo del trayecto. Si $d$ está en metros:

$$
\sin\alpha = \frac{\Delta h}{d}
$$

La fuerza de pendiente, aplicada a la distancia, conduce a la variación de energía potencial $m g\Delta h$. Expresada como energía de batería:

$$
E_{vertical} = \frac{(M_{patinete}+M_{usuario})\,g\,\Delta h}{\eta\,3600}
\quad [\mathrm{Wh}]
$$

El factor 3.600 convierte julios en Wh. Con los parámetros adoptados, cada metro de desnivel equivale aproximadamente a **0,332 Wh** de componente vertical.

El rendimiento del 80 % se aplica a este término vertical. El código no vuelve a dividir por ese rendimiento el consumo base de 13,5 Wh/km.

### 3.4. Consumo final y tratamiento de las bajadas

$$
E_{viaje} = \max\left(E_{base}+E_{vertical},\,0\right)
$$

| Situación | Efecto en el modelo |
|---|---|
| Llegada a mayor altura que la salida | El término vertical es positivo y aumenta el consumo |
| Llegada a menor altura | El término vertical es negativo y reduce el consumo base |
| Origen y destino a igual altura | Solo queda el consumo base |
| La suma resulta negativa | Se fija el consumo final en cero |

No se modela regeneración: el consumo final nunca es negativo y un viaje no aumenta la batería. Una bajada que compense todo el término base se representa con consumo cero.

Como ejemplo calculado con estos parámetros, un trayecto de 2 km y 20 m de ascenso requiere aproximadamente $27+6{,}64=33{,}64$ Wh. Con 20 m de descenso, el mismo modelo da aproximadamente $27-6{,}64=20{,}36$ Wh.

### 3.5. Pendiente informativa

Los cuadernos también calculan:

$$
\text{pendiente (\%)} = 100\tan\left(\arcsin\left(\frac{\Delta h}{d}\right)\right)
$$

En el código, el cociente se limita al intervalo $[-1,1]$ antes de aplicar el arco seno. Esta pendiente se guarda para describir los viajes. La energía vertical se calcula directamente a partir de $\Delta h$.

## 4. Notebook 04: consumo entre los puntos registrados

### 4.1. Objetivo y procedimiento

El [04](04_consumo_viajes.ipynb) estima el consumo de **todos los viajes validados**, antes de filtrar por el servicio de las estaciones:

1. Lee los 23.552 viajes.
2. Descarga el DEM si es necesario y lo carga.
3. Interpola las alturas de los orígenes y destinos observados.
4. Calcula distancia en km, desnivel, pendiente y las tres componentes de consumo.
5. Resume el consumo, muestra su distribución y exporta la tabla.
6. Presenta ejemplos de agregación por patinete y por día.
7. Genera un mapa de los viajes sobre el modelo de alturas.

No aplica el filtro de viajes atendidos del dimensionamiento LSCP. Por eso su energía total no debe compararse directamente con la del 05 como si ambos contaran exactamente los mismos viajes.

### 4.2. Resultados globales

| Indicador | Resultado |
|---|---|
| Viajes analizados | **23.552** |
| Viajes sin consumo calculado por falta de altura | **0** |
| Distancia total | **48.640,02 km** |
| Consumo base, sin desnivel | **656,64 kWh** |
| Consumo final, con desnivel | **660,73 kWh** |
| Consumo medio por viaje | **28,05 Wh** |
| Consumo total dividido entre distancia total | **13,58 Wh/km** |
| Viajes con desnivel positivo | **50,85 %** |
| Viajes cuyo consumo final se fija en cero | **0,41 %** |

La diferencia agregada entre el consumo base y el final es de unos **4,09 kWh**, aproximadamente un **0,62 %**, calculado a partir de los totales mostrados. El efecto neto en el mes es pequeño, aunque en un viaje concreto puede ser relevante.

Las alturas de origen tienen una media de 34,5 m y las de destino de 35,0 m. Los rangos mostrados son 9,3–86,1 m en origen y 9,5–108,6 m en destino.

### 4.3. Variabilidad y agregaciones

El histograma muestra la distribución del consumo por viaje. La tabla permite sumar por cualquier criterio, sin recalcular la energía.

Como ejemplo de agregación por `idS`, el identificador `G5T3` aparece con 29 viajes y unos 943,56 Wh acumulados. Ese resultado corresponde al conjunto completo del 04, no al filtrado por atención de alguno de los escenarios LSCP.

La agregación diaria se hace por la fecha de salida, `tsO`. Los primeros siete días mostrados en el cuaderno son:

| Día de febrero de 2021 | Consumo de todos los viajes validados |
|---|---|
| 1 | 19,04 kWh |
| 2 | 20,26 kWh |
| 3 | 22,18 kWh |
| 4 | 22,42 kWh |
| 5 | 25,25 kWh |
| 6 | 29,84 kWh |
| 7 | 10,85 kWh |

La variación entre días muestra que una media mensual no describe por sí sola los días de mayor demanda energética.

### 4.4. Tabla y mapa generados

La tabla se guarda en:

```text
results/tables/consumo/consumo_viajes.csv
```

Conserva las columnas originales y añade las alturas, la distancia en km, el desnivel, la pendiente y los consumos base, vertical y final.

El mapa se guarda en:

```text
results/maps/consumo_heightmap.html
```

Al pasar el cursor por un punto se resaltan el origen y el destino de su viaje y se muestran el desnivel, la pendiente y el consumo.

## 5. Notebook 05 LSCP: consumo de los viajes atendidos

### 5.1. Escenarios de movilidad utilizados

El [05 LSCP](05_consumo_estaciones_lscp.ipynb) recibe los resultados de `03_dimensionamiento_slots_lscp.ipynb`, situados en `results/tables/dimensionamiento_slots_lscp/`.

| Característica | Sin redistribución | Redistribución diaria |
|---|---|---|
| Clave usada en archivos y código | `sin` | `redistribucion` |
| Estaciones | **140** | **140** |
| Slots | **2.426** | **934** |
| Flota inicial dimensionada | **1.135 patinetes** | **499 patinetes** |
| Política de redistribución | Sin redistribución | Diaria a las 3:00 |
| Archivo de viajes simulados | `viajes_simulados.csv` | `viajes_simulados_redistribucion.csv` |
| Archivo de estaciones dimensionadas | `estaciones_slots.csv` | `estaciones_slots_redistribucion.csv` |

Las ubicaciones y asignaciones de estaciones son las mismas. Cambian los recursos y las solicitudes que se pueden atender. El 05 utiliza esas decisiones; no vuelve a dimensionar slots o flota.

### 5.2. Qué viajes se incluyen

Se parte de los 23.552 viajes simulados y se consulta el estado de cada uno por `viaje_id`. Solo se suman como consumo del escenario los viajes con **`estado == 1`**, es decir, atendidos.

| Conjunto | Viajes |
|---|---|
| Todos los simulados | **23.552** |
| Atendidos sin redistribución | **21.312** |
| Atendidos con redistribución diaria | **21.630** |
| Atendidos en ambos escenarios | **19.891** |

Los viajes atendidos en un escenario no forman necesariamente un subconjunto de los del otro. La intersección permite ver que también cambia la composición de los viajes.

Una solicitud rechazada no aporta consumo de desplazamiento en el escenario. El filtro procede de la simulación de movilidad; el consumo calculado todavía no provoca rechazos por batería insuficiente.

### 5.3. Cálculo entre estaciones

Para cada estación se obtiene la altura del mismo DEM que usa el 04. Después se asignan las alturas de `estacionO` y `estacionD` a cada viaje y se aplica la fórmula de la sección 3.

Las 140 estaciones presentan una altura media de **34,8 m**, con mínimo de **11,6 m** y máximo de **78,1 m**.

El consumo de un viaje concreto es igual en ambos escenarios, porque se mantienen su distancia y sus estaciones de origen y destino. Se calcula una vez y luego se seleccionan los viajes atendidos de cada escenario.

Si `estacionO == estacionD`, el desnivel entre estaciones es cero. El viaje conserva su distancia registrada y su consumo base, aunque el desplazamiento del piloto empezara y terminara en puntos distintos asignados a esa misma estación.

### 5.4. Resultados energéticos por escenario

| Indicador | Sin redistribución | Redistribución diaria |
|---|---|---|
| Viajes atendidos | **21.312** | **21.630** |
| Viajes internos, con la misma estación de salida y llegada | 3.247 | 3.326 |
| Viajes sin consumo calculado por falta de altura | 0 | 0 |
| Distancia total | 43.590,53 km | 44.445,57 km |
| Consumo base | 588,47 kWh | 600,02 kWh |
| Consumo final con desnivel | **590,31 kWh** | **602,64 kWh** |
| Consumo diario medio | **21,08 kWh/día** | **21,52 kWh/día** |
| Consumo medio por viaje | 27,70 Wh | 27,86 Wh |
| Consumo total dividido entre distancia total | 13,54 Wh/km | 13,56 Wh/km |
| Viajes con desnivel positivo | 42,53 % | 42,55 % |
| Viajes con consumo final cero | 0,62 % | 0,61 % |

El consumo total es parecido porque se atiende un volumen parecido de viajes. Con redistribución se atienden algo más de viajes y distancia, y la energía total aumenta ligeramente.

Estos valores representan **energía extraída de las baterías para los desplazamientos**. No incluyen pérdidas de recarga, consumos de la infraestructura ni energía del vehículo de redistribución.

### 5.5. Comparación con el 04 para los mismos viajes

Para aislar el cambio de alturas, el cuaderno compara cada escenario con el resultado del 04 **seleccionando los mismos `viaje_id`**:

| Indicador | Sin redistribución | Redistribución diaria |
|---|---|---|
| Consumo entre puntos registrados, según el 04 | 591,56 kWh | 603,85 kWh |
| Consumo entre estaciones LSCP | 590,31 kWh | 602,64 kWh |
| Media entre puntos registrados | 27,76 Wh/viaje | 27,92 Wh/viaje |
| Media entre estaciones LSCP | 27,70 Wh/viaje | 27,86 Wh/viaje |

La diferencia total es de aproximadamente **un 0,2 %** en cada escenario. Con estos datos, usar alturas de estaciones en lugar de las alturas de los puntos registrados cambia poco el consumo agregado.

Esto no mide la precisión del trayecto real: ambos cálculos siguen usando la distancia del piloto y solo el desnivel neto entre extremos. Tampoco garantiza que la diferencia sea pequeña en cada viaje individual.

### 5.6. Consumo medio sobre la flota dimensionada

El cuaderno divide los viajes y la energía entre los 28 días y la flota inicial de cada escenario:

$$
\text{viajes por vehículo y día} = \frac{N_{atendidos}}{D\,F}
$$

$$
\text{Wh por vehículo y día} = \frac{\sum E_{viaje}}{D\,F}
$$

$$
\text{batería por vehículo y día (\%)} =
100\,\frac{\sum E_{viaje}}{D\,F\,572{,}4}
$$

Aquí $D=28$ y $F$ es la flota dimensionada, no el número de `idS` del piloto.

| Indicador | Sin redistribución | Redistribución diaria |
|---|---|---|
| Flota dimensionada | 1.135 | 499 |
| Viajes por vehículo y día | **0,67** | **1,55** |
| Consumo por vehículo y día | **18,57 Wh** | **43,13 Wh** |
| Energía diaria como porcentaje de una batería nominal | **3,25 %** | **7,54 %** |

La redistribución permite operar con una flota mucho menor, por lo que la energía media diaria por vehículo aumenta a más del doble.

Como interpretación aproximada, repartir el consumo uniformemente y mantenerlo constante daría unos **31 días** para gastar una batería completa sin redistribución y unos **13 días** con redistribución. Son cocientes entre capacidad y consumo medio, no tiempos hasta agotamiento simulados. No consideran reservas mínimas ni desigualdad de utilización y no garantizan la autonomía de cada vehículo.

### 5.7. Agregación por estación

El consumo de cada viaje se atribuye a su **estación de salida**. Es una convención de agregación para localizar la demanda energética asociada a las salidas; el cuaderno no simula que esa energía se haya cargado efectivamente allí.

Para la estación $i$:

$$
E_i = \sum_{v:\,estacionO(v)=i} E_v
$$

$$
\text{Wh/día}_i = \frac{E_i}{D}
$$

$$
\text{Wh/slot·día}_i = \frac{E_i}{D\,S_i}
$$

También se calculan salidas, llegadas, viajes internos, porcentaje de salidas en subida, consumo medio por salida y consumo total dividido entre distancia de las salidas. Las estaciones sin actividad se conservan y los agregados sin observaciones se completan con cero en el código.

Esta atribución a la salida no determina dónde habrá que reponer físicamente la energía tras las llegadas y la redistribución. Esa localización requiere el modelo posterior de operación y carga.

### 5.8. Qué cambia al tener menos slots

Una estación puede tener casi la misma demanda energética y muchos menos anclajes:

| Ejemplo | Slots sin redistribución | Slots con redistribución | Wh/día sin redistribución | Wh/día con redistribución | Wh/slot·día sin redistribución | Wh/slot·día con redistribución |
|---|---|---|---|---|---|---|
| E0001 | 27 | 14 | 590,2 | 577,0 | 21,9 | 41,2 |
| E0002 | 23 | 12 | 403,5 | 394,8 | 17,5 | 32,9 |
| E0009 | 15 | 8 | 358,8 | 366,0 | 23,9 | 45,8 |
| E0015 | 43 | 13 | 341,3 | 364,2 | 7,9 | 28,0 |

Por tanto, el ahorro de slots concentra la energía asociada a cada anclaje. Esto importa para estudiar la carga, aunque estos indicadores diarios no determinan todavía una potencia de cargador.

Hay dos formas distintas de resumir el consumo por slot. Calculadas sobre las tablas de estaciones del 05:

| Forma de promediar | Sin redistribución | Redistribución diaria |
|---|---|---|
| Media de los valores `consumo_Wh_slot_dia` de las 140 estaciones | **9,53 Wh/slot·día** | **21,78 Wh/slot·día** |
| Energía diaria de toda la red dividida entre todos sus slots | **8,69 Wh/slot·día** | **23,04 Wh/slot·día** |

La primera da el mismo peso a cada estación; es la interpretación de los valores aproximados 9,5 y 22 mencionados en el cuaderno. La segunda pondera por el número de slots. No son la misma media porque las estaciones tienen tamaños distintos.

### 5.9. Gráficas y mapas

El 05 muestra un histograma de consumo por viaje atendido sin redistribución, histogramas comparables de consumo diario por estación y por slot, y una gráfica de altura frente a consumo medio por salida para el escenario con redistribución.

Además, genera un mapa por escenario:

```text
results/maps/consumo_estaciones_lscp.html
results/maps/consumo_estaciones_lscp_redistribucion.html
```

En los mapas:

- El tamaño de la estación representa sus slots.
- El color permite consultar consumo diario, consumo por slot, consumo medio por viaje o altura.
- Al pasar el cursor se muestran métricas de la estación y sus flujos de salida o llegada.
- El naranja identifica subida y el azul bajada; el grosor del flujo representa el número de viajes.
- Un clic permite mantener seleccionada una estación.

Los flujos agrupan pares de estaciones. Su consumo medio resume los viajes de ese par; no sustituye al consumo individual de las tablas.

## 6. Notebook 06: batería por identificador del piloto

### 6.1. Capacidad nominal adoptada

El [06](06_bateria_patinetes.ipynb) calcula la energía nominal a partir de la capacidad en Ah y la tensión supuesta:

$$
V = 10\times3{,}6 = 36\ \mathrm{V}
$$

$$
C = V\times Ah = 36\times15{,}9 = \mathbf{572{,}4\ \mathrm{Wh}}
$$

Se supone una configuración de 50 celdas como **10 en serie y 5 en paralelo**. Los 15,9 Ah son la capacidad utilizada para el conjunto; no se vuelven a multiplicar por cinco al calcular los Wh.

La comprobación de orden de magnitud es:

$$
\frac{572{,}4}{13{,}5} = 42{,}4\ \mathrm{km}
$$

El resultado se compara con los 40 km de autonomía nominal citados en el cuaderno. Es una comprobación con el consumo base, no una autonomía garantizada para cualquier ruta o condición.

### 6.2. Entradas y preparación de los viajes

El 06 trabaja exclusivamente con las tablas del 05 LSCP situadas en `results/tables/consumo_lscp/`:

| Escenario | Viajes con consumo | Estaciones para consultar la flota de referencia |
|---|---|---|
| Sin redistribución | `consumo_viajes_estaciones_sin.csv` | `consumo_estaciones_sin.csv` |
| Redistribución diaria | `consumo_viajes_estaciones_redistribucion.csv` | `consumo_estaciones_redistribucion.csv` |

Para cada escenario, comprueba que los archivos existan, que `viaje_id` sea único, que haya identificador `idS`, que el consumo no sea nulo ni negativo y que las estaciones de los viajes pertenezcan a la tabla de estaciones.

Después ordena por **`idS`, `tsO` y `viaje_id`**. El cálculo se realiza por separado para cada identificador y escenario, sin mezclar consumos entre ellos.

### 6.3. Consumo acumulado y batería final

Para el viaje $k$ de un identificador en un escenario:

$$
E_{acumulada,k} = \sum_{j\leq k} E_j
$$

$$
B_k = 100 - 100\,\frac{E_{acumulada,k}}{572{,}4}
\quad [\%]
$$

Las columnas nuevas son:

| Columna | Significado |
|---|---|
| `consumo_acumulado_Wh` | Suma del consumo de los viajes atendidos del identificador hasta el viaje actual, incluido este |
| `bateria_final_pct` | Batería inicial del 100 % menos ese consumo acumulado expresado sobre la capacidad nominal |

No se añade recarga entre viajes, no se reinicia la batería a medianoche y no se repone energía durante la redistribución. Los viajes rechazados por movilidad no aparecen en estas tablas y no suman consumo.

### 6.4. Qué significa una batería negativa

El cálculo continúa aunque se supere una batería completa:

| Batería calculada | Lectura del consumo acumulado |
|---|---|
| 100 % | Aún no se ha restado energía |
| 20 % | Se ha consumido el 80 % de una batería nominal |
| 0 % | Se ha consumido el equivalente a una batería completa |
| −50 % | Se ha consumido el equivalente a 1,5 baterías |
| −100 % | Se ha consumido el equivalente a dos baterías |

Los valores negativos son un **diagnóstico de energía que habría que haber repuesto**. No representan un estado físico posible de la batería ni prueban que el vehículo pudiera completar esos viajes sin recarga.

El umbral del 20 % se usa para contar identificadores en el resumen. No se aplica como regla de bloqueo de salidas ni como disparador de carga.

### 6.5. Resultados guardados

La batería final se toma después del último viaje atendido de cada `idS`, no mediante una simulación adicional del tiempo posterior a ese viaje.

| Indicador | Sin redistribución | Redistribución diaria |
|---|---|---|
| Flota dimensionada LSCP, solo como referencia | **1.135** | **499** |
| Identificadores del piloto con viajes atendidos | **2.287** | **2.299** |
| Viajes atendidos | **21.312** | **21.630** |
| Viajes por identificador del piloto, media mensual | 9,32 | 9,41 |
| Batería final media por identificador | **54,91 %** | **54,20 %** |
| Batería final mínima | **−60,55 %** | **−63,70 %** |
| Identificadores que terminan por debajo del 20 % | **241** | **264** |
| Identificadores que terminan por debajo del 0 % | **80** | **87** |
| Viajes que terminan con batería calculada inferior al 0 % | **1,08 %** | **1,21 %** |

La media queda por encima del 50 %, pero hay secuencias con utilización suficiente para superar una batería completa. La distribución y las secuencias de mayor consumo aportan información que una media global no muestra.

Las diferencias entre escenarios proceden del filtro de viajes atendidos y de los identificadores que aparecen en esos viajes. No miden una recarga causada por la redistribución.

### 6.6. Distinción entre identificadores del piloto y flota dimensionada

Esta distinción es necesaria para interpretar conjuntamente los cuadernos 05 y 06:

| Aspecto | Medias del 05 LSCP | Seguimiento del 06 |
|---|---|---|
| Número de vehículos usado como base | Flota inicial dimensionada: 1.135 o 499 | Identificadores del piloto con viajes atendidos: 2.287 o 2.299 |
| Tratamiento de la identidad | Vehículos intercambiables en el modelo de movilidad | Se conserva el `idS` observado del viaje |
| Operación principal | Dividir el consumo total entre días y flota | Acumular consumo cronológico dentro de cada `idS` |
| Resultado | Utilización y energía medias sobre la flota propuesta | Batería teórica de las secuencias filtradas del piloto |
| Asignación individual de vehículos de la flota LSCP a viajes | No se realiza | No se reconstruye |

La simulación de movilidad no decide qué vehículo concreto realiza cada viaje ni qué identificador se mueve en la redistribución nocturna. Por eso **los 2.287 o 2.299 identificadores del 06 no sustituyen a las flotas de 1.135 o 499 patinetes**.

Tampoco puede interpretarse la batería final media del 06 como el estado final de la flota dimensionada. El 06 no verifica la continuidad espacial de cada identificador bajo la operación LSCP. Para seguir físicamente la batería de esa flota habría que asignar vehículos concretos a salidas, llegadas y movimientos nocturnos.

Esta diferencia de base explica que el 05 muestre más del doble de energía diaria por vehículo con redistribución, mientras que las medias de batería por identificador del 06 resulten parecidas.

### 6.7. Gráficas y exportaciones

El 06 presenta:

- Dos histogramas de batería final, con los mismos intervalos y escalas para comparar escenarios.
- La evolución de los cinco identificadores que más energía acumulan en cada escenario. Los grupos pueden ser distintos.
- Un punto inicial al 100 % antes del primer viaje mostrado y una línea de referencia en el 0 %.

Al ejecutarse, conserva todas las columnas de cada tabla de viajes del 05 y añade `consumo_acumulado_Wh` y `bateria_final_pct`. Exporta una tabla de viajes por escenario y una tabla de resumen, sin sobrescribir las tablas de consumo de entrada.

## 7. Diccionario de las columnas energéticas

### 7.1. Tablas por viaje

| Columna | Unidad o tipo | Contenido |
|---|---|---|
| `viaje_id` | Identificador | Clave de unión entre cuadernos |
| `idS` | Identificador del piloto | Base del seguimiento individual del 06 |
| `tsO`, `tsD` | Fecha y hora | Inicio y final del viaje |
| `estacionO`, `estacionD` | Identificador de estación | Presentes en las tablas LSCP del 05 y del 06 |
| `dis` | m | Distancia original del piloto |
| `altura_origen_m` | m | Altura del punto registrado en el 04 o de la estación de salida en el 05 |
| `altura_destino_m` | m | Altura del punto registrado en el 04 o de la estación de llegada en el 05 |
| `distancia_km` | km | `dis / 1000` |
| `diferencia_altura_m` | m | Altura de destino menos altura de origen |
| `pendiente_pct` | % | Pendiente equivalente entre extremos |
| `consumo_base_Wh` | Wh | Distancia en km multiplicada por 13,5 |
| `consumo_vertical_Wh` | Wh | Componente de desnivel, que puede tener signo negativo |
| `consumo_Wh` | Wh | Suma de base y desnivel, limitada inferiormente a cero |
| `consumo_acumulado_Wh` | Wh | Añadida por el 06; suma por identificador y escenario |
| `bateria_final_pct` | % | Añadida por el 06; nivel teórico sin recarga |

Las marcas internas `atendido_sin` y `atendido_redistribucion` sirven para filtrar los viajes en el 05, pero se excluyen de sus CSV exportados. Cada archivo ya contiene únicamente los viajes atendidos del escenario indicado en su nombre.

### 7.2. Tablas por estación del 05 LSCP

| Columna | Contenido |
|---|---|
| `estacion_id` | Identificador de la estación LSCP |
| `slots` | Capacidad de anclajes del escenario |
| `patinetes_iniciales` | Inventario inicial dimensionado en movilidad |
| `estacion_lat`, `estacion_lon` | Coordenadas de la estación |
| `altura_m` | Altura interpolada del DEM |
| `salidas` | Viajes atendidos que salen de la estación |
| `llegadas` | Viajes atendidos que llegan a la estación |
| `internos` | Viajes atendidos que salen y llegan a esa estación |
| `subida_pct` | Porcentaje de sus salidas con desnivel positivo |
| `consumo_kWh` | Energía mensual de las salidas, en kWh |
| `consumo_Wh_dia` | Energía de las salidas dividida entre 28 días |
| `consumo_Wh_slot_dia` | Energía diaria de las salidas dividida entre slots |
| `consumo_medio_Wh` | Energía total de las salidas dividida entre su número |
| `consumo_Wh_km` | Energía total de las salidas dividida entre su distancia total |

## 8. Archivos de entrada y salida

Todas las rutas siguientes se expresan desde la raíz del repositorio. Los archivos de batería y su resumen se generan al ejecutar el 06; su listado indica el destino configurado, no una comprobación de que ya estén exportados en disco.

### 8.1. Entradas comunes y de movilidad

| Ruta | Uso |
|---|---|
| `data/processed/viajes_validos.csv` | Viajes del 04 y distancias originales del 05 LSCP |
| `data/external/tinitaly_roma.npz` | Alturas para el 04 y el 05 LSCP |
| `results/tables/dimensionamiento_slots_lscp/viajes_simulados.csv` | Atención y asignación de viajes sin redistribución |
| `results/tables/dimensionamiento_slots_lscp/viajes_simulados_redistribucion.csv` | Atención de viajes con redistribución |
| `results/tables/dimensionamiento_slots_lscp/estaciones_slots.csv` | Ubicaciones, slots e inventarios sin redistribución |
| `results/tables/dimensionamiento_slots_lscp/estaciones_slots_redistribucion.csv` | Ubicaciones, slots e inventarios con redistribución |

### 8.2. Salidas del 04

| Ruta | Contenido |
|---|---|
| `results/tables/consumo/consumo_viajes.csv` | Todos los viajes validados con consumo entre puntos registrados; referencia de comparación para el 05 |
| `results/maps/consumo_heightmap.html` | Mapa de viajes y alturas |

### 8.3. Salidas del 05 LSCP

| Ruta | Contenido |
|---|---|
| `results/tables/consumo_lscp/consumo_viajes_estaciones_sin.csv` | Viajes atendidos sin redistribución, con consumo entre estaciones LSCP |
| `results/tables/consumo_lscp/consumo_viajes_estaciones_redistribucion.csv` | Viajes atendidos con redistribución, con consumo entre estaciones LSCP |
| `results/tables/consumo_lscp/consumo_estaciones_sin.csv` | Agregados energéticos y recursos por estación sin redistribución |
| `results/tables/consumo_lscp/consumo_estaciones_redistribucion.csv` | Agregados energéticos y recursos por estación con redistribución |
| `results/tables/consumo_lscp/resumen_escenarios.csv` | Resumen energético comparativo |
| `results/maps/consumo_estaciones_lscp.html` | Mapa sin redistribución |
| `results/maps/consumo_estaciones_lscp_redistribucion.html` | Mapa con redistribución |

### 8.4. Salidas del 06 LSCP

| Ruta | Contenido |
|---|---|
| `results/tables/consumo_lscp/bateria_viajes_estaciones_sin.csv` | Viajes sin redistribución con consumo acumulado y batería por `idS` |
| `results/tables/consumo_lscp/bateria_viajes_estaciones_redistribucion.csv` | Viajes con redistribución con consumo acumulado y batería por `idS` |
| `results/tables/consumo_lscp/resumen_bateria_escenarios.csv` | Resumen comparativo del seguimiento por identificadores del piloto |

## 9. Supuestos y límites de interpretación

| Aspecto | Tratamiento actual | Consecuencia para interpretar resultados |
|---|---|---|
| Perfil de elevación | Solo diferencia de altura entre extremos, con pendiente equivalente constante | No se representan subidas y bajadas intermedias |
| Trayecto tras asignar estaciones | Se conserva la distancia recorrida en el piloto | No se estima una nueva ruta entre estaciones ni su efecto en la distancia |
| Masas y rendimiento | Un único usuario de 75 kg y rendimiento del 80 % | No hay variación entre usuarios ni sensibilidad a estos parámetros en los cuadernos |
| Consumo base | Valor fijo de 13,5 Wh/km | No se ajusta individualmente por velocidad, viento, tráfico o temperatura |
| Bajadas | Reducen el consumo hasta un mínimo de cero | No hay recuperación de energía en batería |
| Batería | Capacidad nominal fija de 572,4 Wh e inicio al 100 % | No se modelan degradación, autodescarga ni capacidad útil variable |
| Recarga | Ausente en estos cálculos | No se calculan tiempos, potencia, pérdidas ni energía tomada de la red |
| Redistribución | Afecta a los viajes atendidos, sin añadir energía | La redistribución no equivale a carga ni reinicia la batería |
| Identidad de los vehículos | El 06 conserva el `idS` del piloto | La batería calculada no corresponde a una asignación física de los vehículos de la flota dimensionada |
| Consumo por estación | Se atribuye a la estación de salida | No es una simulación de las recargas efectivamente realizadas en esa estación |
| Nivel de servicio | Se hereda de movilidad | No se recalculan los viajes atendidos por restricciones de batería |
| Horizonte de datos | Febrero de 2021 | Los resultados describen ese periodo; no son una previsión anual |

Que el desnivel tenga poco efecto en la energía total no demuestra que sea irrelevante en todas las rutas. Del mismo modo, que la utilización media permita varios días entre cargas no demuestra que todos los vehículos dispongan de batería suficiente para todos sus viajes.

## 10. Lectura conjunta y paso a la fase de carga

Los resultados que aporta esta parte son:

1. **Una referencia de consumo de todos los viajes:** el 04 estima 660,73 kWh para los 23.552 viajes usando las alturas de los puntos registrados.
2. **La demanda energética de los viajes atendidos por LSCP:** el 05 estima 590,31 kWh sin redistribución y 602,64 kWh con redistribución, unos 21 kWh diarios en ambos casos.
3. **La distribución espacial de esa demanda:** cada estación tiene agregados de energía, salidas y consumo por slot para estudiar dónde se concentra la actividad.
4. **El efecto de reducir la flota:** con redistribución la media pasa de 18,57 a 43,13 Wh por vehículo y día, aunque la energía total de la red cambie poco.
5. **Un diagnóstico individual sobre el piloto:** el 06 identifica secuencias que necesitarían reposición de energía y muestra por qué la batería media no basta para describir los casos de mayor utilización.

Para pasar a la fase de carga, las tablas de viajes del **05 LSCP** contienen el consumo de cada viaje y sus estaciones y horarios. Se debe seleccionar el escenario que se vaya a estudiar y usar recursos y viajes de ese mismo escenario.

Si se pretende seguir el estado de carga de la flota propuesta, el siguiente modelo tendrá que asignar vehículos a viajes y movimientos nocturnos, restar la energía de cada desplazamiento, añadir la energía recargada y comprobar su disponibilidad. También deberá considerar potencia y rendimiento de carga, horarios de conexión, reserva mínima de batería y suministro energético.

La energía que finalmente pida cada estación dependerá de esa operación. El consumo atribuido a las salidas y la batería por `idS` son entradas y diagnósticos útiles, pero no sustituyen el cálculo de las recargas físicas ni la comprobación conjunta del servicio y la energía.

## 11. Orden de ejecución y actualización

Para reproducir el flujo documentado:

1. Disponer de los viajes validados y de los resultados de [03_dimensionamiento_slots_lscp.ipynb](../1_movilidad/03_dimensionamiento_slots_lscp.ipynb), incluidos ambos escenarios de redistribución.
2. Ejecutar el **04** para preparar el DEM si hace falta y generar el consumo de referencia entre puntos registrados.
3. Ejecutar el **05 LSCP** para calcular consumo entre estaciones, filtrar los viajes atendidos y generar tablas y mapas por escenario.
4. Ejecutar el **06** para generar consumo acumulado, batería y resumen por identificador del piloto en cada escenario.

Si cambian las estaciones, los recursos de movilidad o la política de redistribución, se deben regenerar los resultados LSCP de movilidad y volver a ejecutar el 05 y el 06. Si cambian las distancias, el DEM o los parámetros energéticos, también debe actualizarse el 04 para mantener coherente la comparación.

Los parámetros compartidos, especialmente masas, rendimiento y capacidad nominal, deben mantenerse alineados entre cuadernos. Las cifras de este documento deberán revisarse cuando se regeneren los resultados con otras entradas o supuestos.
