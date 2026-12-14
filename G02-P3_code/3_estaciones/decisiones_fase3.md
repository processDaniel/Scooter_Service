# Decisiones de la fase 3: paneles solares y baterías

En la columna «Fuente», **SUPUESTO** indica que el valor o el criterio es nuestro y no viene del enunciado ni de la literatura. **PENDIENTE** indica algo que falta por confirmar o por decidir.

## Energía diaria que repone cada estación

| Decisión | Alternativas | Criterio | Fuente | Qué elegimos |
| :--- | :--- | :--- | :--- | :--- |
| Consumo del patinete en llano | Ninguna: es un valor dado | Usar el dato del modelo que fija el enunciado, Lime Gen 3.0 | Dato del enunciado, p. 6, «Especificaciones de Consumo». El enunciado cita como fuente eixoduro.com/product/lime-s_3_gen | 13,5 Wh/km |
| Corrección por desnivel | (a) Solo consumo en llano. (b) Sumar la energía de subir o bajar entre origen y destino | Se mantiene el cálculo de la fase 2, para usar la misma energía en todo el proyecto | Masa del patinete (22,5 kg): enunciado. Masa del usuario (75 kg) y rendimiento de batería a rueda (0,80): SUPUESTO | (b), columna `consumo_Wh` |
| Demanda que se dimensiona | (a) Toda la observada: los 23.552 viajes válidos de `consumo_viajes.csv`. (b) Solo los 21.210 viajes que atiende la simulación de anclajes, en `consumo_viajes_estaciones.csv` | Quedar del lado de la seguridad. La opción (b) deja fuera 2.342 viajes rechazados por falta de patinete o de anclaje, que son demanda real | SUPUESTO | (a) |
| Viajes incluidos | (a) Los 25.186 viajes originales. (b) Los 23.552 que pasan los filtros del EDA | Los viajes descartados tienen distancias, duraciones o velocidades fuera de los límites del EDA, así que su energía no sería fiable | SUPUESTO (filtros del EDA: al menos 100 m, entre 1 min y 3 h, como máximo 30 km/h) | (b) |
| Estación que repone la energía de un viaje | (a) La de destino. (b) La de origen | El patinete llega a destino con la batería gastada y se queda anclado allí, así que es esa estación la que le devuelve la energía del viaje | Enunciado: los patinetes deben estar anclados a una estación de recarga cuando no se usan. Que se reponga allí toda la energía antes del viaje siguiente es un SUPUESTO | (a) |
| Estación asignada a cada destino | (a) La de su hexágono, como en la fase 1. (b) La más cercana en línea recta | Coherencia: cada estación recibe los mismos viajes con los que se dimensionaron sus patinetes y sus anclajes. La opción (b) reduce la distancia media al destino de 230 m a 204 m, pero cambia la estación en 4.232 viajes (18 %) | SUPUESTO. Los 23.552 viajes tienen hexágono asignado | (a). Se descarta (b) porque la energía y los anclajes de una estación saldrían de viajes distintos |
| Día al que pertenece un viaje | (a) El de llegada. (b) El de salida | La carga empieza cuando el patinete se ancla, es decir, al llegar. Solo afecta a los 11 viajes que cruzan la medianoche | SUPUESTO | (a) |
| Días en los que no llega ningún viaje a una estación | (a) Contarlos con 0 kWh. (b) Dejarlos vacíos y no tenerlos en cuenta | Ese día la estación existe y no tiene nada que reponer: es un 0 real, no un dato que falte. Con (b), la media y el percentil 95 se calcularían solo con los días de actividad y saldrían más altos | Dato observado: los datos del piloto muestran que ese día no llegó ningún viaje | (a) |
| Eficiencia del cargador | (a) No aplicarla todavía. (b) Dividir ya la energía entre la eficiencia | Esta tabla mide la energía que gastan los patinetes. Si se aplicara aquí, la suma no coincidiría con la de los viajes y no se podría hacer la comprobación | El valor de la eficiencia está PENDIENTE de fuente | (a). Cuando se aplique habrá dos columnas separadas: la energía que gasta el patinete y la energía que pide la estación para reponerla |
| Día de diseño | (a) Media de la energía diaria. (b) Percentil 95. (c) Máximo | **Media:** se queda corta unos 12 de los 28 días y deja sin cubrir el 24 % de la energía. **Máximo:** depende de un solo día y, sumando todas las estaciones, pide un 31 % más que el percentil 95 (64,1 frente a 48,9 kWh/día). **Percentil 95:** quedan 2 de los 28 días por encima y el 2,6 % de la energía sin cubrir, si cada día se repone como mucho el p95 y no se guarda energía de un día para otro | El nivel del 95 % es un SUPUESTO. Las cifras son dato observado, con solo 28 días de febrero. La idea de aceptar un déficit se mide en la literatura con la LLP: Egido y Lorenzo (1992), *Solar Energy Materials and Solar Cells*, 26, 51-69 (referencia localizada; PENDIENTE leer el artículo) | (b) |
| Cómo se calcula el percentil con 28 días | (a) Interpolación lineal, la que numpy usa por defecto. (b) Tomar el día observado inmediatamente inferior o superior | El percentil 95 cae entre el 26.º y el 27.º día, ordenados de menor a mayor: p95 = día 26 + 0,65 × (día 27 − día 26). Con pocos días el método influye: en E0005 da 0,886 kWh con el día inferior, 0,994 con la interpolación y 1,052 con el superior | Documentación de `numpy.percentile` (`method="linear"`, método 7 de Hyndman y Fan, 1996). Elegir ese método es un SUPUESTO | (a) |
| Estación de diseño | (a) La del percentil 95 de energía diaria más alto. (b) La que más viajes recibe | Los paneles y las baterías se dimensionan por energía, no por número de viajes, y la estación con más viajes (E0001) no es la que más energía repone | SUPUESTO | (a): E0005, con 0,994 kWh/día |
| Estaciones con poca demanda | (a) Mantenerlas y revisarlas después. (b) Quitarlas o fijarles un mínimo ahora | Hay 11 estaciones con viajes en menos de 14 de los 28 días. Están en `results/tables/fase3/estaciones_poca_demanda.csv` | Número de viajes y de días: dato observado. Límite de 14 días, la mitad del periodo: SUPUESTO | (a). PENDIENTE decidir cuáles están justificadas |

