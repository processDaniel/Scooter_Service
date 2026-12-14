# Fase 3 - Energía que tiene que reponer cada estación cada día
# Se ejecuta desde la raíz del repo:
#   .venv\Scripts\python.exe G02-P3_code/3_estaciones/06_energia_estaciones.py

# os: para crear la carpeta de resultados
import os
# numpy: para calcular el percentil
import numpy as np
# pandas: para leer y escribir tablas
import pandas as pd

# ---------------------------------------------------------------------------
# DATOS DE ENTRADA
# ---------------------------------------------------------------------------

# Tabla de la fase 2: una fila por viaje válido; la energía está en "consumo_Wh"
RUTA_VIAJES = "results/tables/consumo/consumo_viajes.csv"
# Tabla de la fase 1: hexágono y estación del origen (O) y del destino (D) de cada viaje
RUTA_ASIGNACION = "results/tables/ubicacion_estaciones/viajes_estaciones.csv"
# Carpeta donde se guardan los resultados de la fase 3
CARPETA_SALIDA = "results/tables/fase3"

# Leemos los viajes y convertimos las dos columnas de fecha a tipo fecha
viajes = pd.read_csv(RUTA_VIAJES, parse_dates=["tsO", "tsD"])
# De la asignación solo necesitamos el viaje y los datos de su destino
asignacion = pd.read_csv(RUTA_ASIGNACION, usecols=["viaje_id", "hexagonoD", "estacionD", "accesoD_m"])


# ---------------------------------------------------------------------------
# PASO 1. ESTACIÓN DE DESTINO DE CADA VIAJE (LA DE SU HEXÁGONO, COMO EN LA FASE 1)
# ---------------------------------------------------------------------------

# Añadimos a cada viaje su hexágono y su estación, emparejando por viaje_id.
# how="left" conserva todos los viajes, aunque alguno no tuviera hexágono.
# validate="one_to_one" da error si algún viaje apareciera repetido.
viajes = viajes.merge(asignacion, on="viaje_id", how="left", validate="one_to_one")

# Contamos los viajes que se han quedado sin hexágono (deberían ser 0)
sin_hexagono = viajes["hexagonoD"].isna().sum()
# Contamos los viajes que se han quedado sin estación (deberían ser 0)
sin_estacion = viajes["estacionD"].isna().sum()
# Si falta alguno paramos, porque su energía se perdería en las sumas
if sin_hexagono > 0 or sin_estacion > 0:
    raise ValueError("Hay viajes sin hexágono o sin estación de destino")

# Contamos cuántos viajes llegan a cada estación, de más a menos
llegadas = viajes["estacionD"].value_counts()

# Mostramos el resumen del paso 1
print("PASO 1. Estación de destino según el hexágono")
print("Viajes:", len(viajes))
print("Viajes sin hexágono:", sin_hexagono)
print("Estaciones que reciben algún viaje:", len(llegadas))
print("Estaciones con más llegadas:")
print(llegadas.head(5).to_string())

# Columnas que guardamos: las justas para revisar la asignación
columnas = ["viaje_id", "tsD", "hexagonoD", "estacionD", "accesoD_m", "consumo_Wh"]
# Creamos la carpeta de resultados si todavía no existe
os.makedirs(CARPETA_SALIDA, exist_ok=True)
# Guardamos la tabla sin la columna de índice de pandas
viajes[columnas].to_csv(CARPETA_SALIDA + "/viajes_estacion_destino.csv", index=False)


# ---------------------------------------------------------------------------
# PASO 2. EJEMPLO CON UNA ESTACIÓN Y UN DÍA
# ---------------------------------------------------------------------------

# La estación que más viajes recibe es la primera de la lista ordenada
ESTACION_EJEMPLO = llegadas.index[0]
# Miércoles 24 de febrero: el mismo día laborable de referencia que usa el EDA
DIA_EJEMPLO = "2021-02-24"

# El día de un viaje es el de su LLEGADA, que es cuando el patinete empieza a cargar
viajes["dia"] = viajes["tsD"].dt.strftime("%Y-%m-%d")

# Condición 1: el viaje termina en la estación elegida
es_la_estacion = viajes["estacionD"] == ESTACION_EJEMPLO
# Condición 2: el viaje termina el día elegido
es_el_dia = viajes["dia"] == DIA_EJEMPLO
# Nos quedamos con los viajes que cumplen las dos y los ordenamos por hora de llegada
ejemplo = viajes[es_la_estacion & es_el_dia].sort_values("tsD")

# Sumamos la energía de esos viajes
energia_ejemplo_Wh = ejemplo["consumo_Wh"].sum()

