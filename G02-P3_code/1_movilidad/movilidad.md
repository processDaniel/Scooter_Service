# Movilidad: dónde poner las estaciones y cuántas

Este documento resume las decisiones tomadas para elegir el número y la posición de las estaciones. Los cálculos están en los notebooks `02_ubicacion_lscp.ipynb` (ubicación) y `03_dimensionamiento_slots_lscp.ipynb` (slots y patinetes); aquí se explica qué se ha hecho y por qué, sin entrar en el código.

## 1. Punto de partida: estaciones por hexágonos

El notebook `02_ubicacion_estaciones.ipynb` (en la rama `daniel-naval`) reparte la ciudad en hexágonos y divide cada uno en hexágonos más pequeños mientras tenga más de 1.000 orígenes y destinos en el mes. Después pone **una estación en cada hexágono con actividad**. Resultado: 179 estaciones.

Problemas de ese método:

- **El número de estaciones no se decide.** Sale de cómo están repartidos los datos: cualquier hexágono de la periferia con unos pocos viajes recibe su estación. 21 de las 179 estaciones tienen menos de una salida al día.
- **No tiene en cuenta cuánto anda el usuario.** El parámetro es de actividad, no de distancia. Solo el 73 % de los orígenes y destinos tiene una estación a menos de 300 m, y solo el 56 % de los viajes tiene las dos estaciones (salida y llegada) a menos de 300 m.
- **No elige entre candidatos.** Todos los hexágonos se convierten en estación; nunca se compara si dos estaciones cercanas podrían ser una sola.

## 2. Nuevo método: cobertura a pie (LSCP)

Es un modelo clásico de localización de instalaciones, el *Location Set Covering Problem*. La pregunta que responde es:

> ¿Cuál es el **menor número de estaciones** para que al menos el **90 %** de los orígenes y destinos tenga una estación a menos de **R metros** a pie?

La distancia que el usuario está dispuesto a andar (R) pasa a ser el parámetro principal, y el número de estaciones es un resultado.

## 3. Decisiones

| Decisión | Valor | Por qué |
|---|---|---|
| Distancia máxima a pie (R) | **300 m** (200 y 400 m como sensibilidad) | 200–300 m es el rango habitual en los estudios de bicicleta compartida |
| Cobertura objetivo | **90 %** de los orígenes y destinos | Cubrir el último 10 % multiplica las estaciones por 2,6 (de 140 a 370) para viajes aislados |
| Demanda | Cada origen y cada destino cuenta 1 | Igual que en el notebook 02, para que la comparación sea justa |
| Candidatos a estación | Un candidato por cada cuadrado de 50 m con actividad, en un punto donde ya se cogió o dejó un patinete | Asegura que la estación está en un sitio accesible (una calle por la que pasaban patinetes) |
| Precisión de la demanda | Orígenes y destinos agrupados en cuadrados de 10 m | Acelera el cálculo; el error es de 7 m como mucho |
| Distancia | En línea recta | Es lo habitual en estos modelos; la distancia real por la calle es algo mayor |
| Cómo se resuelve | Algoritmo voraz: se añade cada vez la estación que cubre más demanda nueva, y al final se quitan las que sobran | Simple, rápido y sin programas externos. No garantiza el óptimo exacto, pero suele quedar muy cerca |
| Viajes a más de R | Se asignan igualmente a su estación más cercana | Así no se pierde ningún viaje y se compara en igualdad con los hexágonos, que también asignan todos |
| Slots y flota | Mismo método y objetivos que el notebook 03: 90 % de servicio global y 75 % por estación, sin redistribución | Para comparar las propuestas con el mismo criterio |

## 4. Resultados

### Cuántas estaciones hacen falta

| Radio | 80 % de la demanda | **90 %** | 95 % | 100 % |
|---|---|---|---|---|
| 200 m | 182 | **269** | 348 | 697 |
| 300 m | 95 | **140** | 178 | 370 |
| 400 m | 58 | **84** | 107 | 231 |

