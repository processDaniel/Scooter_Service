# Fase 3, paso 6 - Perfil horario: a qué horas necesita la energía la estación de diseño
# Antes hay que haber ejecutado 06_energia_estaciones.py y descargar_sol_roma.py.
# Se ejecuta desde la raíz del repo:
#   .venv\Scripts\python.exe G02-P3_code/3_estaciones/07_perfil_horario.py

# os: para crear la carpeta de las gráficas
import os
# matplotlib: para dibujar las gráficas
import matplotlib.pyplot as plt
# pandas: para leer y escribir tablas
import pandas as pd

# ---------------------------------------------------------------------------
# DATOS DE ENTRADA
# ---------------------------------------------------------------------------

# Carpeta de resultados de la fase 3 y carpeta para las gráficas
CARPETA = "results/tables/fase3"
CARPETA_FIGURAS = "results/figures/fase3"

# Estación de diseño: la del percentil 95 más alto (paso 5)
ESTACION = "E0005"
# Capacidad de la batería del patinete, en Wh (enunciado, p. 6)
BATERIA_WH = 576
# Horas que tarda en cargarse entera (enunciado, p. 6)
HORAS_CARGA = 7
# Potencia de carga de un patinete: 576 / 7 = 82,3 W.
# SUPUESTO: es constante durante toda la carga
POTENCIA_W = BATERIA_WH / HORAS_CARGA

# Duración de cada paso de tiempo
PASO = pd.to_timedelta("15min")
# Lo que dura un paso, en horas: hace falta para pasar de W a Wh
PASO_HORAS = 0.25

# Leemos los viajes con su estación de destino (paso 1)
viajes = pd.read_csv(CARPETA + "/viajes_estacion_destino.csv", parse_dates=["tsD"])
# Nos quedamos con los que llegan a la estación de diseño
viajes = viajes[viajes["estacionD"] == ESTACION].copy()


# ---------------------------------------------------------------------------
# 6.1 CUÁNDO EMPIEZA Y CUÁNDO ACABA CADA CARGA
# ---------------------------------------------------------------------------

# La carga empieza cuando el patinete llega y se ancla
viajes["inicio"] = viajes["tsD"]
# Duración en horas = energía gastada en el viaje / potencia de carga
viajes["duracion_h"] = viajes["consumo_Wh"] / POTENCIA_W
# La carga acaba cuando ha pasado esa duración
viajes["fin"] = viajes["inicio"] + pd.to_timedelta(viajes["duracion_h"], unit="h")


# ---------------------------------------------------------------------------
# 6.2 POTENCIA DE LA ESTACIÓN CADA 15 MINUTOS
# ---------------------------------------------------------------------------

# Todos los pasos de febrero: del día 1 a las 00:00 al día 28 a las 23:45
pasos = pd.date_range("2021-02-01 00:00", "2021-02-28 23:45", freq=PASO)
# Energía pedida en cada paso, en Wh; al principio es 0 en todos
energia_Wh = pd.Series(0.0, index=pasos)

# Recorremos las cargas una a una
for viaje in viajes.itertuples():
    # Paso en el que empieza la carga: la hora de llegada redondeada hacia abajo
    paso = viaje.inicio.floor(PASO)
    # Avanzamos de 15 en 15 minutos hasta que la carga termina
    while paso < viaje.fin:
        # Dentro de este paso, la carga empieza en lo más tardío de los dos...
        desde = max(viaje.inicio, paso)
        # ...y acaba en lo más temprano de los dos
        hasta = min(viaje.fin, paso + PASO)
        # Horas que el patinete ha estado cargando dentro de este paso
        horas = (hasta - desde).total_seconds() / 3600
        # Energía = potencia x tiempo; se suma a la de los demás patinetes
        energia_Wh[paso] += POTENCIA_W * horas
        # Pasamos a los 15 minutos siguientes
        paso = paso + PASO

# Tabla del perfil: una fila por cada 15 minutos
perfil = pd.DataFrame({"energia_Wh": energia_Wh})
# Potencia media del paso = energía / tiempo
perfil["potencia_W"] = perfil["energia_Wh"] / PASO_HORAS


# ---------------------------------------------------------------------------
# 6.3 CUÁNTOS PATINETES CARGAN A LA VEZ
# ---------------------------------------------------------------------------

# El número de patinetes solo puede subir cuando llega uno, así que basta con
# contar los que están cargando en el momento de cada llegada
cargando_a_la_vez = []
for llegada in viajes["inicio"]:
    # Están cargando los que ya han empezado y todavía no han terminado
    cargando = (viajes["inicio"] <= llegada) & (viajes["fin"] > llegada)
    # Guardamos cuántos son
    cargando_a_la_vez.append(cargando.sum())
