# Fase 3. Diseño, dimensionamiento y decisión de las estaciones de recarga

Esta memoria reúne lo realizado en los notebooks **07–10**: reconstrucción de la demanda eléctrica de las **140 estaciones LSCP**, selección de una política de recarga, dimensionamiento fotovoltaico y de almacenamiento de una estación concreta, y comparación económica de las alternativas. Explica los datos utilizados, las hipótesis, los cálculos, las comprobaciones y el alcance de las conclusiones.

**La decisión del escenario base es alimentar la estación desde la red eléctrica.** La alternativa solar queda dimensionada como **4 paneles Eleksol de 400 W, 1,6 kWp en total, con una BeeBattery Home de 4 kWh nominales —3,2 kWh útiles— y un inversor Ingeteam 1Play 3TL M**. Esta alternativa cubre toda la demanda del caso base y supera el objetivo de autonomía en las pruebas de estrés definidas, pero tiene un coste anual equivalente superior al de la red bajo los precios y condiciones evaluados.

Los resultados corresponden al estudio simulado. Las condiciones de compra, emplazamiento e integración que requieren confirmación real se identifican al final del documento.

## 1. Objetivos, alcance y organización

La fase 3 responde a tres requisitos y añade la decisión económica que permite elegir la solución de suministro:

| Requisito | Trabajo realizado | Notebook principal |
|---|---|---|
| Calcular potencia y energía demandadas a lo largo del tiempo | Simulación de viajes, inventario de vehículos, SOC, recarga y redistribución en todas las estaciones | [07_carga_estaciones.ipynb](07_carga_estaciones.ipynb) |
| Dimensionar los paneles para funcionar de forma autónoma la mayor parte del tiempo | Producción horaria, orientación e inclinación, restricciones del inversor y encaje geométrico | [08_dimensionamiento_fotovoltaico.ipynb](08_dimensionamiento_fotovoltaico.ipynb) |
| Dimensionar el almacenamiento que sincroniza generación y consumo | Balance por minuto, capacidades comerciales, pérdidas, auxiliares y pruebas de autonomía | [09_dimensionamiento_bateria_apoyo.ipynb](09_dimensionamiento_bateria_apoyo.ipynb) |
| Decidir qué alternativa utilizar | Comparación de red, FV y FV con batería; costes anualizados y sensibilidad | [10_decision_estacion_recarga.ipynb](10_decision_estacion_recarga.ipynb) |

El sistema de referencia es **LSCP**. La fase 3 utiliza sus estaciones, anclajes y diseños de flota; los antiguos resultados basados en hexágonos no participan en estos cálculos. Las fases 1 y 2 se conservan sin modificaciones.

La demanda se calcula para la red completa porque los patinetes cambian de estación llevando consigo su batería y su historial de consumo. El diseño detallado de paneles y batería se realiza después para **E0004**, conservada como estación concreta de alta demanda. Su solución solar no se multiplica automáticamente por 140: dimensionar otra ubicación exige utilizar su propia curva de demanda y comprobar su emplazamiento.

El periodo del piloto es **febrero de 2021: 28 días, 672 horas y 40.320 minutos**. La meteorología principal también corresponde a 2021, mientras que los precios eléctricos aportados son de febrero de 2026. Estos precios se utilizan como escenario económico; no se presentan como una factura histórica de 2021.

## 2. Datos de partida y relación con las fases anteriores

| Entrada | Procedencia y uso |
|---|---|
| Solicitudes de viaje y estaciones de origen/destino | [viajes_simulados.csv](../../results/tables/dimensionamiento_slots_lscp/viajes_simulados.csv), generado en movilidad LSCP; aporta identificador y tiempos de salida/llegada |
| Distancia e importe de cada viaje | [viajes_validos.csv](../../data/processed/viajes_validos.csv); unión por `viaje_id` |
| Estaciones, slots y flota inicial | [Sin redistribución](../../results/tables/dimensionamiento_slots_lscp/estaciones_slots.csv) y [con redistribución](../../results/tables/dimensionamiento_slots_lscp/estaciones_slots_redistribucion.csv) |
| Altitud de las estaciones | [consumo_estaciones_sin.csv](../../results/tables/consumo_lscp/consumo_estaciones_sin.csv), procedente de la fase 2 |
| Parámetros de consumo | Modelo de la fase 2: 13,5 Wh/km más corrección por desnivel, capacidad de patinete de 572,4 Wh |
| Costes generales | [costes.json](../../data/processed/costes.json), con recursos y redistribución; base monetaria de 2025 |
| Precio horario de electricidad | [precio_electricidad_italia_feb2026.csv](../../data/external/precio_electricidad_italia_feb2026.csv), conservado intacto |
| Recurso solar y temperatura | Cuatro series PVGIS ERA5 de 2021 y cuatro referencias climáticas PVWatts |
| Equipos y referencias técnicas | [equipos.json](../../data/external/fase3/equipos.json) y [fuentes.json](../../data/external/fase3/fuentes.json) |

Se reevalúan **las 23.552 solicitudes**, incluidas las que habían sido rechazadas en movilidad. Limitarse a los viajes previamente atendidos ocultaría cambios de servicio introducidos por las restricciones de batería.

Cada vehículo de la flota dimensionada recibe una identidad simulada. El identificador original `idS` del piloto se conserva como dato de procedencia, pero no se utiliza para imponer a la nueva flota una trayectoria de batería incompatible con sus viajes y redistribuciones.

## 3. Notebook 07: modelo de movilidad, batería y recarga

### 3.1. Energía consumida por viaje

Se conserva la formulación de consumo de la fase 2:

$$
E_{viaje}=\max\left(0,\;13,5\,d_{km}+\frac{97,5\cdot9,81\cdot\Delta h}{0,8\cdot3600}\right)\quad[Wh]
$$

La distancia se convierte a kilómetros y el desnivel es la altitud de destino menos la de origen. Se mantienen los parámetros heredados: masa equivalente de 97,5 kg y rendimiento de 0,8 para la corrección por desnivel. El límite inferior cero impide interpretar un descenso como una recarga neta del patinete.

El estado de carga se obtiene de la energía almacenada:

$$
SOC=100\,\frac{E_{bateria}}{572,4}
$$

La capacidad de 572,4 Wh sigue siendo un supuesto del proyecto. No se convierte en un dato verificado de todos los modelos del piloto por incorporarla a esta fase.

### 3.2. Condiciones para autorizar un viaje

Para atender una solicitud deben cumplirse simultáneamente estas condiciones:

1. Hay un patinete físicamente disponible en el origen.
2. El vehículo no está bloqueado por una carga urgente y tiene al menos el 20 % de SOC.
3. Dispone de energía suficiente para realizar el viaje y llegar con una reserva mínima del 5 %.
4. Existe un anclaje reservable en la estación de destino, contando vehículos aparcados y reservas de viajes en curso.

Entre los vehículos aptos se escoge el de mayor energía. Un rechazo no genera una llegada posterior. Los vehículos en ruta no pueden cargar ni redistribuirse, y su anclaje de destino permanece reservado.