Las primeras estaciones cubren mucha demanda y las últimas muy poca (rendimientos decrecientes). Por eso se fija el objetivo en el 90 % y no en el 100 %.

### Comparación con los hexágonos

| | Hexágonos (02) | LSCP 200 m | **LSCP 300 m** | LSCP 400 m |
|---|---|---|---|---|
| Estaciones | 179 | 269 | **140** | 84 |
| Distancia mediana a la estación | 177 m | 138 m | **212 m** | 275 m |
| 95 % de los accesos, por debajo de | 547 m | 258 m | **373 m** | 490 m |
| Demanda a menos de 300 m | 73 % | 97 % | **90 %** | 59 % |
| Viajes con las dos estaciones a menos de 300 m | 56 % | 94 % | **82 %** | 36 % |
| Estaciones con menos de 1 salida al día | 21 | 18 | **0** | 0 |
| Slots | 2.739 | 3.975 | **2.426** | 1.648 |
| Patinetes | 1.317 | 1.914 | **1.135** | 778 |
| Servicio | 90,1 % | 90,4 % | **90,5 %** | 92,1 % |

## 5. Propuesta elegida: LSCP con R = 300 m

- **Menos estaciones y mejor cobertura:** 140 en lugar de 179, y el 82 % de los viajes con las dos estaciones a menos de 300 m (antes el 56 %).
- **Sin estaciones casi vacías:** todas tienen al menos una salida al día.
- **Menos infraestructura con el mismo servicio:** un 11 % menos de slots y un 14 % menos de patinetes.
- **Lo que empeora:** la distancia mediana sube de 177 a 212 m, porque el método solo exige estar a menos de 300 m, no lo más cerca posible. A cambio, los peores casos mejoran mucho.

R = 200 m da muy buen acceso pero necesita casi el doble de estaciones y un 45 % más de patinetes que los hexágonos. R = 400 m es el más barato, pero deja a más de la mitad de los viajes con alguna estación a más de 300 m.

## 6. Slots y patinetes de la propuesta elegida

La propuesta de 300 m se ha pasado por el notebook 03 completo, con una copia llamada `03_dimensionamiento_slots_lscp.ipynb`. El método y los objetivos son los mismos que con los hexágonos (90 % de servicio global, 75 % por estación, sin redistribución). Así los resultados de hexágonos se conservan y se pueden comparar.

| | Hexágonos | **LSCP 300 m** | Diferencia |
|---|---|---|---|
| Estaciones | 179 | **140** | −22 % |
| Slots | 2.739 | **2.426** | −11 % |
| Patinetes | 1.317 | **1.135** | −14 % |
| Servicio en el piloto | 90,1 % | **90,5 %** | |
| Rechazos por falta de patinete | 1.450 | **1.510** | +4 % |
| Rechazos por falta de slot en destino | 892 | **730** | −18 % |
| Coste relativo (slots + 5 × patinetes) | 9.324 | **8.101** | −13 % |
| Recursos para atender el 100 % de los viajes (coste relativo) | 16.139 | **14.723** | −9 % |
| Servicio en la última semana, con el diseño calibrado con las 3 primeras | 82,6 % | **84,6 %** | |
| Servicio si se repite el mes sin reponer patinetes | 82,2 % | **83,4 %** | |

Qué se saca de aquí:

- **Los números de la comparación rápida del notebook 02_ubicacion_lscp se confirman:** 2.426 slots y 1.135 patinetes.
- **La propuesta LSCP es mejor también en las pruebas de robustez**, aunque por poco: aguanta algo mejor la última semana y la repetición del mes.
- **El problema de fondo sigue igual:** sin redistribución, el servicio cae por debajo del 90 % en cuanto el sistema funciona más de un mes. Hay estaciones que pierden unos 2–3 patinetes al día (por ejemplo E0005, E0020) y otras que los acumulan (E0060, E0030). Cambiar la ubicación de las estaciones no lo arregla; hace falta mover patinetes.
- **Con más demanda (+20 %)** el servicio baja al 86,6 % (85,9 % con hexágonos).
- **Con tiempos de recarga** de 30, 60 y 120 minutos tras cada llegada, el servicio baja a 89,7 %, 88,8 % y 87,5 %. Es casi lo mismo que con hexágonos.
- **Si el patinete cuesta lo mismo que un slot**, el diseño elegido apenas cambia (2.392 slots y 1.159 patinetes). El resultado no depende mucho de ese peso relativo.

