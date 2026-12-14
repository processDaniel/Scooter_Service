# Fase 3, paso 8 - Comprobación en invierno y gráficas de E0005 para la memoria
# Antes hay que haber ejecutado 06, descargar_sol_roma.py y 07.
# Se ejecuta desde la raíz del repo:
#   .venv\Scripts\python.exe G02-P3_code/3_estaciones/09_invierno_y_graficas.py

# matplotlib: para dibujar las gráficas
import matplotlib.pyplot as plt
# pandas: para leer y escribir tablas
import pandas as pd

# ---------------------------------------------------------------------------
# DATOS DE ENTRADA
# ---------------------------------------------------------------------------

# Carpetas de resultados de la fase 3
CARPETA = "results/tables/fase3"
CARPETA_FIGURAS = "results/figures/fase3"
# Estación de diseño
ESTACION = "E0005"
# Diseño elegido: 2 paneles y batería de 4 kWh
PANELES_ELEGIDOS = 2
BATERIA_KWH = 4
# Mismos SUPUESTOS que en 08_paneles.py
DOD = 0.9
EFICIENCIA_BATERIA = 0.9
EFICIENCIA_CARGADOR = 1.0
# Energía útil de la batería, en Wh
CAPACIDAD_WH = BATERIA_KWH * 1000 * DOD
# Días que simulamos antes de cada mes, para que la batería llegue en un estado realista
DIAS_PREVIOS = 7

# Producción de un panel de 0,4 kW cada hora del año típico (8760 horas), en Wh
pvwatts = pd.read_csv("data/external/pvwatts_hourly.csv", skiprows=31, encoding="utf-8-sig")
sol_anual = pvwatts["AC System Output (W)"].to_list()

# Demanda de la estación cada hora de febrero de 2021 (672 horas), en Wh
perfil = pd.read_csv(CARPETA + "/perfil_15min_" + ESTACION + ".csv", parse_dates=["inicio_paso"])
demanda = perfil.groupby(perfil["inicio_paso"].dt.floor("h"))["energia_Wh"].sum() / EFICIENCIA_CARGADOR
demanda_febrero = demanda.to_list()


# ---------------------------------------------------------------------------
# SIMULACIÓN DE UN MES, EMPEZANDO 7 DÍAS ANTES
# ---------------------------------------------------------------------------

def simular_mes(mes, paneles, factor_demanda=1, nivel_previo=0):
    """Simula un mes y devuelve una tabla con una fila por hora de ese mes.

    factor_demanda: 1 es la demanda de febrero; 1.5 es un 50 % más.
    nivel_previo: nivel de la batería 7 días antes del mes (0 = vacía, 1 = llena).
    """
    # Primera hora del mes dentro del año (la hora 0 es el 1 de enero a las 00:00)
    primera_hora = pvwatts.index[pvwatts["Month"] == mes][0]
    # Número de horas que tiene el mes
    horas_mes = (pvwatts["Month"] == mes).sum()
    # Energía guardada al empezar los 7 días previos
    guardada = CAPACIDAD_WH * nivel_previo
    # Lista donde guardamos los resultados de cada hora
    filas = []
    # Las horas negativas son los 7 días previos; la hora 0 es la primera del mes
    for hora in range(-DIAS_PREVIOS * 24, horas_mes):
        # Sol de esa hora. El % 8760 hace que antes del 1 de enero venga el 31 de diciembre
        produccion = sol_anual[(primera_hora + hora) % 8760] * paneles
        # Demanda de febrero. El % 672 la repite: los días previos usan los 7 últimos
        # días de febrero, y los días 29, 30 y 31 usan los 3 primeros. Como febrero de
        # 2021 va de lunes a domingo, el orden de los días de la semana se mantiene
        pedida = demanda_febrero[hora % 672] * factor_demanda
        if produccion >= pedida:
            # Sobra sol: carga la batería con sus pérdidas, hasta llenarla
            guardada = min(guardada + (produccion - pedida) * EFICIENCIA_BATERIA, CAPACIDAD_WH)
            no_cubierta = 0
        else:
            # Falta sol: sacamos de la batería lo que se pueda
            sacada = min(pedida - produccion, guardada)
            guardada = guardada - sacada
            # Lo que sigue faltando queda sin cubrir
            no_cubierta = pedida - produccion - sacada
        # Los 7 días previos solo preparan la batería: no cuentan para la LLP
        if hora >= 0:
            filas.append({"hora": hora, "demanda_Wh": pedida, "produccion_Wh": produccion,
                          "bateria_Wh": guardada, "no_cubierta_Wh": no_cubierta})
    return pd.DataFrame(filas)


def calcular_llp(tabla):
    """LLP por energía, en %: energía no cubierta / energía demandada."""
    return 100 * tabla["no_cubierta_Wh"].sum() / tabla["demanda_Wh"].sum()


# ---------------------------------------------------------------------------
# 8.1 Y 8.2 LLP DE DICIEMBRE, ENERO Y FEBRERO CON 1 Y 2 PANELES
# ---------------------------------------------------------------------------

# Lista donde guardamos una fila por cada mes y número de paneles
resultados = []
for mes, nombre in [(12, "diciembre"), (1, "enero"), (2, "febrero")]:
    for paneles in [1, 2]:
        # Simulación con la demanda de febrero
        tabla = simular_mes(mes, paneles)
        # Repetimos con la batería llena 7 días antes, para ver si influye
        llp_llena = calcular_llp(simular_mes(mes, paneles, nivel_previo=1))
        # Buscamos cuánto puede crecer la demanda sin que falte energía:
        # la subimos de 1 % en 1 % hasta que aparezca el primer fallo
        crecimiento = 0
        while simular_mes(mes, paneles, 1 + (crecimiento + 1) / 100)["no_cubierta_Wh"].sum() == 0:
            crecimiento = crecimiento + 1
        # Guardamos la fila de resultados
        resultados.append({
            "mes": nombre,
            "paneles": paneles,
            "LLP_pct": calcular_llp(tabla),
            "LLP_pct_si_bateria_llena_7_dias_antes": llp_llena,
            "nivel_minimo_bateria_kWh": tabla["bateria_Wh"].min() / 1000,
            "LLP_pct_demanda_50_mas": calcular_llp(simular_mes(mes, paneles, 1.5)),
            "crecimiento_sin_fallos_pct": crecimiento,
        })