Los eventos se procesan en su instante exacto. Si coinciden temporalmente, se mantiene el orden de movilidad: redistribución, llegadas y salidas. El controlador de carga se actualiza al menos cada minuto e integra por separado las fracciones anteriores y posteriores a cada evento. Así se evita conceder un minuto entero de carga a un vehículo que acaba de llegar o ya ha salido.

El consumo del viaje se conoce retrospectivamente en esta simulación. Una aplicación real necesitaría una estimación previa del trayecto o una política equivalente de reserva.

### 3.3. Cargador y reglas de control

| Parámetro | Valor utilizado y significado |
|---|---|
| Salida máxima del cargador | 42 V × 2 A = **84 W hacia la batería**, referencia eléctrica Modiary |
| Rendimiento de carga | **90 %**, hipótesis del modelo |
| Entrada máxima por canal | 84/0,90 = **93,33 W** |
| Consumo de control de estación | **2 W continuos**, hipótesis |
| SOC inicial de la simulación | 90 %, seguido del calentamiento descrito más adelante |
| Inicio de carga urgente | Por debajo del 20 % |
| Final de carga urgente | 30 %; permite liberar el vehículo también fuera de la franja normal |
| Prioridad entre vehículos que esperan carga | Menor energía almacenada |
| Interrupción por alquiler | La carga normal puede interrumpirse; la urgente bloquea hasta su umbral de salida |

La referencia Modiary documenta la salida eléctrica, pero no proporciona una curva de eficiencia del cargador concreto integrado en una estación Lime. Por ello, el rendimiento del 90 % es una hipótesis y no una especificación del fabricante. Tampoco se utiliza la corriente máxima de entrada de la etiqueta como consumo constante.

Se aproxima el comportamiento CC–CV: potencia máxima hasta el 80 % SOC y descenso lineal hasta la mitad de la potencia nominal al 100 %. A un objetivo del 90 %, el tramo final ya carga con potencia reducida. Esta rampa sirve para evitar una carga ideal a potencia constante hasta el límite; no representa una curva experimental publicada.

Se supone que todos los anclajes disponen de conexión y que la distribución eléctrica conmuta automáticamente los canales disponibles. **Un canal de carga simultánea no equivale a un único conector físico.** Con doce anclajes, por ejemplo, puede haber conexión en todos ellos y alimentar un solo patinete en cada instante. El conector, la conmutación y el acceso al SOC son requisitos de integración pendientes de validación física.

### 3.4. Políticas y franjas comparadas

| Política | Activa la carga normal por debajo de | Objetivo de carga |
|---|---:|---:|
| Reposición al 90 % | 90 % | 90 % |
| Banda 20–80 | 20 % | 80 % |
| Banda 30–90 | 30 % | 90 % |
| Banda 50–80 | 50 % | 80 % |
| Banda 50–90 | 50 % | 90 % |

| Franja | Horario local de Roma permitido para carga normal |
|---|---|
| Noche | 23:00–07:00 |
| Solar | 09:00–16:00 |
| Mixta | Unión de noche y solar |

La carga urgente permanece disponible fuera de estas franjas. Una sesión normal que se activa bajo su umbral continúa hasta el objetivo dentro de las condiciones de operación: superar el 50 % durante una carga 50–90 no obliga a detenerla. Esto evita pequeños ciclos de activación/desactivación en torno al umbral.

El cruce inicial de **dos diseños de movilidad × cinco políticas × tres franjas produce 30 casos**, evaluados con dos canales simultáneos por estación. Se exige al menos **90 % de servicio global** y **75 % de servicio local** en estaciones con veinte o más solicitudes.

El criterio operativo suma costes de flota, slots y estaciones, redistribución, ingresos perdidos de solicitudes rechazadas y electricidad. Los ingresos del piloto se expresan sin el IVA supuesto del 22 % utilizado en movilidad. Es un criterio de comparación entre diseños y políticas, no un presupuesto completo de explotación empresarial.

### 3.5. Redistribución, calentamiento y número de canales

La redistribución es diaria a las **03:00**, conserva la identidad y energía de cada patinete y excluye vehículos en ruta o en carga urgente. Puede interrumpir una carga normal. Se contabilizan los movimientos, pero no se calcula la energía ni una ruta detallada de la furgoneta; el traslado es instantáneo en el modelo.

Para evitar que una política parezca eficiente por consumir la energía inicial de una flota al 90 %, se repite febrero tres veces: **56 días de calentamiento y 28 días de evaluación**, sin reiniciar vehículos ni baterías. Se vuelven a comparar las políticas factibles de la movilidad seleccionada y se publica la variación de energía almacenada. El criterio económico incorpora un ajuste por esa variación.

Este procedimiento comprueba continuidad y reduce el efecto de la inicialización, pero no demuestra que cada patinete haya alcanzado un ciclo periódico individual. Tampoco convierte las repeticiones en demanda futura observada.

Se comprueba si **un canal simultáneo** mantiene al menos los mismos viajes y no aumenta los rechazos por batería respecto a dos. Para la política elegida también se comparan uno, dos y cuatro canales:

| Canales por estación | Viajes atendidos | Rechazos por batería | Pico simultáneo de toda la red |
|---:|---:|---:|---:|
| 1 | 21.631 | 0 | 8,665 kW |
| 2 | 21.631 | 0 | 9,987 kW |
| 4 | 21.631 | 0 | 11,480 kW |

**Se adopta un canal:** aumentar la simultaneidad no mejora el servicio en el periodo evaluado y eleva el pico de potencia. Los picos de la tabla son del sistema completo, no de una sola estación.

### 3.6. Auditoría y resultado operativo de toda la red

Antes de aplicar restricciones energéticas se elimina el consumo y se comprueba que el simulador reproduce el resultado de **cada solicitud** de `slots.py`:

| Diseño auditado | Solicitudes | Atendidas | Coincidencia de resultados |
|---|---:|---:|---:|
| Sin redistribución | 23.552 | 21.312 | 100 % |
| Con redistribución | 23.552 | 21.630 | 100 % |

La política de referencia después del calentamiento es **redistribución + banda 50–90 + franja nocturna + un canal simultáneo por estación**. Sus resultados son:

| Indicador de la red LSCP | Resultado del periodo de evaluación |
|---|---:|
| Estaciones / patinetes / slots | **140 / 499 / 934** |
| Solicitudes atendidas | **21.631 de 23.552** |
| Servicio global | **91,844 %** |
| Mínimo local en estaciones con ≥20 solicitudes | **78,571 %** |
| Rechazos por batería | **0** |
| Rechazos por falta de patinete | 657 |
| Rechazos por falta de slot en destino | 1.264 |
| Electricidad de recarga y control de toda la red | **859,775 kWh** |
| Energía consumida por los viajes atendidos | **602,667 kWh** |
| Variación de energía almacenada en la flota | +1,787 kWh |
| Movimientos de redistribución | 3.075 |

Los 21.630 viajes de la auditoría y los 21.631 de la evaluación corresponden a ejecuciones distintas: la primera reproduce movilidad sin restricciones de batería; la segunda incorpora identidad, reglas energéticas y calentamiento. La comprobación de equivalencia se realiza dentro de la auditoría, no entre esas dos ejecuciones diferentes.