### Con redistribución nocturna

En la sección 16 del mismo notebook se repite el dimensionamiento con **redistribución cada noche a las 3:00**. Una furgoneta lleva los patinetes que sobran en cada estación a las que les faltan, hasta devolver cada una a su número inicial. Los objetivos son los mismos (90 % global, 75 % por estación).

| | Sin redistribución | **Redistribución diaria** |
|---|---|---|
| Slots | 2.426 | **934** (−61 %) |
| Patinetes | 1.135 | **499** (−56 %) |
| Servicio en el piloto | 90,5 % | **91,8 %** |
| Servicio en la última semana (diseño calibrado con las 3 primeras) | 84,6 % | **88,7 %** |
| Servicio con demanda +20 % | 86,6 % | **85,4 %** |
| Servicio en el segundo mes seguido | 83,4 % | **91,8 %** |
| Patinetes movidos por noche | 0 | **≈ 110** |
| Horas de trabajo por noche (6 patinetes/h) | 0 | **≈ 18** |

- **Hace falta menos de la mitad de patinetes y slots**, porque cada estación solo tiene que aguantar los desequilibrios de un día y no los de todo el mes.
- **El servicio deja de degradarse con el tiempo:** el segundo mes da lo mismo que el primero.
- **A cambio, el diseño queda más ajustado:** con un 20 % más de viajes el servicio baja algo más que sin redistribución.
- **El coste es el trabajo nocturno:** unas 18 horas cada noche, es decir, 2 o 3 personas con furgoneta. No está incluido en el coste relativo y habrá que valorarlo en la parte económica.
- **Afecta a la carga:** con 499 patinetes, cada uno hace más del doble de viajes al día que con 1.135, así que necesita cargar más a menudo.

### Ingresos perdidos

Además del porcentaje de viajes no atendidos, se mide **qué parte del dinero de todos los viajes se pierde** por no atenderlos (sección 17 del notebook). Cada viaje vale lo que pagó el usuario en el piloto: 1 € por desbloquear más 0,15 € por minuto, IVA incluido. Se supone que el viaje rechazado habría durado lo mismo.

| | Hexágonos | LSCP 300 m | LSCP 300 m con redistribución |
|---|---|---|---|
| Viajes no atendidos | 9,9 % | 9,5 % | **8,2 %** |
| **Ingresos perdidos** | 10,7 % | 10,3 % | **8,6 %** |
| Ingresos perdidos en febrero (IVA incluido) | 6.947 € | 6.631 € | **5.584 €** |
| … por falta de patinete | 4.294 € | 4.544 € | 1.915 € |
| … por falta de slot en destino | 2.653 € | 2.088 € | 3.668 € |
| Precio medio: viaje atendido / no atendido | 2,72 / 2,97 € | 2,72 / 2,96 € | 2,73 / 2,91 € |

Los ingresos de todos los viajes de febrero suman 64.646 €.

- **Se pierde algo más de dinero que de viajes,** porque los viajes rechazados son de media algo más largos.
- **La ordenación de los diseños no cambia:** el mejor sigue siendo LSCP con redistribución, y el peor, hexágonos.
- **Con redistribución cambia el motivo de los rechazos:** faltan patinetes muchas menos veces, pero falta slot en destino más a menudo, porque las estaciones tienen menos slots.
- Los diseños se siguen eligiendo con el objetivo del 90 % de viajes. Si se prefiere, se podría exigir un 90 % de ingresos en su lugar.

### Consumo de energía

El notebook `2_consumo/05_consumo_estaciones_lscp.ipynb` repite el cálculo de consumo del notebook 05 con las estaciones LSCP y los dos escenarios. La fórmula es la misma: 13,5 Wh/km más el efecto del desnivel entre estaciones. El consumo de cada viaje se asigna a su estación de salida.