# Añadimos la cuenta a cada llegada
viajes["cargando_a_la_vez"] = cargando_a_la_vez
# Nos quedamos con el valor más alto del mes
maximo_patinetes = viajes["cargando_a_la_vez"].max()
# Y con los momentos en los que ocurre
momentos_maximo = viajes.loc[viajes["cargando_a_la_vez"] == maximo_patinetes, "inicio"]


# ---------------------------------------------------------------------------
# 6.4 DE DÍA O DE NOCHE
# ---------------------------------------------------------------------------

# Salida y puesta del sol en Roma cada día de febrero de 2021 (fuente: USNO)
sol = pd.read_csv("data/external/sol_roma_febrero_2021.csv")
# Juntamos el día y la hora para tener la fecha completa
sol["salida"] = pd.to_datetime(sol["dia"] + " " + sol["salida"])
sol["puesta"] = pd.to_datetime(sol["dia"] + " " + sol["puesta"])
# Usamos el día como índice para poder buscarlo
sol = sol.set_index("dia")

# Día al que pertenece cada paso, como texto
perfil["dia"] = perfil.index.strftime("%Y-%m-%d")
# Punto central de cada paso: decide si los 15 minutos cuentan como día o noche
centro = perfil.index + PASO / 2
# Es de día si el centro cae entre la salida y la puesta del sol de ese día
perfil["es_de_dia"] = (centro >= perfil["dia"].map(sol["salida"])) & (centro < perfil["dia"].map(sol["puesta"]))

# Energía total del mes, y la parte que se pide de día y de noche
total_Wh = perfil["energia_Wh"].sum()
dia_Wh = perfil.loc[perfil["es_de_dia"], "energia_Wh"].sum()
noche_Wh = perfil.loc[~perfil["es_de_dia"], "energia_Wh"].sum()


# ---------------------------------------------------------------------------
# 6.5 COMPROBACIÓN CON LA TABLA DEL PASO 3
# ---------------------------------------------------------------------------

# Leemos la tabla estación x día y sumamos la fila de la estación, en Wh
tabla = pd.read_csv(CARPETA + "/energia_estacion_dia_kWh.csv", index_col="estacion_id")
tabla_Wh = tabla.loc[ESTACION].sum() * 1000
# Diferencia entre las dos sumas, sin signo
diferencia_Wh = abs(total_Wh - tabla_Wh)
# Admitimos una milésima de Wh, por el redondeo de decimales del ordenador
if diferencia_Wh > 0.001:
    raise ValueError("La energía del perfil no coincide con la de la tabla del paso 3")


# ---------------------------------------------------------------------------
# 6.6 DÍA DE DISEÑO
# ---------------------------------------------------------------------------

# Percentil 95 de la estación, calculado en el paso 5
p95 = pd.read_csv(CARPETA + "/energia_diseno_estaciones.csv", index_col="estacion_id").loc[ESTACION, "p95_kWh"]
# El p95 es un cálculo y no un día real: elegimos el día real más parecido
DIA_DISENO = (tabla.loc[ESTACION] - p95).abs().idxmin()


# ---------------------------------------------------------------------------
# RESULTADOS
# ---------------------------------------------------------------------------

print("PASO 6. Perfil horario de", ESTACION)
print("Potencia de carga de un patinete:", round(POTENCIA_W, 1), "W")
print("Cargas en el mes:", len(viajes))
print("Duración de una carga (min): media", round(viajes["duracion_h"].mean() * 60, 1),
      "| mediana", round(viajes["duracion_h"].median() * 60, 1),
      "| máxima", round(viajes["duracion_h"].max() * 60, 1))
print("Máximo de patinetes cargando a la vez:", maximo_patinetes, "=", round(maximo_patinetes * POTENCIA_W), "W")
print("Momentos en los que ocurre:", list(momentos_maximo.astype(str)))
print("Potencia media más alta en un paso de 15 min:", round(perfil["potencia_W"].max()), "W, el", perfil["potencia_W"].idxmax())
print("Energía de día: ", round(dia_Wh / 1000, 3), "kWh =", round(100 * dia_Wh / total_Wh, 1), "%")
print("Energía de noche:", round(noche_Wh / 1000, 3), "kWh =", round(100 * noche_Wh / total_Wh, 1), "%")
print("Comprobación: perfil", round(total_Wh / 1000, 6), "kWh | tabla del paso 3", round(tabla_Wh / 1000, 6),
      "kWh | diferencia", diferencia_Wh, "Wh")