En los viajes atendidos, el SOC medio de salida es **71,79 %** y el de llegada **66,92 %**. El mínimo observado de llegada es **11,37 %**, superior a la reserva exigida del 5 %. La política sostiene el servicio sin mantener todos los vehículos al 100 %. Las bandas se comparan por funcionamiento y coste; no se cuantifica un ahorro de envejecimiento de la batería del patinete por evitar ese 100 %.

## 4. Demanda de la estación concreta E0004

| Característica | Valor |
|---|---|
| Ubicación | Latitud 41,901270; longitud 12,501187 |
| Anclajes | **12 slots** |
| Inventario inicial del diseño de movilidad | **8 patinetes** |
| Canales simultáneos adoptados | **1** |
| Solicitudes de origen del periodo | 425 |
| Servicio local en la política nocturna | 91,529 % |
| Papel en el estudio | Caso de alta demanda conservado para el diseño detallado |

Los ocho vehículos iniciales no constituyen una flota aislada permanente de E0004: entran y salen otros por viajes y redistribución. Se registran **71 vehículos diferentes con algún tramo de carga** en esta estación durante la evaluación.

### 4.1. Curvas y magnitudes calculadas

| Franja evaluada | Energía de recarga y control | Media diaria | Potencia media del periodo | Máxima potencia media de un minuto |
|---|---:|---:|---:|---:|
| Noche | **13,803 kWh** | 0,493 kWh/día | 20,540 W | 95,333 W |
| Solar | **13,413 kWh** | 0,479 kWh/día | 19,960 W | 95,333 W |
| Mixta | **18,348 kWh** | 0,655 kWh/día | 27,303 W | 95,333 W |

La potencia máxima de referencia combina 93,33 W de entrada al cargador y 2 W de control. La potencia media es menor porque el canal no trabaja constantemente. La energía diaria máxima nocturna es **0,795 kWh**.

Las franjas se simulan sobre la red completa y modifican dónde y cuándo se recarga cada vehículo. Por eso las energías locales no tienen por qué coincidir, aunque el número global de viajes atendidos sea igual. Para escoger una franja se consideran también los efectos sobre las otras estaciones.

Para una serie de potencia media por minuto:

$$
E_{periodo}[kWh]=\frac{\sum_t P(t)[W]}{60\cdot1000}
$$

Se exportan **40.320 valores por franja para E0004** y **672 valores horarios para cada una de las 140 estaciones**. El CSV por minuto contiene W; los CSV horarios contienen Wh de cada hora. El pico instantáneo y la potencia media de un intervalo son magnitudes diferentes, aunque coincidan cuando un canal permanece a máxima carga durante todo ese intervalo.

### 4.2. Registro de SOC durante la recarga

[tramos_carga_SOC_estacion.csv](../../results/tables/fase3_lscp/07_demanda/tramos_carga_SOC_estacion.csv) contiene **8.563 intervalos de control** con estación, vehículo, inicio, fin, SOC inicial/final y energía de entrada y almacenada. La instrumentación reproduce la curva horaria utilizada para dimensionar el suministro.

En la política elegida se obtienen **12,459 kWh de entrada a los cargadores** y **11,213 kWh hacia las baterías**. Los 2 W de control añaden **1,344 kWh** en 28 días, hasta completar los 13,803 kWh de demanda de la estación.

Los SOC al inicio de cada tramo van desde aproximadamente el 35,84 % hasta valores cercanos al objetivo, y el SOC final no supera el 90 %. Un tramo que comienza sobre el 50 % puede pertenecer a una sesión ya activada anteriormente; los intervalos no deben contarse como 8.563 sesiones independientes.

![Curvas temporales de demanda y estado de carga](../../results/figures/fase3_lscp/01_demanda.png)

## 5. Notebook 08: dimensionamiento fotovoltaico

### 5.1. Panel de referencia y datos contradictorios

Se utiliza la placa **Eleksol PSFM-ELEK400BLACK**, monocristalina Full Black:

| Parámetro | Referencia utilizada |
|---|---|
| Potencia nominal STC | **400 W**, tolerancia 0 a +5 W |
| Células / eficiencia declarada | 108 / 22,43 % |
| Dimensiones | 1,708 × 1,044 × 0,030 m |
| Superficie de un módulo | **1,783152 m²** |
| Peso por módulo | 18 kg |
| Tensión máxima de sistema declarada | 1.000 V DC; el conjunto queda sujeto además al límite del inversor |
| Garantía de potencia aportada | 25 años, al menos 80 % al final |
| Precio aportado por el usuario | **198 € con IVA**, consulta del 14/12/2026 |

La documentación presenta dos juegos eléctricos: 36,10 V × 11,09 A y 33,4 V × 11,68 A. El segundo producto equivale a **390,112 W**, frente a los 400 W nominales. Se conserva la discrepancia y se trabaja con una envolvente: Vmp mínimo de 33,4 V, Vmp máximo de 36,10 V, Voc máximo de 42,10 V, Imp máximo de 11,68 A e Isc máximo de 12,87 A. El efecto de reducir la producción por 390,112/400 se ensaya posteriormente.

### 5.2. Producción solar y alineamiento temporal

La fuente principal es **PVGIS 5.3, ERA5, año 2021**, consultada en las coordenadas de E0004. Se conservan cuatro series de **8.760 horas**, para 1 kWp, inclinaciones de 15°, 30°, 45° y 60°, orientación sur, montaje fijo libre y pérdidas agregadas del 14 %. Es producción modelada para el año del piloto, no medida sobre una marquesina instalada.

La producción de un panel y de un conjunto de N módulos es:

$$
P_{panel}(t)=0,4\,P_{1\,kWp}(t),\qquad P_{FV}(t)=N\,P_{panel}(t)
$$

La salida solar ya incorpora las pérdidas agregadas de la fuente. No se vuelve a descontar el 14 % ni se multiplica de nuevo por la eficiencia del módulo. El despacho utiliza un balance equivalente en AC; no reproduce un esquema eléctrico DC detallado ni una curva de eficiencia medida a cargas muy bajas.

Las etiquetas ERA5 en `:30 UTC` se asignan al intervalo que contiene su centro y se convierten a `Europe/Rome`. En el balance por minuto se mantiene uniforme la potencia dentro de cada hora; no se reconstruye la nubosidad subhoraria. La extensión anual conserva la zona horaria para respetar los cambios de hora.

PVWatts International, Roma-Ciampino, se conserva como contraste climático independiente:

| Inclinación | PVGIS ERA5 febrero de 2021, kWh/panel | PVWatts de referencia, kWh/panel |
|---:|---:|---:|
| 15° | 33,185 | 18,730 |
| 30° | 38,917 | 20,224 |
| 45° | 42,291 | 20,507 |
| **60°** | **43,207** | **19,725** |

Se elige **60° y azimut geográfico 180° —sur—** por su producción de febrero entre las inclinaciones admisibles. La elección responde al periodo estudiado; no afirma que sea la mejor inclinación anual para cualquier objetivo. La diferencia entre fuentes se mantiene visible y forma parte de las pruebas de sensibilidad.

### 5.3. Un panel por energía mensual no resuelve el diseño

