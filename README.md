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

Para dimensionar adecuadamente la infraestructura antes del despliegue comercial, la empresa ejecutó una **prueba piloto de 30 días**, cediendo gratuitamente una flota finita de patinetes a los usuarios y registrando de forma exhaustiva las variables de movilidad y trayectoria. El reto consiste en utilizar estos datos reales para analizar los patrones de uso, estimar el consumo energético y dimensionar estaciones de recarga autónomas basadas en energía solar fotovoltaica y almacenamiento en baterías.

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
Los registros capturados durante los 30 días de la prueba piloto contienen los siguientes campos por trayecto:
* `ID del patinete`: Identificador único del VMP.
* `Origen`: Marca de tiempo (`timestamp`), latitud y longitud de inicio del viaje.
* `Destino`: Marca de tiempo (`timestamp`), latitud y longitud de finalización del viaje.
* `Métricas agregadas`: Distancia total recorrida, duración del trayecto y velocidad.
* `Trayectoria detallada`: Secuencia temporal de marcas de tiempo y coordenadas GPS (latitud/longitud) muestreadas con una resolución de **10 segundos**.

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

De acuerdo con las directrices de entrega del proyecto (donde `ZZ` corresponde al identificador numérico del grupo):

```text
├── GZZ-P3.pdf                 # Memoria técnica concisa con metodología, análisis y resultados
├── GZZ-P3_code/               # Código fuente desarrollado para el procesamiento y simulación
│   ├── movilidad/             # Scripts de limpieza, análisis espacial y patrones de uso
│   ├── consumo/               # Modelos físicos/energéticos y cálculo de consumo por viaje
│   ├── estaciones/            # Simulación de demanda, dimensionamiento FV y baterías
│   └── main.*                 # Punto de entrada principal para reproducir resultados
├── data/                      # Datasets de movilidad (30 días) y perfiles horarios de PVWatts
└── README.md                  # Documentación general del proyecto
```

---

## Reproducibilidad

El código contenido en la carpeta `GZZ-P3_code/` está diseñado para garantizar la **reproducción exacta** de todas las métricas, tablas y gráficas presentadas en la memoria (`GZZ-P3.pdf`):

1. **Clonar el repositorio:**
   ```bash
   git clone <URL_DEL_REPOSITORIO>
   cd <NOMBRE_DEL_REPOSITORIO>
   ```
2. **Preparar los datos:** Asegurarse de que los ficheros de trayectorias de Roma y las exportaciones horarias de *NREL PVWatts* se encuentran en el directorio de datos esperado por los scripts.
3. **Ejecutar el pipeline:** Ejecutar los scripts dentro de `GZZ-P3_code/` siguiendo el orden lógico: *Procesamiento de Movilidad $\rightarrow$ Cálculo de Consumo $\rightarrow$ Simulación y Dimensionamiento de Estaciones*.

---