# Mostramos la lista: energía en llano + energía por desnivel = energía del viaje
print()
print("PASO 2. Viajes que terminan en", ESTACION_EJEMPLO, "el", DIA_EJEMPLO)
columnas = ["viaje_id", "tsD", "distancia_km", "diferencia_altura_m",
            "consumo_base_Wh", "consumo_vertical_Wh", "consumo_Wh"]
print(ejemplo[columnas].round(2).to_string(index=False))
print("Número de viajes:", len(ejemplo))
print("Energía total:", round(energia_ejemplo_Wh, 2), "Wh =", round(energia_ejemplo_Wh / 1000, 3), "kWh")


# ---------------------------------------------------------------------------
# PASO 3. TABLA ESTACIÓN x DÍA CON LA ENERGÍA EN kWh
# ---------------------------------------------------------------------------

# Pasamos la energía de cada viaje de Wh a kWh (1 kWh = 1000 Wh)
viajes["consumo_kWh"] = viajes["consumo_Wh"] / 1000

# Hacemos lo mismo que en el paso 2, pero para todas las estaciones y todos los días:
#   index      -> una fila por estación
#   columns    -> una columna por día de llegada
#   values     -> lo que sumamos es la energía en kWh
#   aggfunc    -> "sum" suma la energía de los viajes de cada casilla
#   fill_value -> si ese día no llegó ningún viaje, la energía a reponer es 0
tabla = viajes.pivot_table(index="estacionD", columns="dia", values="consumo_kWh",
                           aggfunc="sum", fill_value=0)

# La misma tabla contando viajes, para saber en qué casillas no llegó ninguno
tabla_viajes = viajes.pivot_table(index="estacionD", columns="dia", values="viaje_id",
                                  aggfunc="count", fill_value=0)
# Número de casillas en las que no llegó ningún viaje
casillas_vacias = (tabla_viajes == 0).sum().sum()

# Mostramos el tamaño de la tabla y un trozo para ver su aspecto
print()
print("PASO 3. Energía por estación y día (kWh)")
print("Estaciones (filas):", tabla.shape[0], "| Días (columnas):", tabla.shape[1])
print("Casillas sin ningún viaje:", casillas_vacias, "de", tabla.size)
print("Primeras 5 estaciones y primeros 7 días:")
print(tabla.iloc[:5, :7].round(3).to_string())
# La casilla del ejemplo tiene que dar lo mismo que el paso 2
print("Casilla del paso 2:", round(tabla.loc[ESTACION_EJEMPLO, DIA_EJEMPLO], 3), "kWh")

# Guardamos la tabla completa, sin redondear para no perder precisión
tabla.to_csv(CARPETA_SALIDA + "/energia_estacion_dia_kWh.csv", index_label="estacion_id")

# --- Lista aparte: estaciones con poca demanda (se revisarán más adelante) ---

# Consideramos "poca demanda" tener viajes en menos de la mitad de los 28 días
DIAS_MINIMOS = 14
# Creamos una tabla con una fila por estación
actividad = pd.DataFrame()
# Número de viajes que llegan a cada estación en todo el mes (suma de su fila)
actividad["viajes_mes"] = tabla_viajes.sum(axis=1)
# Número de días en los que llega al menos un viaje
actividad["dias_con_viajes"] = (tabla_viajes > 0).sum(axis=1)
# Nos quedamos con las estaciones que no llegan al mínimo de días
poca_demanda = actividad[actividad["dias_con_viajes"] < DIAS_MINIMOS]
# Las ordenamos de menos a más viajes y, si empatan, de menos a más días
poca_demanda = poca_demanda.sort_values(["viajes_mes", "dias_con_viajes"])

# Mostramos la lista y la guardamos
print()
print("Estaciones con viajes en menos de", DIAS_MINIMOS, "días:", len(poca_demanda))
print(poca_demanda.to_string())
poca_demanda.to_csv(CARPETA_SALIDA + "/estaciones_poca_demanda.csv", index_label="estacion_id")


# ---------------------------------------------------------------------------
# PASO 4. COMPROBACIÓN: LA TABLA SUMA LO MISMO QUE TODOS LOS VIAJES
# ---------------------------------------------------------------------------

# Volvemos a leer los dos ficheros del disco, para comprobar lo que se ha guardado
# de verdad y no lo que tenemos en memoria
viajes_originales = pd.read_csv(RUTA_VIAJES)
tabla_guardada = pd.read_csv(CARPETA_SALIDA + "/energia_estacion_dia_kWh.csv", index_col="estacion_id")

# Suma de la energía de todos los viajes, pasada a kWh
suma_viajes_kWh = viajes_originales["consumo_Wh"].sum() / 1000
# Suma de todas las casillas: primero cada columna (día) y luego todos los días
suma_tabla_kWh = tabla_guardada.sum().sum()
# Diferencia entre las dos sumas, sin signo
diferencia_kWh = abs(suma_viajes_kWh - suma_tabla_kWh)