Dividir los 13,803 kWh nocturnos entre 43,207 kWh/panel daría **un panel** como mínimo entero por balance mensual de recarga y control. Ese cociente no comprueba coincidencia temporal, auxiliares del suministro, almacenamiento ni compatibilidad eléctrica.

El inversor de referencia es **Ingeteam INGECON SUN STORAGE 1Play 3TL M**, en la revisión documentada con:

| Característica | Valor |
|---|---:|
| Potencia AC nominal | 3 kW |
| Rango de batería | 40–460 V |
| Corriente máxima de batería | 66 A |
| Rango MPPT | **80–480 V** |
| Tensión FV máxima | **550 V** |
| Corriente máxima de entrada FV | 13,5 A por MPPT |
| Límite Isc | 18 A por MPPT |
| Standby publicado | <10 W |

Se utiliza esta revisión de 80 V mínimos, sin combinarla con versiones cuyo mínimo MPPT es 125 V. La lista de baterías aprobadas incluye BeeBattery Home 4/8/12 con las versiones de equipo y firmware indicadas en la referencia.

Se estudian enteros de **cero a seis paneles**. Cada alternativa FV forma una sola serie, de modo que se suman tensiones y no corrientes. Para la envolvente térmica de celda de −10 a 70 °C se calcula:

$$
V_{MPP,caliente}=N\cdot33,4\,[1-0,005(70-25)]
$$

$$
V_{OC,frio}=N\cdot42,1\,[1+0,0038(25-(-10))]
$$

El coeficiente Voc de −0,38 %/K utiliza el extremo documentado. Como no se publica beta Vmp, el −0,5 %/K empleado para Vmp es una hipótesis conservadora explícita.

**Tres paneles dan 77,655 V en caliente, por debajo de los 80 V exigidos; cuatro dan 103,54 V.** El conjunto elegido de **4 módulos en serie y una rama** cumple las comprobaciones modeladas:

| Comprobación | Resultado | Límite de referencia |
|---|---:|---:|
| Vmp en caliente | 103,540 V | ≥80 V |
| Vmp STC superior de la envolvente | 144,400 V | ≤480 V |
| Voc en frío | 190,797 V | <550 V |
| Imp de la envolvente | 11,680 A | ≤13,5 A |
| Isc en caliente | 13,102 A | ≤18 A |

### 5.4. Superficie y disposición de la marquesina

La superficie útil supuesta es el 70 % de la huella `2 + 1,12 × slots`: para doce slots, **10,808 m²**. El plano paramétrico adopta una marquesina de **4 × 2,7 m**, borde inferior a 2,4 m, altura máxima de 4,5 m y separación de 0,02 m entre módulos.

Se ensayan disposiciones verticales y horizontales. La solución elegida es de módulos horizontales, coplanarios, en **dos filas por dos columnas**:

| Magnitud | Resultado |
|---|---:|
| Potencia instalada | **1,6 kWp** |
| Superficie real de módulos | **7,133 m²** |
| Peso de módulos | **72 kg** |
| Anchura del conjunto | 3,436 m |
| Fondo proyectado horizontal a 60° | 1,054 m |
| Altura del borde superior | 4,226 m |

Con las restricciones eléctricas y geométricas adoptadas, **cuatro es el único número positivo admisible de los evaluados**. La alternativa cero paneles corresponde a red. Cinco y seis no superan el encaje conjunto del modelo. El resultado depende del inversor y de la geometría elegidos: no significa que toda estación solar deba llevar cuatro módulos.

El encaje es una comprobación paramétrica; faltan medidas de campo, sombras urbanas, pasillos, estructura y cargas mecánicas. El horizonte topográfico de PVGIS no sustituye al análisis de edificios cercanos. La batería se sitúa en suelo y protegida, no en la cubierta.

### 5.5. Qué ocurre sin batería de apoyo

Con cuatro paneles se producen **172,828 kWh** en febrero, pero la energía mensual excedente no cubre automáticamente el consumo nocturno:

| Franja, con 4 paneles y sin batería | Autonomía energética | Minutos sin importación de red |
|---|---:|---:|
| Noche | **15,957 %** | 40,030 % |
| Solar | **74,565 %** | 39,015 % |
| Mixta | **30,373 %** | 39,921 % |

Se incluyen aquí los **10 W de consumo propio modelado del inversor**. Ninguna franja alcanza simultáneamente el 95 % exigido en ambos indicadores. La franja solar aprovecha más producción directamente, pero siguen existiendo consumo de control, ausencia de producción y periodos de irradiación insuficiente. Esto justifica estudiar almacenamiento temporal.

![Producción por inclinación y geometría paramétrica](../../results/figures/fase3_lscp/02_solar_y_geometria.png)

## 6. Notebook 09: batería de apoyo y balance temporal

### 6.1. Capacidades comerciales y condiciones de instalación

Se utiliza **BeePlanet BeeBattery Home, Li-ion LMO de segunda vida, 90 V nominales**, con estas opciones:

| Capacidad nominal | Potencia nominal de la batería | Capacidad útil con SOC 10–90 % | Potencia AC limitada por el inversor |
|---:|---:|---:|---:|
| **4 kWh** | 4 kW | **3,2 kWh** | 3 kW |
| 8 kWh | 5 kW | 6,4 kWh | 3 kW |
| 12 kWh | 5 kW | 9,6 kWh | 3 kW |

La ficha del modelo de 4 kWh documenta rango de 72–100 V, DoD admisible del 90 %, protección IP43 y funcionamiento a 5–40 °C con instalación interior protegida. Sus dimensiones de referencia son 0,50 × 0,75 × 0,30 m y su peso 60 kg.

La operación se restringe a **SOC 10–90 %**, utilizando el 80 % de la capacidad nominal. Ser una batería de segunda vida no implica volver a descontar una fracción de capacidad a su nominal comercial; la retención del 70 % se ensaya como escenario separado de degradación.

La documentación reúne referencias históricas de ciclos y garantía, pero estas no se convierten en una vida económica garantizada. Se adopta una vida económica de cinco años como hipótesis conservadora y se mantiene pendiente la confirmación de condiciones de la versión suministrada.

### 6.2. Consumos auxiliares del suministro

La solución solar añade cargas que no existen en el caso de alimentación directa desde red:

| Auxiliar | Modelo utilizado |
|---|---|
| Inversor | 10 W continuos como cota de modelado a partir del standby publicado <10 W |
| BMS de almacenamiento | 1 W por módulo equivalente de 4 kWh, supuesto |
| Acondicionamiento de batería | Calefacción proporcional al déficit respecto a 5 °C |

Para cada módulo equivalente de 4 kWh:

$$
P_{calefaccion}=UA\,\max(5-T_{ambiente},0),\qquad UA=3\;W/K
$$

Se utiliza temperatura ambiente de PVGIS 2021. El armario, aislamiento, UA y consumo BMS son hipótesis, y el modelo es cuasiestático: no resuelve inercia térmica ni demuestra refrigeración suficiente en verano. La condición IP43 de la batería exige una instalación protegida y acondicionada si se ubica en el exterior.

Para cuatro paneles y batería de 4 kWh, los auxiliares mensuales son:

