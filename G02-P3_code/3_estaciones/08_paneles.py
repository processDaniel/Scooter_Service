# Fase 3, paso 7 - Cuántos paneles necesita la estación de diseño (E0005)
# Antes hay que haber ejecutado 06_energia_estaciones.py y 07_perfil_horario.py.
# Se ejecuta desde la raíz del repo:
#   .venv\Scripts\python.exe G02-P3_code/3_estaciones/08_paneles.py

# math: para redondear hacia arriba
import math
# matplotlib: para dibujar la gráfica
import matplotlib.pyplot as plt
# pandas: para leer y escribir tablas
import pandas as pd

# ---------------------------------------------------------------------------
# DATOS DE ENTRADA
# ---------------------------------------------------------------------------

# Carpetas de resultados de la fase 3
CARPETA = "results/tables/fase3"
CARPETA_FIGURAS = "results/figures/fase3"
# Estación de diseño (paso 5)
ESTACION = "E0005"

# Número de paneles y capacidades de batería que probamos
PANELES = [1, 2, 3, 4, 5]
# En kWh: 0 es "sin batería"; 4, 8 y 12 son las del catálogo del enunciado
BATERIAS_KWH = [0, 4, 8, 12]
# Parte de la batería que se puede usar (SUPUESTO)
DOD = 0.9
# Parte de la energía cargada que luego se puede sacar (SUPUESTO)
EFICIENCIA_BATERIA = 0.9
# Nivel de la batería el 1 de febrero a las 00:00: 0 = vacía, 1 = llena (SUPUESTO)
NIVEL_INICIAL = 0
# Eficiencia del cargador del patinete. PENDIENTE de fuente: 1 = sin pérdidas
EFICIENCIA_CARGADOR = 1.0

# Producción de PVWatts. Saltamos las 31 primeras líneas, que son la cabecera.
# El fichero YA es para un panel de 0,4 kW: no hay que multiplicar por 0,4.
pvwatts = pd.read_csv("data/external/pvwatts_hourly.csv", skiprows=31, encoding="utf-8-sig")
# Nos quedamos con febrero
febrero = pvwatts[pvwatts["Month"] == 2]
# Energía de un panel en cada hora, en Wh. La columna da la potencia media de la
# hora en W; durante 1 hora, W y Wh son el mismo número
sol_Wh = febrero["AC System Output (W)"].to_list()

# Perfil de 15 minutos de la estación (paso 6)
perfil = pd.read_csv(CARPETA + "/perfil_15min_" + ESTACION + ".csv", parse_dates=["inicio_paso"])
# Tabla con una fila por hora
horas = pd.DataFrame()
# Energía que gastan los patinetes: sumamos los 4 pasos de cada hora
horas["energia_patinetes_Wh"] = perfil.groupby(perfil["inicio_paso"].dt.floor("h"))["energia_Wh"].sum()
# Energía que pide la estación: algo más, por las pérdidas del cargador
horas["energia_estacion_Wh"] = horas["energia_patinetes_Wh"] / EFICIENCIA_CARGADOR
# La pasamos a una lista para recorrerla hora a hora
demanda_Wh = horas["energia_estacion_Wh"].to_list()

# Las dos listas tienen que tener las mismas horas: 28 días x 24 h = 672
if len(sol_Wh) != 672 or len(demanda_Wh) != 672:
    raise ValueError("El sol y la demanda no tienen 672 horas")


# ---------------------------------------------------------------------------
# PARTE A. CUENTA SENCILLA
# ---------------------------------------------------------------------------

# Producción de un panel en todo febrero, repartida entre 28 días y en kWh
produccion_dia_kWh = sum(sol_Wh) / 28 / 1000
# Energía del día de diseño: el percentil 95 del paso 5
p95_kWh = pd.read_csv(CARPETA + "/energia_diseno_estaciones.csv", index_col="estacion_id").loc[ESTACION, "p95_kWh"]
# Lo que tiene que dar la estación ese día, con las pérdidas del cargador
p95_estacion_kWh = p95_kWh / EFICIENCIA_CARGADOR
# Paneles necesarios, con decimales
paneles_exactos = p95_estacion_kWh / produccion_dia_kWh
# Como no se puede poner medio panel, redondeamos hacia arriba
paneles_a = math.ceil(paneles_exactos)

print("PASO 7, PARTE A. Cuenta sencilla")
print("Producción media de un panel en febrero:", round(produccion_dia_kWh, 3), "kWh/día")
print("Energía del día de diseño:", round(p95_estacion_kWh, 3), "kWh")
print("Paneles:", round(paneles_exactos, 2), "->", paneles_a)


# ---------------------------------------------------------------------------
# PARTE B. SIMULACIÓN HORA A HORA
# ---------------------------------------------------------------------------