# Mostramos las dos sumas y también los viajes contados en cada sitio
print()
print("PASO 4. Comprobación de la suma")
print("Suma de los viajes:", round(suma_viajes_kWh, 6), "kWh")
print("Suma de la tabla:  ", round(suma_tabla_kWh, 6), "kWh")
print("Diferencia:", diferencia_kWh, "kWh")
print("Viajes en el fichero:", len(viajes_originales), "| Viajes en la tabla:", tabla_viajes.sum().sum())

# El ordenador redondea los decimales, así que no pedimos una igualdad exacta:
# admitimos una diferencia de hasta 0,000001 kWh (una milésima de Wh)
if diferencia_kWh > 0.000001:
    raise ValueError("La suma de la tabla no coincide con la de los viajes")
# También tiene que haber el mismo número de viajes en los dos sitios
if tabla_viajes.sum().sum() != len(viajes_originales):
    raise ValueError("La tabla no tiene todos los viajes")
print("Correcto: la tabla contiene toda la energía y todos los viajes")


# ---------------------------------------------------------------------------
# PASO 5. ENERGÍA DE DISEÑO DE CADA ESTACIÓN = PERCENTIL 95 DE SU ENERGÍA DIARIA
# ---------------------------------------------------------------------------

# Percentil que usamos para dimensionar (SUPUESTO nuestro)
PERCENTIL = 95

# Creamos una tabla con una fila por estación
diseno = pd.DataFrame(index=tabla.index)
# Media de los 28 días (axis=1 significa "a lo largo de la fila")
diseno["media_kWh"] = tabla.mean(axis=1)
# Percentil 95 de los 28 días. method="linear" es el que numpy usa por defecto:
# con 28 días ordenados de menor a mayor, cae entre el 26.º y el 27.º:
#   p95 = día26 + 0,65 x (día27 - día26)
diseno["p95_kWh"] = np.percentile(tabla, PERCENTIL, axis=1, method="linear")
# Día con más energía de los 28
diseno["maximo_kWh"] = tabla.max(axis=1)

# Cuánto le falta cada día a cada estación si solo pudiera reponer su p95:
# restamos el p95 a cada fila y, si sale negativo (sobra energía), ponemos 0
deficit = tabla.sub(diseno["p95_kWh"], axis=0).clip(lower=0)
# Número de días que se quedan por encima del p95
diseno["dias_sobre_p95"] = (deficit > 0).sum(axis=1)
# Parte de la energía del mes que quedaría sin cubrir, en %
diseno["energia_sin_cubrir_pct"] = 100 * deficit.sum(axis=1) / tabla.sum(axis=1)

# Ordenamos de mayor a menor p95: la primera es la estación de diseño
diseno = diseno.sort_values("p95_kWh", ascending=False)

# Para comparar p95 y máximo dividimos uno entre otro, solo en las estaciones
# con p95 mayor que 0 (no se puede dividir entre 0)
con_p95 = diseno[diseno["p95_kWh"] > 0]
# Cuántas veces mayor es el máximo que el p95
maximo_entre_p95 = con_p95["maximo_kWh"] / con_p95["p95_kWh"]
# Cuántas veces mayor es el p95 que la media
p95_entre_media = con_p95["p95_kWh"] / con_p95["media_kWh"]

# Mostramos los resultados
print()
print("PASO 5. Energía de diseño (percentil", PERCENTIL, "de la energía diaria)")
print("Las 5 estaciones con el percentil 95 más alto:")
print(diseno.head(5).round(3).to_string())
print("Estación de diseño:", diseno.index[0])
print("Estaciones con percentil 95 igual a 0:", list(diseno.index[diseno["p95_kWh"] == 0]))
print("Estaciones según sus días por encima del p95:", diseno["dias_sobre_p95"].value_counts().to_dict())
print("p95 / media, en la estación mediana:", round(p95_entre_media.median(), 2))
print("máximo / p95, en la estación mediana:", round(maximo_entre_p95.median(), 2))
print("Estaciones en las que el máximo supera al p95 en menos de un 5 %:", (maximo_entre_p95 < 1.05).sum())
print("Suma de todas las estaciones (kWh/día):")
print(diseno[["media_kWh", "p95_kWh", "maximo_kWh"]].sum().round(1).to_string())
print("Energía sin cubrir en el conjunto (%):", round(100 * deficit.sum().sum() / tabla.sum().sum(), 2))

# Guardamos la tabla completa
diseno.to_csv(CARPETA_SALIDA + "/energia_diseno_estaciones.csv", index_label="estacion_id")