| Componente | Energía en febrero |
|---|---:|
| Recarga de patinetes y control de estación | **13,803 kWh** |
| Inversor | 6,720 kWh |
| BMS | 0,672 kWh |
| Calefacción modelada | 0,816 kWh |
| Total añadido por el suministro solar | **8,208 kWh** |
| **Demanda total que debe cubrir el diseño solar** | **22,012 kWh** |

El aumento de consumo propio es relevante para una estación cuya demanda de carga es pequeña. Para comprobar su influencia se cruzan consumos de inversor de **0/5/10 W** con UA de **0/3/6 W/K**: nueve sensibilidades, todas con cobertura total del caso base para el diseño elegido.

### 6.3. Funcionamiento del despacho FV–batería–red

El balance se calcula por minuto siguiendo este orden:

1. La FV alimenta directamente la demanda coincidente.
2. El excedente carga la batería hasta su SOC máximo, respetando potencia y rendimiento.
3. Cuando la FV no basta, se descarga almacenamiento hasta su SOC mínimo y límite de potencia.
4. La red cubre el déficit restante; si se considera funcionamiento aislado, esa misma cantidad representa energía no cubierta.
5. El excedente que no cabe en batería queda disponible para descarte o limitación. No se atribuyen ingresos por venderlo.

No se carga la batería desde red ni se realiza arbitraje tarifario. Se adoptan rendimientos de **95 % al cargar y 95 % al descargar**, hipótesis de las rutas del almacenamiento, diferentes del 90 % de carga de los patinetes. Las pérdidas de la fuente solar no se descuentan otra vez.

La evolución de energía almacenada es:

$$
E_{t+1}=E_t+0,95\,E_{carga,t}-\frac{E_{descarga,t}}{0,95}
$$

La capacidad y potencia se comprueban por separado: una batería con muchos kWh no puede entregar cualquier cantidad de kW. El límite del conjunto es de 3 kW AC por el inversor.

Se inicia en SOC mínimo y se repite el periodo hasta que la energía de inicio y final difieren menos de **0,01 Wh**. Así la evaluación no depende de una batería entregada previamente llena sin contabilizar su carga. Se verifica el balance:

$$
E_{FV}+E_{red}=E_{demanda}+E_{excedente}+E_{perdidas}+\Delta E_{almacenada}
$$

### 6.4. Objetivo de autonomía y alternativas evaluadas

Se traduce «funcionar de forma autónoma la mayor parte del tiempo» en dos umbrales de estudio:

$$
A_E=100\left(1-\frac{E_{red}}{E_{demanda}}\right)\ge95\%
$$

$$
A_T=100\frac{\text{minutos sin importacion}}{\text{minutos totales}}\ge95\%
$$

La primera métrica mide energía cubierta localmente; la segunda, tiempo sin recurrir a red. Deben cumplirse ambas. Un diseño con 95 % no equivale a aislamiento permanente.

Se evalúan **quince combinaciones comerciales**: tres franjas por cinco diseños —red, cuatro paneles sin batería y cuatro paneles con 4/8/12 kWh—. Se excluyen baterías teóricas de 2 kWh porque no pertenecen a la gama de referencia. Los nueve diseños FV con batería superan las pruebas definidas; el de menor coste coordinado utiliza **4 kWh**.

### 6.5. Balance del diseño seleccionado

| Magnitud de febrero, franja nocturna | Resultado |
|---|---:|
| Paneles / potencia FV | **4 / 1,6 kWp** |
| Batería nominal / útil | **4 / 3,2 kWh** |
| Demanda total, incluidos auxiliares | **22,012 kWh** |
| Generación FV modelada | **172,828 kWh** |
| Importación de red | **0 kWh** |
| Excedente no aprovechado | **148,842 kWh** |
| Pérdidas de almacenamiento | **1,974 kWh** |
| Autonomía energética / temporal | **100 % / 100 %** |
| Ciclos equivalentes en el periodo | 4,809 |
| Variación de energía almacenada entre inicio y final | 0 Wh |

Aproximadamente el **86,1 % de la producción queda como excedente**. El conjunto está condicionado por el mínimo eléctrico de paneles y las capacidades comerciales, además de la energía necesaria. La cobertura total es técnicamente útil, pero el exceso de generación y la baja demanda ayudan a explicar el resultado económico. No se atribuye al excedente un beneficio que no se haya modelado.

![Balance temporal de generación, demanda y batería](../../results/figures/fase3_lscp/03_balance_y_bateria.png)

### 6.6. Pruebas de condiciones desfavorables

Se ensayan una reducción de FV del 25 %, capacidad retenida al 70 %, el recurso climático PVWatts y la discrepancia nominal del panel. También se recorren **las 27 posiciones de inicio diario de 48 horas sin generación que caben dentro de febrero**, tanto de forma independiente como combinadas con −25 % FV y SoH70.

Son **486 casos de interrupción**: nueve diseños FV con batería × dos condiciones × veintisiete ventanas. Los mínimos de autonomía energética y temporal se guardan por separado, aunque correspondan a ventanas diferentes.

| Prueba del diseño 4 paneles + 4 kWh | Autonomía energética mínima | Tiempo mínimo sin red |
|---|---:|---:|
| Producción FV −25 % | 100,000 % | 100,000 % |
| Capacidad retenida al 70 % | 100,000 % | 100,000 % |
| Climatología PVWatts | 100,000 % | 100,000 % |
| Potencia nominal equivalente a 390,112 W | 100,000 % | 100,000 % |
| Peor ventana de 48 h sin generación | **99,928 %** | **99,978 %** |
| FV −25 %, SoH70 y peor ventana de 48 h | **95,780 %** | **97,599 %** |

El diseño supera el objetivo robusto del 95 % dentro de esta batería de pruebas. **En los casos desfavorables existe déficit:** el resultado no asegura suministro aislado completo durante cualquier episodio de mal tiempo. Las pruebas son escenarios deterministas definidos, no una probabilidad de fallo ni una garantía anual.

![Autonomía bajo las pruebas de estrés](../../results/figures/fase3_lscp/04_robustez.png)

## 7. Notebook 10: costes y elección de suministro

### 7.1. Tratamiento del precio eléctrico

El CSV contiene la referencia horaria aportada de febrero de 2026. Se convierte a hora local de Roma, se comprueba que existen **672 horas completas** y se construye un perfil medio por día de semana y hora para aplicarlo a la demanda de 2021.

El precio aportado es un **proxy mayorista de Italia Norte**, no una tarifa contratada para E0004. Se añade una referencia documentada de pérdidas y componentes BTA1/STG:

$$
p_{variable}(t)[€/kWh]=1,10\,\frac{p_{CSV}(t)[€/MWh]}{1000}+0,1091182
$$

En el código se trabaja también en €/Wh para multiplicar directamente por energía de los intervalos. Los componentes adicionales cubren referencias de red, sistema, despacho y comercialización variable; sus fuentes están registradas.

Se distinguen tres condiciones de conexión:

