# Descarga la hora de salida y de puesta del sol en Roma para cada día de febrero de 2021.
# Fuente: Observatorio Naval de EE. UU. (USNO), servicio "Rise/Set/Transit Times".
#   Para comprobar un día a mano, abre en el navegador:
#   https://aa.usno.navy.mil/api/rstt/oneday?date=2021-02-20&coords=41.90,12.50&tz=1
# Solo hay que ejecutarlo una vez, desde la raíz del repo:
#   .venv\Scripts\python.exe G02-P3_code/3_estaciones/descargar_sol_roma.py

# pandas: para crear y guardar la tabla
import pandas as pd
# requests: para pedir los datos a la web
import requests

# Dirección del servicio del USNO
URL = "https://aa.usno.navy.mil/api/rstt/oneday"
# Latitud y longitud del centro de Roma
COORDENADAS = "41.90,12.50"
# Roma en febrero va una hora por delante de UTC (horario de invierno)
ZONA_HORARIA = 1

# Lista donde guardamos una fila por día
filas = []
# Recorremos los 28 días de febrero de 2021
for dia in pd.date_range("2021-02-01", "2021-02-28"):
    # Escribimos la fecha como texto, por ejemplo 2021-02-01
    fecha = dia.strftime("%Y-%m-%d")
    # Pedimos los datos de ese día
    respuesta = requests.get(URL, params={"date": fecha, "coords": COORDENADAS, "tz": ZONA_HORARIA}, timeout=60)
    # Si la web devuelve un error, paramos aquí
    respuesta.raise_for_status()
    # Nos quedamos con la lista de sucesos del sol (alba, salida, mediodía, puesta...)
    sucesos = respuesta.json()["properties"]["data"]["sundata"]
    # La convertimos en un diccionario: nombre del suceso -> hora
    horas = {suceso["phen"]: suceso["time"] for suceso in sucesos}
    # "Rise" es la salida del sol y "Set" es la puesta
    filas.append({"dia": fecha, "salida": horas["Rise"], "puesta": horas["Set"]})

# Guardamos la tabla junto al resto de fuentes externas
pd.DataFrame(filas).to_csv("data/external/sol_roma_febrero_2021.csv", index=False)
print("Guardados", len(filas), "días")