## Fiabilidad del suministro

| Decisión | Alternativas | Criterio | Fuente | Qué elegimos |
| :--- | :--- | :--- | :--- | :--- |
| Definición de la probabilidad de pérdida de carga (LLP) | (a) Por energía: energía no cubierta / energía demandada. (b) Por días: días con algún déficit / días totales | El sistema tiene batería, y en una estación de recarga importa cuánta energía falta. La opción (b) cuenta igual un día al que le falta 1 Wh que un día sin suministro | Elección del grupo. La definición por energía se usa en la literatura de sistemas aislados; PENDIENTE confirmarla en Egido y Lorenzo (1992) | (a). Se descarta (b) |

## Perfil horario de la estación de diseño (E0005)

| Decisión | Alternativas | Criterio | Fuente | Qué elegimos |
| :--- | :--- | :--- | :--- | :--- |
| Potencia de carga de un patinete | (a) Constante. (b) Decreciente al final de la carga | La opción (a) solo necesita datos del enunciado | Batería de 576 Wh y 7 h de carga: dato del enunciado comprobado, p. 6, «Especificaciones de Consumo». Los 82,3 W (576 / 7) son cálculo nuestro. Que sea constante es un SUPUESTO | (a), 82,3 W |
| Cuándo empieza la carga | (a) Al anclarse el patinete. (b) Retrasarla a las horas de sol | Es el caso más sencillo y no necesita un sistema de control. La opción (b) reduciría la energía pedida de noche y se puede estudiar como mejora | SUPUESTO | (a) |
| Hasta cuándo carga | (a) Hasta reponer lo gastado en el viaje, sin salir antes. (b) Permitir que salga a medio cargar | Así cada estación repone toda la energía de sus llegadas y el perfil suma lo mismo que la tabla diaria. En el piloto, 22 de los 341 patinetes con un viaje posterior a su llegada a E0005 (6 %) salieron antes de ese tiempo | SUPUESTO | (a) |
| Paso de tiempo | (a) 15 minutos. (b) 1 hora | Una carga dura 26 minutos de media, así que con pasos de 1 hora no se verían los picos | SUPUESTO | (a) |
| Separación entre día y noche | (a) Salida y puesta del sol de cada día. (b) Un horario fijo | En febrero de 2021 la salida pasa de las 07:22 a las 06:46 y la puesta, de las 17:25 a las 17:59 | Observatorio Naval de EE. UU. (USNO), https://aa.usno.navy.mil/api/rstt/oneday, para 41,90 N 12,50 E. Datos en `data/external/sol_roma_febrero_2021.csv` | (a) |
| Demanda con la que se dimensiona la batería | (a) Los 28 días de febrero seguidos. (b) Solo el día de diseño | La opción (a) incluye las noches con más demanda, como la del 12 de febrero (546 Wh de noche, frente a 117 Wh el día de diseño), y la carga que pasa de un día al siguiente | Elección del grupo | (a) |
| Día real que representa el día de diseño | (a) El de energía más parecida al percentil 95. (b) Un día ficticio escalado al percentil 95 | Se prefiere un día observado. El 20 de febrero pide 1,052 kWh, un 6 % más que el percentil 95 (0,994 kWh). Solo pide de noche el 11 % de su energía, frente al 32 % del mes, así que no sirve para dimensionar la batería | Dato observado. El criterio de elección es un SUPUESTO | (a), 20 de febrero |