| Condición | Tratamiento económico |
|---|---|
| Red existente, coste incremental | Se suma electricidad adicional; una cuota fija ya existente no se imputa otra vez |
| Contador dedicado | Se añaden cargos fijos y de potencia de referencia para un contrato supuesto de 1,5 kW |
| Sistema aislado | Se elimina el coste de red, pero solo se admite si no hay déficit en el periodo base evaluado |

La cuota dedicada de referencia es **147,782 €/año**: 43,8404 € fijos, 49,9937 €/kW·año × 1,5 kW y 28,9511 € de comercialización. No se presupone que la estación cumpla las condiciones comerciales de esa tarifa ni que exista una oferta real con esos importes.

### 7.2. Inversión, vida económica y coste anual equivalente

Los presupuestos de suministro incluyen módulos, inversor, montaje, batería y armario cuando corresponde. El caso solar seleccionado utiliza:

| Partida | Base económica utilizada | Importe del diseño |
|---|---|---:|
| Cuatro paneles | 198 €/unidad con IVA aportado, homogeneizado con IVA supuesto del 21 % | 654,55 € |
| Inversor | Catálogo de 1.649,96 € con impuestos, misma homogeneización | 1.363,60 € |
| Montaje FV | Estimación de proyecto | 500,00 € |
| Armario acondicionado | Estimación de 600 € por módulo equivalente de 4 kWh | 600,00 € |
| Batería de 4 kWh | **711 €/kWh estimados**, no precio BeePlanet | 2.844,00 € |
| **Inversión de suministro modelada** | Sin nueva acometida | **5.962,15 €** |

El catálogo de BeeBattery indica **precio a consultar**. La referencia de 711 €/kWh procede de los costes del proyecto; también se ensayan 259,47 €/kWh y batería gratuita. La disponibilidad del inversor y de la referencia Home requiere confirmación.

Se utiliza una tasa de descuento del **4 %**, con vidas económicas de **25 años para paneles, 10 para inversor/montaje/armario, 5 para batería y 20 para acometida**. La anualidad de una inversión I es:

$$
A(I,n)=I\,\frac{r}{1-(1+r)^{-n}},\qquad r=0,04
$$

El coste anual equivalente suma anualidades de equipos, operación y mantenimiento, electricidad y cargos fijos aplicables. Se utiliza mantenimiento FV de `costes.json` y 1 % anual de la inversión de batería. La comparación principal anualiza febrero mediante **365/28**; es un año equivalente de ese mes, no un año observado de operación.

Se evita sumar un coste genérico completo en €/kWp sobre paneles e inversor ya presupuestados. Los precios genéricos mantienen su base de euros 2025, mientras equipos y tarifas son referencias de 2026, sin ajuste explícito de inflación. La conversión fiscal de equipos usa una convención común del 21 %; la electricidad se compara neta de impuestos.

**Estos importes corresponden al suministro energético, no al coste total de construir y operar la estación.** Anclajes, flota, conectores, conmutación y control son infraestructura común cuyo presupuesto e integración definitivos deben concretarse. La alimentación desde una red existente con inversión incremental cero no significa que una estación completa sea gratuita.

### 7.3. Coordinación con las otras estaciones

La selección utiliza el coste local más las diferencias de electricidad y operación del resto de la red entre franjas. Así no se premia una alternativa que aparente consumir menos en E0004 solo porque la redistribución traslade sus recargas a otros emplazamientos.

Se mantienen separados el **coste anual equivalente local** y el **criterio coordinado de elección**. Para la franja nocturna de referencia, el ajuste del resto de la red es cero. Las tres franjas siguen disponibles en las tablas para comparar alternativas.

### 7.4. Comparación principal y resultado

Las mejores alternativas de la comparación base son:

| Alternativa de suministro, franja seleccionada | Paneles | Batería nominal | Demanda total de febrero | Autonomía energética | Tiempo sin red | Coste anual equivalente |
|---|---:|---:|---:|---:|---:|---:|
| **Red existente, noche** | 0 | 0 | 13,803 kWh | 0 % | 0 % | **40,81 €** |
| FV sin batería, noche | 4 | 0 | 20,523 kWh | 15,957 % | 40,030 % | 339,81 € |
| FV con batería, noche | 4 | 4 kWh | 22,012 kWh | 100 % | 100 % | **1.029,66 €** |

El 0 % de autonomía de red significa dependencia del suministro externo; no significa que la estación no atienda la demanda. En cambio, la demanda total de los casos solares es mayor por sus auxiliares.

El diseño FV con batería resulta simultáneamente el mejor de las categorías de almacenamiento, autonomía ≥95 %, autonomía robusta ≥95 % y aislamiento sin déficit en el periodo base. Son **distintas condiciones de selección que conducen al mismo equipo**, no cuatro soluciones físicas diferentes.

En la alternativa FV con batería, el coste anual se descompone en **984,48 € de anualidades y 45,19 € de mantenimiento**, sin compra de electricidad en el caso base. En red existente, los **40,81 €/año equivalente** corresponden al suministro incremental bajo la tarifa modelada. Con contador dedicado y acometida inicial nula, la referencia de red asciende a **188,59 €/año**.

La alternativa FV sin batería de la tabla es la elegida por menor coste coordinado entre las estudiadas; no es la franja de mayor aprovechamiento solar directo. La tabla de autonomía sin almacenamiento del apartado 5.5 muestra esa diferencia.

![Comparación de inversión y coste anual](../../results/figures/fase3_lscp/05_costes.png)

### 7.5. Sensibilidades económicas y precio de equilibrio

Se cruzan **27 condiciones económicas**: tres modos de conexión × tres factores de tarifa —1, 2 y 3— × tres precios de batería —0, 259,47 y 711 €/kWh—. Se vuelven a seleccionar alternativas dentro de la familia calculada, sin atribuir las estimaciones a una oferta del fabricante.

También se ensayan nuevas acometidas de 0, 500, 1.500, 3.000 y 6.000 €:

| Inversión supuesta de acometida | Red dedicada, coste anual equivalente | FV + 4 kWh aislada en el caso base |
|---:|---:|---:|
| 0 € | 188,59 € | 1.029,66 € |
| 500 € | 225,38 € | 1.029,66 € |
| 1.500 € | 298,97 € | 1.029,66 € |
| 3.000 € | 409,34 € | 1.029,66 € |
| 6.000 € | 630,08 € | 1.029,66 € |

Son importes de escenario, no presupuestos del distribuidor. En este barrido, con los demás parámetros base, la red dedicada sigue siendo más barata.

Se calcula además el precio de batería que igualaría el coste de red existente. Para cuatro paneles y 4 kWh nocturnos resulta **−342,64 €/kWh**; los demás diseños robustos también presentan umbrales negativos. Esto significa que **ni una batería gratuita igualaría el coste de la red existente bajo el resto de supuestos**, porque persisten paneles, inversor, montaje, armario y mantenimiento. No representa un precio de mercado posible ni una conclusión universal para cualquier contrato o ubicación.

## 8. Extensión anual sintética

Se complementa el análisis de febrero con las **8.760 horas UTC de meteorología modelada de 2021**, convertidas a hora local con cambio horario. La demanda se genera a partir de la **media por minuto de semana de febrero**, y los precios se repiten por día de semana y hora.