# Convertimos la lista en tabla, la mostramos y la guardamos
resultados = pd.DataFrame(resultados)
print("PASO 8. Batería de", BATERIA_KWH, "kWh y demanda de febrero")
print(resultados.round(2).to_string(index=False))
resultados.to_csv(CARPETA + "/llp_invierno_" + ESTACION + ".csv", index=False)


# ---------------------------------------------------------------------------
# 8.4 GRÁFICAS DE DOS DÍAS DE FEBRERO CON EL DISEÑO ELEGIDO
# ---------------------------------------------------------------------------

# Simulación de febrero con 2 paneles y 4 kWh
febrero = simular_mes(2, PANELES_ELEGIDOS)
# Salida y puesta del sol de cada día (USNO)
sol = pd.read_csv("data/external/sol_roma_febrero_2021.csv", index_col="dia")


def hora_decimal(texto):
    """Convierte una hora escrita en un número: "17:30" es 17.5."""
    horas, minutos = texto.split(":")
    return int(horas) + int(minutos) / 60


def dibujar_dia(numero_dia, titulo, fichero):
    """Dibuja un día: arriba, demanda y producción; abajo, energía de la batería."""
    # Filas del día: el día 1 son las horas 0 a 23, el día 2 de la 24 a la 47...
    inicio = (numero_dia - 1) * 24
    dia = febrero[(febrero["hora"] >= inicio) & (febrero["hora"] < inicio + 24)]
    # Nivel de la batería a las 00:00: el del final de la hora anterior
    nivel_inicial = febrero.loc[febrero["hora"] == inicio - 1, "bateria_Wh"].iloc[0]
    # Niveles en kWh a las 0, 1, 2... 24 h
    niveles = [nivel_inicial / 1000] + (dia["bateria_Wh"] / 1000).to_list()

    # Dos gráficas, una encima de otra, con el mismo eje de horas
    figura, (arriba, abajo) = plt.subplots(2, 1, figsize=(9, 6), sharex=True)
    # Salida y puesta del sol de ese día
    fecha = "2021-02-" + str(numero_dia).zfill(2)
    salida = hora_decimal(sol.loc[fecha, "salida"])
    puesta = hora_decimal(sol.loc[fecha, "puesta"])
    # En las dos gráficas sombreamos la noche y ponemos líneas horizontales finas
    for eje in (arriba, abajo):
        eje.axvspan(0, salida, color="#efefef", zorder=0)
        eje.axvspan(puesta, 24, color="#efefef", zorder=0)
        eje.grid(axis="y", color="#d9d9d9", linewidth=0.8, zorder=1)
        eje.spines[["top", "right", "left"]].set_visible(False)

    # Arriba: producción y demanda, constantes dentro de cada hora
    arriba.stairs(dia["produccion_Wh"], range(25), color="#f47230", linewidth=2, label="Producción solar (2 paneles)", zorder=2)
    arriba.stairs(dia["demanda_Wh"], range(25), color="#257de0", linewidth=2, label="Demanda de los patinetes", zorder=3)
    arriba.set_ylim(0, 720)
    arriba.set_ylabel("Potencia media (W)")
    arriba.legend(loc="upper left", facecolor="#efefef", edgecolor="none", framealpha=1)
    arriba.set_title(titulo, loc="left")

    # Abajo: energía guardada en la batería
    abajo.fill_between(range(25), niveles, color="#00b894", alpha=0.25, zorder=2)
    abajo.plot(range(25), niveles, color="#00b894", linewidth=2, zorder=3)
    # Línea con la capacidad útil
    abajo.axhline(CAPACIDAD_WH / 1000, color="#666666", linewidth=1.5, linestyle="--", zorder=4)
    abajo.text(0.2, CAPACIDAD_WH / 1000 + 0.08, "Capacidad útil: 3,6 kWh", color="#666666")
    abajo.set_ylim(0, 4.2)
    abajo.set_ylabel("Batería (kWh)")
    abajo.set_xlabel("Hora del día (en gris, la noche). Demanda de 2021; sol del año típico de PVWatts")
    # Eje de horas de 0 a 24, con una marca cada 2 horas
    abajo.set_xlim(0, 24)
    abajo.set_xticks(range(0, 25, 2))

    # Guardamos la imagen y cerramos la figura
    figura.tight_layout()
    figura.savefig(CARPETA_FIGURAS + "/" + fichero, dpi=150)
    plt.close(figura)
    # Resumen del día en números
    print(fecha, "| demanda", round(dia["demanda_Wh"].sum()), "Wh | producción", round(dia["produccion_Wh"].sum()),
          "Wh | batería: empieza", round(niveles[0], 2), "mínimo", round(min(niveles), 2), "acaba", round(niveles[-1], 2),
          "kWh | no cubierta", round(dia["no_cubierta_Wh"].sum()), "Wh")


print()
dibujar_dia(20, "E0005, 20 de febrero (día de diseño): 2 paneles y 4 kWh", "estacion_dia_20_" + ESTACION + ".png")
dibujar_dia(12, "E0005, 12 de febrero (noche más exigente): 2 paneles y 4 kWh", "estacion_dia_12_" + ESTACION + ".png")