def simular(sol, demanda, paneles, bateria_kWh, nivel_inicial):
    """Devuelve la LLP por energía en % (energía no cubierta / energía demandada)."""
    # Energía que se puede usar de la batería, en Wh
    capacidad = bateria_kWh * 1000 * DOD
    # Energía que hay guardada al empezar
    guardada = capacidad * nivel_inicial
    # Energía que no se ha podido cubrir; empieza en 0
    no_cubierta = 0
    # Recorremos las horas una a una
    for sol_hora, demanda_hora in zip(sol, demanda):
        # Lo que producen todos los paneles en esta hora
        produccion = sol_hora * paneles
        if produccion >= demanda_hora:
            # Sobra sol: se cubre la demanda y lo que sobra va a la batería,
            # con las pérdidas. Si la batería se llena, el resto se pierde
            sobra = produccion - demanda_hora
            guardada = min(guardada + sobra * EFICIENCIA_BATERIA, capacidad)
        else:
            # Falta sol: sacamos de la batería lo que se pueda
            falta = demanda_hora - produccion
            sacada = min(falta, guardada)
            guardada = guardada - sacada
            # Lo que no ha dado ni el sol ni la batería queda sin cubrir
            no_cubierta = no_cubierta + falta - sacada
    # LLP por energía, en %
    return 100 * no_cubierta / sum(demanda)


# Tabla de LLP: una fila por número de paneles y una columna por batería
llp = pd.DataFrame(index=PANELES, columns=BATERIAS_KWH, dtype=float)
# Probamos todas las combinaciones
for paneles in PANELES:
    for bateria in BATERIAS_KWH:
        llp.loc[paneles, bateria] = simular(sol_Wh, demanda_Wh, paneles, bateria, NIVEL_INICIAL)

print()
print("PARTE B. LLP por energía (%): filas = paneles, columnas = batería en kWh")
print(llp.round(2).to_string())
# Cuánto baja la LLP al añadir cada panel (puntos porcentuales)
print("Lo que baja la LLP con cada panel extra (puntos):")
print((-llp.diff()).dropna().round(2).to_string())

# Guardamos la tabla
llp.to_csv(CARPETA + "/llp_paneles_bateria_" + ESTACION + ".csv", index_label="paneles")


# ---------------------------------------------------------------------------
# ¿CUÁNTO DEPENDE EL RESULTADO DE NUESTROS SUPUESTOS? (1 panel y 4 kWh)
# ---------------------------------------------------------------------------

print()
print("Pruebas con 1 panel y 4 kWh")
# Nivel inicial de la batería: vacía, a la mitad y llena
for nivel in [0, 0.5, 1]:
    print("Batería al empezar al", round(100 * nivel), "% -> LLP",
          round(simular(sol_Wh, demanda_Wh, 1, 4, nivel), 2), "%")
# Eficiencia del cargador: valores de prueba, no son datos de ninguna fuente
for eficiencia in [0.9, 0.8, 0.7, 0.6, 0.5]:
    # Con peor cargador, la estación tiene que dar más energía
    demanda_prueba = [energia / eficiencia for energia in horas["energia_patinetes_Wh"]]
    print("Eficiencia del cargador", eficiencia, "-> LLP",
          round(simular(sol_Wh, demanda_prueba, 1, 4, NIVEL_INICIAL), 2), "% | parte A:",
          round(p95_kWh / eficiencia / produccion_dia_kWh, 2), "paneles")
# Producción de un panel en los meses con menos sol, y la parte A con cada uno
for mes, nombre, dias in [(1, "enero", 31), (12, "diciembre", 31)]:
    # Producción media diaria de ese mes, en kWh
    produccion_mes = pvwatts.loc[pvwatts["Month"] == mes, "AC System Output (W)"].sum() / dias / 1000
    print("Con el sol de", nombre + ":", round(produccion_mes, 3), "kWh/día | parte A:",
          round(p95_estacion_kWh / produccion_mes, 2), "paneles")


# ---------------------------------------------------------------------------
# GRÁFICA
# ---------------------------------------------------------------------------

# Dos gráficas, porque sin batería la LLP es unas 200 veces mayor que con ella
figura, ejes = plt.subplots(1, 2, figsize=(10, 4))
# A la izquierda, sin batería; a la derecha, con la batería más pequeña del catálogo
for eje, bateria, titulo in [(ejes[0], 0, "Sin batería"), (ejes[1], 4, "Con batería de 4 kWh (igual con 8 y 12)")]:
    # Una barra por número de paneles
    barras = eje.bar(PANELES, llp[bateria], width=0.5, color="#257de0", zorder=2)
    # Escribimos el valor encima de cada barra
    eje.bar_label(barras, fmt="%.2f %%", padding=3, color="#191919")
    # Dejamos sitio encima de las barras para los números
    eje.set_ylim(0, llp[bateria].max() * 1.15)
    # Líneas horizontales finas, por detrás de las barras
    eje.grid(axis="y", color="#e7e7e7", linewidth=0.8, zorder=0)
    # Títulos de cada gráfica
    eje.set_title(titulo, loc="left", fontsize=11)
    eje.set_xlabel("Número de paneles de 400 W")
    eje.set_ylabel("LLP por energía (%)")
    # Quitamos los bordes que no aportan nada
    eje.spines[["top", "right", "left"]].set_visible(False)
# Título general: avisa de que las dos escalas son distintas
figura.suptitle(ESTACION + ": energía no cubierta en febrero (atención: escalas verticales distintas)", x=0.01, ha="left")
# Guardamos la imagen
figura.tight_layout()
figura.savefig(CARPETA_FIGURAS + "/llp_paneles_bateria_" + ESTACION + ".png", dpi=150)