Esta extensión utiliza clima anual, pero una demanda y unos precios sintéticos. No vuelve a simular viajes reales de los otros once meses ni demuestra una estacionalidad anual observada de movilidad.

| Diseño proyectado | Demanda anual, incluidos auxiliares | Generación FV | Importación de red | Autonomía energética | Tiempo sin red |
|---|---:|---:|---:|---:|---:|
| Red | 180,048 kWh | 0 kWh | 180,048 kWh | 0 % | 0 % |
| Cuatro paneles sin batería | 267,648 kWh | 2.127,432 kWh | 217,798 kWh | 18,625 % | 45,432 % |
| Cuatro paneles + 4 kWh | 280,502 kWh | 2.127,432 kWh | 0 kWh | 100 % | 100 % |

La proyección conserva la cobertura completa del diseño con batería bajo esas condiciones. Su resultado se informa separado del año equivalente de febrero y no se utiliza como garantía de funcionamiento futuro ni como validación térmica de verano.

## 9. Decisión final y respuesta a los requisitos

| Aspecto | Decisión o resultado definitivo del estudio |
|---|---|
| Base de movilidad | Red **LSCP**, con redistribución |
| Recarga de patinetes | **Banda 50–90**, franja nocturna, urgencia 20–30 fuera de franja cuando sea necesario |
| Número simultáneo de canales | **Uno por estación**, con conexión y conmutación hacia los anclajes |
| Servicio alcanzado | **91,844 % global**, sin rechazos por batería |
| Demanda temporal | Calculada para **140 estaciones**, con curvas horarias; detalle por minuto para E0004 |
| Suministro elegido por coste | **Red eléctrica**, bajo el escenario evaluado |
| Alternativa FV de referencia | **4 × 400 W = 1,6 kWp**, sur, 60°, serie 4S |
| Almacenamiento de referencia | **BeeBattery Home 4 kWh nominales, 3,2 kWh útiles** |
| Conversión | **Ingeteam 1Play 3TL M**, revisión de 80 V MPPT, 3 kW AC |
| Cobertura solar base | **100 % de energía y de tiempo** en febrero modelado |
| Peor prueba combinada definida | **95,780 % de energía y 97,599 % de tiempo sin red** |
| Límite de la decisión | Óptimo dentro de equipos, geometría, costes y políticas evaluados |

Quedan resueltos los tres cálculos pedidos: **demanda de potencia y energía a lo largo del tiempo, número de paneles y capacidad de almacenamiento para desplazar la producción al momento de consumo**. La comparación económica permite decidir no instalar FV en el caso base, aunque exista una alternativa técnica dimensionada.

El diseño comercial sustituye las aproximaciones energéticas iniciales de un panel y 2 kWh. La solución de cierre incorpora mínimos MPPT, capacidades de catálogo, consumo propio y acondicionamiento. La autonomía eléctrica de una estación tampoco elimina la redistribución nocturna de vehículos.

## 10. Comprobaciones y alcance de la validación

La validación se apoya en [validacion.json](../../results/tables/fase3_lscp/10_decision/validacion.json) y en los siguientes controles:

| Control | Evidencia |
|---|---|
| Correspondencia con movilidad | Coincidencia del **100 %** de las 23.552 solicitudes en ambos diseños auditados |
| Ejecución de notebooks | Los cuatro cuadernos ejecutados sin errores |
| Pruebas unitarias | **25 superadas**: reservas, energía insuficiente, conservación de flota, redistribución, fracciones de minuto, carga urgente, CV, SOC y límites de equipos |
| Demanda temporal | 40.320 minutos por perfil y correspondencia con los agregados horarios |
| Registro de carga | 8.563 intervalos, energía consistente con el cambio de SOC y el rendimiento |
| Factibilidad comercial | Quince combinaciones, capacidades comerciales, límites eléctricos y geometría |
| Pruebas de interrupción solar | 486 casos de ventanas de 48 horas |
| Balance de flota | Residuo máximo en la comprobación global de aproximadamente **0,0000963 kWh** |
| Balance de almacenamiento | Residuo máximo de aproximadamente **4,0 × 10⁻¹¹ Wh** en las combinaciones comerciales |
| Trazabilidad | Huellas SHA-256 de entradas y código registradas en los manifiestos de procedencia |

La precisión de cierre numérico no elimina la incertidumbre de las hipótesis. Las pruebas verifican la coherencia del modelo y de sus artefactos; no son un ensayo físico ni una certificación de la instalación.

## 11. Hipótesis y condiciones pendientes para ejecutar físicamente

| Elemento | Estado y efecto sobre la interpretación |
|---|---|
| Capacidad de patinete, reserva, rendimiento y curva CV | Supuestos identificados; requieren contraste con vehículos y cargadores concretos |
| Conector, SOC y mando de carga | El protocolo privado de Lime no se ha obtenido públicamente; la operación automatizada exige integración con el BMS o gestor de flota |
| Consumo propio y armario | Modelo con sensibilidad; no hay una curva medida completa a baja carga ni validación térmica anual |
| Precio BeeBattery | No publicado; estimación y umbrales de equilibrio, pendientes de cotización |
| Inversor y batería suministrados | Confirmar referencia, revisión, firmware, garantía y disponibilidad |
| Superficie, orientación y sombras | Geometría paramétrica; requiere levantamiento del emplazamiento |
| Estructura y ubicación exterior | Pendientes de comprobación de cargas, protección, accesibilidad y condiciones reales |
| Producción solar | Recurso modelado; no medición local ni previsión garantizada |
| Periodo y demanda anual | Piloto de febrero y extensión sintética; no un año de viajes observados |
| Tarifas y bases monetarias | Referencias de escenario, sin contrato real y con bases 2025/2026 sin ajuste de inflación |
| Alcance económico | Suministro incremental y diferencias operativas; presupuesto común de estación pendiente de concretar |
| Robustez | Escenarios definidos con umbral del 95 %; no garantía de aislamiento continuo ante cualquier fallo |

El estudio académico queda cerrado con supuestos explícitos y resultados reproducibles. Para convertirlo en una instalación construible se necesitan **confirmación del proveedor, visita al emplazamiento e integración ensayada del control de recarga**. Esos datos no se sustituyen por valores inventados.

## 12. Archivos, tablas y reproducción

### 12.1. Código y resultados que conserva cada etapa

| Archivo o carpeta | Contenido principal |
|---|---|
| [carga.py](carga.py) | Simulación de movilidad, identidad, SOC, reservas, recarga y redistribución |
| [energia.py](energia.py) | Series solares y térmicas, precios, auxiliares, despacho y anualidades |
| [equipos.py](equipos.py) | Parámetros de catálogo, límites de potencia, compatibilidad y geometría |
| [estudio.py](estudio.py) | Ejecución coordinada de las etapas 07–10 y exportación de resultados |
| [07_demanda](../../results/tables/fase3_lscp/07_demanda/) | Auditoría, comparación de políticas, evaluación tras calentamiento, sensibilidad a canales, viajes con SOC, movimientos y configuración |
| [08_fotovoltaica](../../results/tables/fase3_lscp/08_fotovoltaica/) | Inclinaciones, serie solar por minuto, mínimos por energía, límites eléctricos y geométricos, y alternativas sin almacenamiento |
| [09_almacenamiento](../../results/tables/fase3_lscp/09_almacenamiento/) | Quince combinaciones, diseño base y robusto, balance por minuto/hora, barrido de interrupciones y sensibilidades |
| [10_decision](../../results/tables/fase3_lscp/10_decision/) | Comparación final, decisión JSON/Markdown, escenarios económicos, acometida, precios de equilibrio, proyección anual y validación |
| [Datos externos de fase 3](../../data/external/fase3/) | Parámetros, referencias, series PVGIS y PDF disponibles |
| [Figuras PNG y SVG](../../results/figures/fase3_lscp/) | Gráficos exportados para demanda, solar, balance, robustez y costes |
| [Informe PDF generado](../../results/reports/fase3_estaciones.pdf) | Capítulo gráfico de cierre elaborado a partir de los cálculos |