## Paneles solares de E0005

Parámetros de PVWatts, leídos en la cabecera de `data/external/pvwatts_hourly.csv`:

| Parámetro | Valor |
| :--- | :--- |
| Lugar de los datos solares | NSRDB, 41,89 N 12,50 E (Roma) |
| Potencia del sistema | 0,4 kW: un panel de 400 W, no hay que multiplicar por 0,4 |
| Tipo de módulo / montaje | Standard / fijo (*open rack*) |
| Inclinación / orientación | 45° / 180° (sur) |
| Pérdidas del sistema | 14,08 % |
| Eficiencia del inversor / relación DC-AC | 96 % / 1,2 |

| Decisión | Alternativas | Criterio | Fuente | Qué elegimos |
| :--- | :--- | :--- | :--- | :--- |
| Panel | Otros paneles comerciales | Elección del grupo | Ficha en `data/external/ficha_panel_400w.md` | Eleksol 400 W monocristalino |
| Producción que se usa | (a) Salida en alterna (AC). (b) Salida en continua (DC) | La AC ya descuenta las pérdidas del sistema y del inversor. La opción (b) exigiría estimar esas pérdidas aparte | PVWatts. Que los cargadores se alimenten en alterna es un SUPUESTO | (a) |
| Reparto de la energía en cada hora | (a) El sol cubre primero la demanda, lo que sobra carga la batería y lo que falta sale de ella. (b) Todo pasa por la batería | Evita las pérdidas de la batería cuando hay sol y permite simular el caso sin batería | SUPUESTO. No se limita la potencia de la batería, porque no tenemos su ficha | (a) |
| Parte útil de la batería (DoD) | Dato del fabricante | La página que cita el enunciado (beeplanetfactory.com/beebatteryhome) da error 404 y no hemos encontrado la ficha | SUPUESTO | 0,9 |
| Eficiencia de la batería | Dato del fabricante | Igual que la anterior. Se aplica una sola vez, al cargar, e incluye la carga y la descarga | SUPUESTO | 0,9 |
| Nivel inicial de la batería | (a) Vacía el primer día del mes. (b) Simular los 7 días anteriores al mes y empezar a contar después. (c) Llena | Con (a), el único fallo de febrero (33 Wh, LLP del 0,23 %) se debía a empezar con la batería vacía. Con (b), la batería llega en un estado realista y la LLP de febrero es 0 %. El resultado es el mismo si la batería está vacía o llena 7 días antes | SUPUESTO: los 7 días previos usan el sol de la semana anterior del año típico y la demanda del 22 al 28 de febrero | (b). Sustituye a (a), que se usó en el paso 7 |
| Eficiencia del cargador del patinete | Dato del fabricante | Sin dato todavía. Con 1 panel y 4 kWh, la LLP no pasa del 0,25 % aunque la eficiencia baje hasta 0,6 | PENDIENTE de fuente. Mientras tanto, SUPUESTO sin pérdidas | 1,0 |
| Número de paneles | (a) 1 panel. (b) 2 paneles | Con (a) se cumple el periodo de estudio: LLP del 0 % en febrero. Se elige (b) para que la estación funcione todo el año, porque el mes crítico es en invierno; cuesta 198 € más por estación. **Resultado del paso 8:** con la demanda de febrero, 1 panel también da una LLP del 0 % en diciembre y en enero. El segundo panel aporta margen: en diciembre, la demanda puede crecer un 61 % sin fallos, frente a un 27 % con 1 panel | Elección del grupo. Precio: ficha del panel. LLP: `09_invierno_y_graficas.py` | (b) |
| Capacidad de la batería | 4, 8 o 12 kWh | Las tres dan la misma LLP. En una prueba aparte, con 1,5 kWh ya salía el mismo resultado en febrero, así que se elige el mínimo del catálogo | Catálogo del enunciado. Elección del grupo | 4 kWh |
| Tipo de módulo en PVWatts | (a) Standard. (b) Premium | En la versión 8, Standard supone un 19 % de eficiencia y pierde un 0,37 % de potencia por cada °C por encima de 25 °C; Premium, un 21 % y un 0,35 %. Nuestro panel tiene un 22,43 %, más cerca de Premium. Es conservador con calor, pero en invierno la diferencia es casi nula, porque las células trabajan a unos 25-28 °C de media | Ayuda de SAM (NREL): https://samrepo.nlr.gov/help/pvwatts.html. Temperatura de las células: cálculo nuestro con el CSV | (a), por ser la opción conservadora |