| | Hexágonos | LSCP sin redistribución | LSCP con redistribución |
|---|---|---|---|
| Viajes atendidos | 21.210 | 21.312 | 21.630 |
| Consumo total (kWh/día) | 21,0 | 21,1 | 21,5 |
| Patinetes | 1.317 | 1.135 | 499 |
| Viajes por patinete y día | 0,6 | 0,7 | 1,6 |
| Consumo por patinete y día | 16 Wh (2,8 % de la batería) | 19 Wh (3,3 % de la batería) | 43 Wh (7,5 % de la batería) |
| Consumo medio por slot y día | 7,6 Wh | 9,5 Wh | 22 Wh |

- **La energía total no depende de la ubicación ni de la redistribución:** son unos 21 kWh al día en los tres casos, porque se atienden casi los mismos viajes.
- **Con redistribución, cada patinete gasta más del doble al día.** Aun así es poco: un patinete medio tardaría unas dos semanas en vaciar la batería.
- **La carga se concentra en menos slots:** con redistribución, cada slot recibe de media 22 Wh al día, frente a 9,5 Wh sin redistribución.

## 7. Limitaciones

- Las distancias son en línea recta, no por la calle, y no se comprueba si en cada punto cabe físicamente una estación (acera, permisos).
- El algoritmo voraz es una aproximación, no el óptimo exacto.
- Se supone que todos los viajes se siguen haciendo aunque la estación quede lejos. En la realidad, parte de los usuarios con estaciones a más de 300 m dejaría de usar el servicio.
- La redistribución se modela de forma sencilla: los patinetes se mueven todos a la vez a las 3:00, sin tener en cuenta rutas ni capacidad de la furgoneta.
- Los datos son de febrero de 2021, un mes con restricciones por la COVID-19.

## 8. Archivos

- `02_ubicacion_lscp.ipynb`: notebook con todo el proceso, las tablas y un mapa.
- `cobertura.py` y `test_cobertura.py`: el método y sus pruebas.
- `results/tables/ubicacion_estaciones_lscp/`: la propuesta de 300 m con el mismo formato que el notebook 02 (`estaciones.csv`, `viajes_estaciones.csv`, `escenario.json`), más las estaciones de cada radio y las tablas de comparación.
- `results/maps/estaciones_lscp.html`: mapa con las tres propuestas LSCP y la de hexágonos. Cada estación LSCP lleva dibujado su círculo de cobertura.
- `03_dimensionamiento_slots_lscp.ipynb`: copia del notebook 03 que lee la propuesta LSCP. Solo cambia la carpeta de entrada, las de salida y el nombre del mapa, y añade al final la comparación con hexágonos (sección 15) el escenario con redistribución nocturna (sección 16) y los ingresos perdidos (sección 17).
- `results/tables/dimensionamiento_slots_lscp/` y `results/figures/dimensionamiento_slots_lscp/`: slots, patinetes, pruebas y comparación (`comparacion_hexagonos.csv`).
- `results/maps/estaciones_slots_lscp.html`: mapa con los slots de cada estación LSCP.
- `2_consumo/05_consumo_estaciones_lscp.ipynb`: consumo por viaje y por estación con la propuesta LSCP, en los dos escenarios. Tablas en `results/tables/consumo_lscp/` y mapas en `results/maps/consumo_estaciones_lscp.html` y `results/maps/consumo_estaciones_lscp_redistribucion.html`.

## 9. Siguientes pasos

1. Pasar la propuesta de 300 m por el notebook 07 (carga), usando las tablas de `results/tables/consumo_lscp/` del escenario que se elija. El 07 y el `carga.py` que usa están en la rama `daniel-naval`.
2. Decidir si se adopta la redistribución diaria, comparando en euros el ahorro en patinetes y slots con el coste del trabajo nocturno. Si se adopta, rehacer el notebook 07 de carga con la flota de 499 patinetes.
3. Opcional: ajustar la posición de cada estación dentro de su zona para acercarla a la demanda, sin perder cobertura.