Las tablas de detalle permiten rastrear cada conclusión. En particular, `energia_horaria_{noche,solar,mixto}.csv` contiene toda la red; `demanda_estacion_minuto.csv` y `tramos_carga_SOC_estacion.csv`, el detalle seleccionado de E0004. `balance_diseno_autonomo_minuto.csv` contiene energía por intervalo; en su agregado horario se suman los flujos y se conserva el último estado de batería, en lugar de sumar estados de carga.

### 12.2. Orden de ejecución y verificación

Para reproducir el análisis se ejecutan **07 → 08 → 09 → 10**. Se requieren las salidas existentes de movilidad/consumo y los datos externos conservados. No hace falta modificar las fases anteriores para volver a calcular la fase 3.

Desde la raíz del repositorio, las pruebas y la validación integral se ejecutan con:

```sh
python -m unittest discover -s G02-P3_code/3_estaciones -p 'test_*.py' -v
python G02-P3_code/3_estaciones/validar_resultados.py
```

Esta versión ampliada de `estaciones.md` es la síntesis editorial de la fase. El PDF conserva el capítulo generado previamente. El script `informe.py` genera figuras, PDF y una memoria automática desde su plantilla; su ejecución también sobrescribe `estaciones.md`, por lo que esa plantilla debe actualizarse si se quiere regenerar conservando esta versión ampliada.

## 13. Referencias y estado de consulta

Las referencias técnicas utilizadas se registraron el **15/12/2026**, salvo el precio del panel aportado por el usuario con fecha **14/12/2026**. [fuentes.json](../../data/external/fase3/fuentes.json) conserva URL, fecha, estado de acceso y huella de los archivos descargados. Una referencia consultada no implica que exista copia local de todos sus documentos.

| Referencia | Datos utilizados y estado |
|---|---|
| [Eleksol 400 W: ficha comercial](https://fusionenergiasolar.es/placas-solares-monocristalinas/2415-placa-solar-fotovoltaica-eleksol-400w-monocristalina-full-black.html) y [PDF del módulo](https://tienda.distribucionessolares.es/attachment/download?attachment_id=6371) | Potencia, dimensiones y características eléctricas; precio aportado. Discrepancia eléctrica conservada. [PDF local](../../data/external/fase3/panel.pdf) disponible |
| [BeeBattery Home: referencia del fabricante](https://beeplanetfactory.com/beebatteryhome/) y [ficha histórica, p. 5](https://beeplanetfactory.com/wp-content/uploads/2019/11/BeeBatteryHome_digital.pdf#page=5) | Batería de 4 kWh, rango de tensión, DoD, temperatura y protección. Ficha consultada mediante información indexada; la descarga directa devolvía HTTP 404, sin copia local |
| [Gabyl, tarifa de renovables de mayo de 2024, p. 45](https://www.gabyl.com/wp-content/uploads/2024/05/Gabyl_WEB_Tarifa-EnergiasRenovables_MASTER_MAYO_2024.pdf#page=45) | Gama 4/8/12 kWh, 4/5/5 kW, LMO, 90 V y referencias de garantía. Precio a consultar |
| [Ingeteam 1Play TL M: ficha técnica](https://autosolar.es/pdf/Ingeteam-Ingecon-Sun-Storage-1Play-TL-M.pdf) | Revisión 3TL M con MPPT 80–480 V, límites FV y batería, potencia y standby. [PDF local](../../data/external/fase3/inversor.pdf) disponible |
| [Ingeteam, baterías aprobadas, ABH2010IMB09_N, p. 7](https://www.ingeras.es/archive/manuals/ABH2010/IMB09/ABH2010IMB09_N.pdf) | Lista del 01/09/2025: BeeBattery Home 4/8/12, batería V1.0, firmware de inversor ABH1007_B o versión homologada. [PDF local](../../data/external/fase3/compatibilidad.pdf) disponible |
| [Efecto Solar, 1Play 3TL M, SKU 3200070](https://efectosolar.es/etiqueta-producto/1play-3tl-m/) | Referencia de catálogo de 1.649,96 € con impuestos; disponibilidad no confirmada |
| [Certificado Modiary en manual KAMA, p. 81](https://www.kamafritid.no/Image/GetDocument/en/919/t33-110a_manual_se_no_low.pdf#page=81) | BC238360020/BC257360020: 100–240 VAC de entrada, salida 42 V/2 A e IP20; no documenta eficiencia ni protocolo SOC de Lime |
| [Cargador Lime Gen 3, fuente secundaria](https://limejuicer.tistory.com/2521) | Contraste de salida 42 V/2 A; no equivale a homologación del fabricante para esta instalación |
| [Cargador compatible Lime-S, SKU Z0225](https://escootervision.eu/en/products/lime-lime-s-ladegerat-premium-42v-2a-dc-8mm-stecker-aftermarket) | Sustituto de 29,99 € con IVA y conector de 8 mm como referencia de mercado; conector y BMS del vehículo concreto pendientes de validar |
| [JRC PVGIS: datos horarios](https://joint-research-centre.ec.europa.eu/photovoltaic-geographical-information-system-pvgis/using-pvgis-5/pvgis-5-tools/hourly-radiation_en) | PVGIS 5.3 ERA5, 2021, 1 kWp, 14 % de pérdidas; cuatro series JSON conservadas localmente |
| [PVWatts V8](https://developer.nlr.gov/docs/solar/pvwatts/v8/) | Contraste climático de Roma-Ciampino; cuatro series previas conservadas en `data/external/` |
| [e-distribuzione, BTA1–BTA5, año 2026](https://www.e-distribuzione.it/content/dam/e-distribuzione/a-chi-ci-rivolgiamo/venditori/2026/BTA1_2_3_4_5.pdf) | Componentes BTA1 de referencia: 27,194 €/año, 32,9297 €/kW·año y 0,01258 €/kWh antes de otros cargos. [PDF local](../../data/external/fase3/tarifa_red.pdf) disponible |
| [Magis, STG microempresas, febrero de 2026, pp. 12–15](https://www.magisenergia.it/file/16547-2026-1t-servizio-tutele-graduali-microimprese-feb-2026.pdf) | Referencia de cargos, pérdidas y comercialización; sin contrato real ni elegibilidad asumida. Referencia consultada, sin copia PDF local válida |