Limitaciones de la simulación:

- PVWatts usa un año meteorológico típico, no el tiempo real de febrero de 2021. El sol y la demanda de un mismo día no se corresponden.
- Febrero no es el mes con menos sol. Según PVWatts, un panel da 1,277 kWh/día en febrero, 0,918 en diciembre y 0,813 en enero. Con el sol de enero o diciembre, la cuenta sencilla del paso 7 daría 2 paneles. La simulación da 1, porque la batería reparte la energía entre días y la demanda media (0,507 kWh/día) es la mitad que la del día de diseño.
- No conocemos la demanda de diciembre ni de enero: se usa la de febrero de 2021, repitiendo sus 3 primeros días para llegar a 31. Si en esos meses se usaran más los patinetes, la LLP sería mayor: con un 50 % más de demanda y 1 panel, un 6,26 % en diciembre y un 4,39 % en enero; con 2 paneles, 0 %.

## Incoherencias por corregir

| Dónde | Qué ocurre | Qué hay que hacer |
| :--- | :--- | :--- |
| `G02-P3_code/2_consumo/05_consumo_estaciones.ipynb`, apartado 5, y su tabla `results/tables/consumo/consumo_estaciones.csv` | Asigna la energía de cada viaje a la estación de **origen**, mientras que la fase 3 la asigna a la de **destino**. Además, solo cuenta los 21.210 viajes atendidos | Agrupar por `estacionD` en lugar de `estacionO` y regenerar la tabla y el mapa. Hasta entonces, no usar sus cifras por estación en la fase 3 |
