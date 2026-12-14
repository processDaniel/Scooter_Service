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
| Día de diseño | (a) Media. (b) Percentil 95. (c) Máximo | PENDIENTE: se justificará en el paso 5 con los datos de las estaciones | SUPUESTO | (b) |
| Estación de diseño | (a) La del percentil 95 de energía diaria más alto. (b) La que más viajes recibe | Los paneles y las baterías se dimensionan por energía, no por número de viajes, y la estación con más viajes no es la que más energía repone | SUPUESTO | (a). Se identificará en el paso 5 |
| Estaciones con poca demanda | (a) Mantenerlas y revisarlas después. (b) Quitarlas o fijarles un mínimo ahora | Hay 11 estaciones con viajes en menos de 14 de los 28 días. Están en `results/tables/fase3/estaciones_poca_demanda.csv` | Número de viajes y de días: dato observado. Límite de 14 días, la mitad del periodo: SUPUESTO | (a). PENDIENTE decidir cuáles están justificadas |

## Incoherencias por corregir

| Dónde | Qué ocurre | Qué hay que hacer |
| :--- | :--- | :--- |
| `G02-P3_code/2_consumo/05_consumo_estaciones.ipynb`, apartado 5, y su tabla `results/tables/consumo/consumo_estaciones.csv` | Asigna la energía de cada viaje a la estación de **origen**, mientras que la fase 3 la asigna a la de **destino**. Además, solo cuenta los 21.210 viajes atendidos | Agrupar por `estacionD` en lugar de `estacionO` y regenerar la tabla y el mapa. Hasta entonces, no usar sus cifras por estación en la fase 3 |
