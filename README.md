# Planificación y Optimización de Sistemas de Micro-Movilidad Eléctrica

[![Institución](https://img.shields.io/badge/Institución-ETSIT%20--%20UPM-blue.svg)](https://www.etsit.upm.es/)
[![Asignatura](https://img.shields.io/badge/Asignatura-PIDS-orange.svg)](#)
[![Ubicación del Caso](https://img.shields.io/badge/Caso%20de%20Estudio-Roma%2C%20Italia-green.svg)](#)
[![Modelo VMP](https://img.shields.io/badge/VMP-Lime%20Gen%203.0-brightgreen.svg)](#)

Este repositorio contiene el desarrollo técnico, análisis de datos y código de simulación correspondientes al **Proyecto #3** de la asignatura **Proyectos en Ingeniería de Datos y Sistemas (PIDS)** de la Escuela Técnica Superior de Ingenieros de Telecomunicación (ETSIT) de la Universidad Politécnica de Madrid (UPM).

---

## Tabla de Contenidos

1. [Contexto del Problema](#-contexto-del-problema)
2. [Objetivos del Proyecto](#-objetivos-del-proyecto)
3. [Especificaciones Técnicas y Datos](#-especificaciones-técnicas-y-datos)
   - [Datos de Movilidad](#1-datos-de-movilidad)
   - [Especificaciones del VMP (Consumo)](#2-especificaciones-del-vmp-consumo)
   - [Infraestructura y Generación Fotovoltaica](#3-infraestructura-y-generación-fotovoltaica)
4. [Estructura del Repositorio y Entregables](#-estructura-del-repositorio-y-entregables)
5. [Reproducibilidad](#-reproducibilidad)

---

## Contexto del Problema

Una empresa de movilidad sostenible planea desplegar un servicio compartido de **Vehículos de Movilidad Personal (VMP)** eléctricos en la ciudad de **Roma**. Por normativa municipal, los patinetes deben permanecer **anclados a una estación de recarga** siempre que no se encuentren en uso.

Para dimensionar adecuadamente la infraestructura antes del despliegue comercial, la empresa ejecutó una **prueba piloto de aproximadamente un mes**, cediendo gratuitamente una flota finita de patinetes a los usuarios y registrando las variables de movilidad disponibles. El periodo de estudio será el que abarque el CSV; los registros actuales corresponden al **1–28 de febrero de 2021**. El reto consiste en utilizar estos datos reales para analizar los patrones de uso, estimar el consumo energético y dimensionar estaciones de recarga autónomas basadas en energía solar fotovoltaica y almacenamiento en baterías.

Las **ubicaciones y capacidades de las estaciones se propondrán después del análisis de movilidad**. La autonomía se entiende como el funcionamiento del servicio sin intervenciones manuales rutinarias, incluida la recarga manual de patinetes. El análisis deberá evaluar también los desequilibrios de vehículos entre estaciones: cubrir el consumo eléctrico no basta para demostrar la autonomía operativa. Los parámetros que no estén especificados se justificarán mediante fuentes, resultados del análisis e hipótesis explícitas.

---

## Objetivos del Proyecto

El estudio se divide en tres bloques analíticos fundamentales:

### 1. Análisis de Movilidad
* Caracterización de los patrones de desplazamiento urbano, demanda horaria/diaria, rutas frecuentes y tiempos de uso e inactividad de los VMP en la ciudad de Roma.

### 2. Análisis de Consumo Energético
* Cálculo de la energía consumida por cada patinete en cada trayecto individual.
* Análisis agregado del consumo total de la flota.
* Análisis desglosado de consumo por patinete individual y por estación de recarga.

### 3. Dimensionamiento de Estaciones de Recarga y Gestión de la Demanda
* **Perfil de Demanda:** Cálculo de la potencia y energía demandada en cada estación de recarga a lo largo del tiempo (evaluando políticas de recarga, tiempos de espera y disponibilidad de potencia/vehículos).
* **Generación Fotovoltaica:** Dimensionamiento del número de paneles fotovoltaicos necesarios por estación para cubrir la demanda energética de forma autónoma la mayor parte del tiempo.
* **Almacenamiento (Baterías):** Cálculo de la capacidad de las baterías de apoyo requeridas para sincronizar el desfase entre la curva de generación solar (concentrada en las horas centrales del día) y la curva de consumo de los patinetes (distribuida a lo largo de toda la jornada).

---

## Especificaciones Técnicas y Datos

### 1. Datos de Movilidad
Los registros disponibles de la prueba piloto contienen los siguientes campos por trayecto:
* `idS`: identificador del patinete.
* `tsO`: marca de tiempo del origen.
* `tsD`: marca de tiempo del destino.
* `price`: precio del viaje.
* `tt`: tiempo de recorrido.
* `dis`: distancia en metros.
* `vel`: velocidad en km/h.
* `lonO`: longitud del origen.
* `latO`: latitud del origen.
* `lonD`: longitud del destino.
* `latD`: latitud del destino

### 2. Especificaciones del VMP (Consumo)
El modelo de patinete utilizado como referencia para el modelado físico y energético es el **Lime Gen 3.0**:

| Parámetro | Especificación Técnica |
| :--- | :--- |
| **Modelo** | Lime Gen 3.0 (Tracción trasera) |
| **Dimensiones** | $1165 \times 486 \times 1205\text{ mm}$ |
| **Peso del vehículo** | $22.5\text{ kg}$ |
| **Potencia del motor** | $250\text{ W}$ |
| **Velocidad máxima** | $26\text{ km/h}$ |
| **Batería** | 50 celdas / $15.9\text{ Ah}$ |
| **Autonomía nominal** | $40\text{ km}$ |
| **Tamaño de rueda** | $254\text{ mm}$ ($10\text{ pulgadas}$) |
| **Suspensión y freno** | Suspensión delantera / Freno de tambor delantero |

### 3. Infraestructura y Generación Fotovoltaica
Para el cálculo del recurso solar y dimensionamiento de las instalaciones fotovoltaicas en cada estación (inspiradas en estaciones solares urbanas tipo *Solum*), se emplea la herramienta **PVWatts® Calculator** del *National Renewable Energy Laboratory (NREL)*:
* **Parámetros de entrada:** Ubicación geográfica de las estaciones en Roma, potencia DC del sistema ($\text{kW}_{\text{dc}}$), tipo de módulo, tipo de montaje (fijo), pérdidas del sistema (por defecto $\approx 14.08\%$), inclinación (*Tilt*) y acimut (*Azimuth*).
* **Datos de salida:** Series temporales horarias (`pvwatts_hourly`) de irradiancia en el plano del panel, temperatura ambiente/celda y potencia AC generada ($\text{W}$), permitiendo realizar el balance energético horario frente a la demanda de carga de los patinetes.

---

## Estructura del Repositorio y Entregables

La estructura de trabajo conserva las carpetas de código y el nombre de la memoria previstos para la entrega:

```text
├── G02-P3.pdf                 # Memoria técnica final (pendiente de elaborar)
├── G02-P3_code/               # Código reutilizable; se implementará por fases
│   ├── 1_movilidad/
│   │   ├── 02_ubicacion_estaciones.ipynb # Propuesta mediante hexágonos adaptativos
│   │   ├── 03_dimensionamiento_slots.ipynb # Inventario, capacidad, coste y servicio
│   │   ├── hexagonos.py       # Agregación H3, nodos y asignación de estaciones
│   │   ├── slots.py           # Simulación continua y reserva de anclajes en destino
│   │   ├── test_hexagonos.py  # Comprobaciones del algoritmo espacial
│   │   └── test_slots.py      # Conservación de flota, reservas y continuidad temporal
│   ├── 2_consumo/
│   │   ├── 04_estudio_consumo.ipynb # Análisis de distancias, calles, relieve y energía
│   │   ├── ESTUDIO_CONSUMO.md # Explicación completa de métodos, fuentes y límites
│   │   ├── parametros.json   # Parámetros conocidos e hipótesis explícitas
│   │   ├── preparar_fuentes.py # OSM histórico Geofabrik y DEM Mapzen cacheados
│   │   ├── analizar_consumo.py # Pipeline completo por viaje, vehículo y estación
│   │   ├── geografia.py      # Grafo dirigido, rutas y perfiles de elevación
│   │   ├── modelo_fisico.py  # Fuerzas, pérdidas, pendientes y energía
│   │   ├── visualizaciones.py # Figuras y mapas HTML sin API key
│   │   ├── test_consumo.py   # Pruebas físicas, topológicas y del DEM
│   │   ├── fuentes/          # Fuentes comprimidas, atribuciones y procedencia
│   │   ├── resultados/       # Análisis de todos los viajes y perfiles cacheados
│   │   ├── figuras/          # Relieve, distancias, consumo y sensibilidad
│   │   └── mapas/            # Alturas, rutas y consumo por estación
│   └── 3_estaciones/          # Operación, recarga, generación FV y almacenamiento
├── notebooks/
│   └── 01_eda_movilidad.ipynb # EDA: limpieza, demanda, flota y malla hexagonal fija
├── data/
│   ├── raw/                   # Datos originales; no se sobrescriben
│   │   └── rome_u_journeys.csv
│   ├── processed/
│   │   ├── viajes_validos.csv # Exportado por el EDA; conserva el identificador del viaje
│   │   └── viajes_validos.json # Filtros y huellas SHA-256 de procedencia
│   └── external/              # Fuentes externas (OpenStreetMap, PVWatts...) y mapas generados
│       ├── metro_roma.csv     # Estaciones de metro de Roma (líneas A, B/B1 y C; OpenStreetMap)
│       └── mapas/             # Mapas interactivos (HTML) que genera el notebook de EDA
├── results/
│   ├── figures/               # Gráficas de ubicación y dimensionamiento de slots
│   ├── tables/                # Resultados en ubicacion_estaciones/ y dimensionamiento_slots/
│   └── maps/                  # Mapas de hexágonos y estaciones con sus slots
├── requirements.txt           # Dependencias de la fase actual
└── README.md
```

---

## Reproducibilidad

El objetivo es poder regenerar las métricas, tablas y gráficas de la memoria (`G02-P3.pdf`). Están implementados el EDA, la propuesta de estaciones, el dimensionamiento de anclajes e inventario y el estudio de consumo mediante rutas por calles y perfiles de terreno. El suministro fotovoltaico, las baterías de estación y su simulación energética se desarrollarán después.

1. **Clonar el repositorio:**
   ```bash
   git clone <URL_DEL_REPOSITORIO>
   cd <NOMBRE_DEL_REPOSITORIO>
   ```
2. **Preparar el entorno:** Crear y activar un entorno virtual de Python (la carga inicial se ha comprobado con Python 3.13) e instalar las dependencias:
   ```bash
   python -m venv .venv
   . .venv/bin/activate
   python -m pip install -r requirements.txt
   ```
   Para ejecutar el notebook, utilizar un editor o una instalación de Jupyter con un kernel de Python que tenga estas dependencias. Si el editor solicita `ipykernel`, instalarlo en ese entorno.
3. **Preparar los datos:** El CSV original está en `data/raw/rome_u_journeys.csv` y las estaciones de metro en `data/external/metro_roma.csv`. Las futuras exportaciones de PVWatts se guardarán también en `data/external/`. Los archivos originales se conservan sin modificaciones.
4. **Ejecutar el EDA:** Abrir `notebooks/01_eda_movilidad.ipynb` y ejecutar sus celdas en orden. El notebook localiza la raíz del repositorio por sí mismo, así que funciona tanto desde la raíz como desde `notebooks/`. Incluye limpieza, demanda, uso de la flota, mapas y una malla H3 de resolución fija (`HEX_RESOLUCION`). La limpieza exporta los viajes validados y su procedencia a `data/processed/`. Con `GUARDAR_HTML = True`, sus mapas se guardan en `data/external/mapas/`.
5. **Proponer estaciones:** Abrir `G02-P3_code/1_movilidad/02_ubicacion_estaciones.ipynb` y ejecutar en orden. Verifica la procedencia de los viajes del EDA, construye los nodos y genera hexágonos de tamaños variables, una estación candidata por grupo, métricas de acceso, comparación de umbrales y flujos O-D entre estaciones. Funciona también al ejecutarlo desde su propia carpeta. Con `GUARDAR_RESULTADOS = True`, guarda tablas y geometrías en `results/tables/ubicacion_estaciones/`, figuras en `results/figures/ubicacion_estaciones/` y el mapa `results/maps/estaciones_hexagonos_adaptativos.html`.
6. **Dimensionar anclajes e inventario:** Ejecutar `G02-P3_code/1_movilidad/03_dimensionamiento_slots.ipynb`. Consume las estaciones y viajes asignados del notebook 02 y conserva sus coordenadas. Calcula la referencia para atender todos los viajes, compara diseños por coste relativo y servicio, simula el inventario sin reinicios diarios y evalúa validación temporal, indisponibilidad tras las llegadas y pruebas de tensión. Las tablas se guardan en `results/tables/dimensionamiento_slots/` y las figuras en `results/figures/dimensionamiento_slots/`. El mapa final limpio se guarda en `results/maps/estaciones_slots.html`: cada estación muestra sus slots al pasar el cursor o pulsarla y puede buscarse por identificador.
7. **Estudiar el consumo:** Ejecutar `G02-P3_code/2_consumo/04_estudio_consumo.ipynb`. Audita todos los viajes originales, conserva la distancia registrada y la compara con una ruta candidata por calles. Utiliza OSM histórico cercano al piloto y un DEM de Roma para estimar pendientes y energía por viaje/patinete/estación. La explicación completa está en `G02-P3_code/2_consumo/ESTUDIO_CONSUMO.md`; mapas, figuras, fuentes y resultados se guardan en esa misma carpeta. El notebook permite inspeccionar cualquier `viaje_id`.
8. **Desarrollar las fases siguientes:** *Estado de carga individual y potencia de recarga $\rightarrow$ Dimensionamiento FV y baterías*. Revisar capacidades y flota con restricciones energéticas y parámetros confirmados de batería/cargador.

### Consumo, rutas y relieve

`dis` es la distancia registrada en el CSV; no se sustituye por la línea recta ni se suma a la distancia de otra ruta. Sin GPS intermedio no se puede recuperar la trayectoria exacta. La ruta dirigida de OSM sirve como candidata y como proxy del perfil altimétrico; sus discrepancias y cobertura se informan explícitamente. El relieve procede de Mapzen Terrain Tiles, con malla de aproximadamente 30 m. Se señalan las limitaciones en puentes/túneles y en recorridos no identificables.

El modelo incorpora rodadura, aerodinámica, pendientes, arranques equivalentes, auxiliares y pérdidas. Los parámetros no medidos quedan como hipótesis configurables y se evalúan mediante escenarios. Se mantienen separados el ejemplo docente de 280,8 Wh, la hipótesis de batería Lime con tensión no confirmada y el pack docente de 25 kg. Sus corrientes máximas no se trasladan al patinete.

Para preparar las fuentes y generar resultados desde la raíz:

```bash
python G02-P3_code/2_consumo/preparar_fuentes.py
python G02-P3_code/2_consumo/analizar_consumo.py
python -m unittest discover -s G02-P3_code/2_consumo -p 'test_*.py' -v
```

Las fuentes y rutas quedan cacheadas para ejecutar el análisis localmente. Los totales son estimaciones físicas condicionadas a los parámetros y a la cobertura del modelo; la energía agrupada por hora de llegada todavía no es una curva de potencia de carga.

### Dimensionamiento de slots y servicio

El notebook 03 propone una capacidad y un inventario inicial por estación. Antes de autorizar una salida se exige un patinete disponible y se reserva un anclaje de destino; una solicitud rechazada no genera una llegada posterior. No se redistribuyen vehículos ni se reinician inventarios cada día. Los viajes internos pueden reutilizar su propio slot.

`OBJETIVO_SERVICIO_PCT`, `OBJETIVO_LOCAL_PCT` y `MIN_SOLICITUDES_LOCAL` controlan los criterios de selección. `COSTE_SLOT` y `COSTE_PATINETE` son unidades relativas, sin precios de mercado. `MODULO_SLOTS` permite respetar módulos constructivos. La búsqueda compara factores de stock y capacidad y elimina por estación los slots nunca ocupados ni reservados; es una heurística, no un óptimo global.

El diseño principal se ajusta retrospectivamente al piloto. La auditoría temporal calibra otro diseño con los primeros días y evalúa la última semana sin reiniciar su inventario. La repetición del periodo comprueba si persisten desequilibrios. Si falla estas comprobaciones, el resultado no demuestra autonomía sostenida. El escenario base de indisponibilidad tras una llegada es cero minutos; los demás son sensibilidades, no tiempos reales de carga, que deben obtenerse en la fase energética.

Comprobaciones de ubicación e inventario:

```bash
python -m unittest discover -s G02-P3_code/1_movilidad -p 'test_*.py' -v
```

### Configuración de los hexágonos adaptativos

Cada origen y cada destino cuenta como **un nodo de actividad de peso 1**, incluidas sus repeticiones. `NODOS_POR_ESTACION` es el máximo objetivo de nodos acumulados durante el periodo, no el número de patinetes distintos. El valor inicial de 250 nodos es un escenario exploratorio que debe justificarse con el análisis de sensibilidad.

Se subdividen las celdas que superan el umbral; si todos los nodos caben en un solo hijo, se reduce su tamaño para ajustarlo al grupo. `RES_MIN` y `RES_MAX` delimitan los tamaños permitidos. Cada hoja ocupada recibe una estación candidata en el nodo observado más cercano al centroide de su actividad. Se conservan los grupos con menos nodos que el objetivo y se señalan los que aún lo superan al alcanzar el tamaño mínimo; no se exige exactamente el mismo número de nodos en todos los hexágonos.

La antigua cuadrícula utilizaba **250 m de lado, equivalentes a 62.500 m²**. Ahora las áreas se calculan por celda y los mapas adaptativos muestran densidad por km². La jerarquía H3 asegura una asignación lógica única, pero los contornos de resoluciones distintas no encajan geométricamente de forma exacta; el notebook cuantifica los nodos que quedan fuera del contorno nominal. Véase la [documentación de H3](https://h3geo.org/docs/).

Comprobaciones sintéticas del algoritmo, incluyendo grupos de 10 nodos con distinta concentración, conservación de nodos y excesos en coordenadas coincidentes:

```bash
python -m unittest discover -s G02-P3_code/1_movilidad -p 'test_*.py' -v
```

### Primer bloque: exploración y limpieza

El notebook seguirá la secuencia **pregunta → comprobación → resultado → decisión y justificación**:

1. Inventariar columnas, unidades, fechas, viajes y patinetes.
2. Detectar ausentes, errores de conversión y duplicados.
3. Revisar distancias, duraciones, velocidades y coherencia entre `tt`, `dis`, `vel` y las marcas de tiempo.
4. Revisar coordenadas y continuidad temporal y espacial por patinete.
5. Estudiar distribuciones y casos extremos antes de decidir filtros.
6. Documentar cada regla de limpieza y sus efectos sobre el número de viajes, patinetes, distancia y cobertura temporal/espacial.
7. Implementar las reglas justificadas en `G02-P3_code/1_movilidad/` y generar el conjunto validado en `data/processed/` con su informe de auditoría.

Un valor extremo o una discontinuidad espacial se investigarán antes de excluir registros. El CSV contiene viajes y sus extremos, sin rutas GPS completas, estaciones, niveles de batería ni identificadores de usuarios. La concentración de viajes representa uso observado; para estudiar densidad de población residente se necesitaría una fuente externa.

---