print("Día de diseño:", DIA_DISENO, "con", round(tabla.loc[ESTACION, DIA_DISENO], 3), "kWh (p95 =", round(p95, 3), "kWh)")

# Guardamos el perfil completo
perfil[["potencia_W", "energia_Wh", "es_de_dia"]].to_csv(CARPETA + "/perfil_15min_" + ESTACION + ".csv", index_label="inicio_paso")


# ---------------------------------------------------------------------------
# GRÁFICAS
# ---------------------------------------------------------------------------

def hora_decimal(fecha):
    """Convierte una hora en un número: las 17:30 son 17.5."""
    return fecha.hour + fecha.minute / 60


def dibujar(horas, potencias, ancho, salida, puesta, titulo, fichero):
    """Dibuja barras de potencia a lo largo del día, con la noche sombreada en gris."""
    # Creamos la figura y sus ejes
    figura, ejes = plt.subplots(figsize=(9, 4))
    # Sombreamos la noche: desde las 0 h hasta la salida y desde la puesta hasta las 24 h
    ejes.axvspan(0, salida, color="#efefef", zorder=0)
    ejes.axvspan(puesta, 24, color="#efefef", zorder=0)
    # Líneas horizontales finas, por detrás de las barras
    ejes.grid(axis="y", color="#d9d9d9", linewidth=0.8, zorder=1)
    # Una barra por cada tramo; align="edge" la coloca desde el inicio del tramo
    ejes.bar(horas, potencias, width=ancho, align="edge", color="#257de0", edgecolor="white", linewidth=0.8, zorder=2)
    # Dejamos un poco de sitio encima de las barras para los textos
    techo = max(potencias) * 1.2
    ejes.set_ylim(0, techo)
    # Escribimos qué zona es noche y cuál es día
    ejes.text(salida / 2, techo * 0.93, "Noche", ha="center", color="#666666")
    ejes.text((salida + puesta) / 2, techo * 0.93, "Día", ha="center", color="#666666")
    ejes.text((puesta + 24) / 2, techo * 0.93, "Noche", ha="center", color="#666666")
    # Eje horizontal de 0 a 24 h, con una marca cada 2 horas
    ejes.set_xlim(0, 24)
    ejes.set_xticks(range(0, 25, 2))
    # Títulos
    ejes.set_xlabel("Hora del día")
    ejes.set_ylabel("Potencia (W)")
    ejes.set_title(titulo, loc="left")
    # Quitamos los bordes que no aportan nada
    ejes.spines[["top", "right", "left"]].set_visible(False)
    # Guardamos la imagen y cerramos la figura
    figura.tight_layout()
    figura.savefig(CARPETA_FIGURAS + "/" + fichero, dpi=150)
    plt.close(figura)


# Creamos la carpeta de las gráficas si no existe
os.makedirs(CARPETA_FIGURAS, exist_ok=True)

# Gráfica 1: potencia media de cada hora del día, con los 28 días de febrero
perfil_medio = perfil.groupby(perfil.index.hour)["potencia_W"].mean()
# Para sombrear la noche usamos la salida y la puesta medias del mes
salida_media = sol["salida"].apply(hora_decimal).mean()
puesta_media = sol["puesta"].apply(hora_decimal).mean()
dibujar(perfil_medio.index, perfil_medio, 1, salida_media, puesta_media,
        ESTACION + ": potencia media por hora del día, febrero de 2021", "perfil_medio_" + ESTACION + ".png")
print()
print("Potencia media por hora del día (W):")
print(perfil_medio.round(1).to_string())

# Gráfica 2: el día de diseño, en pasos de 15 minutos
perfil_diseno = perfil[perfil["dia"] == DIA_DISENO]
# Hora de inicio de cada paso, como número
horas_diseno = [hora_decimal(paso) for paso in perfil_diseno.index]
dibujar(horas_diseno, perfil_diseno["potencia_W"], PASO_HORAS,
        hora_decimal(sol.loc[DIA_DISENO, "salida"]), hora_decimal(sol.loc[DIA_DISENO, "puesta"]),
        ESTACION + ": potencia cada 15 minutos el día de diseño (" + DIA_DISENO + ")", "perfil_dia_diseno_" + ESTACION + ".png")
# Parte de la energía de ese día que se pide de noche
noche_diseno = perfil_diseno.loc[~perfil_diseno["es_de_dia"], "energia_Wh"].sum()
print("Día de diseño: pide", round(perfil_diseno["energia_Wh"].sum()), "Wh, de noche",
      round(100 * noche_diseno / perfil_diseno["energia_Wh"].sum(), 1), "%")
