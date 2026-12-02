import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

# ---------- 0. Cargar datos ----------
viajes = pd.read_csv("rome_u_journeys.csv")
viajes["tsO"] = pd.to_datetime(viajes["tsO"], format="%d/%m/%Y %H:%M:%S")
viajes["tsD"] = pd.to_datetime(viajes["tsD"], format="%d/%m/%Y %H:%M:%S")

# limpieza: viajes de 1 min a 3 h, de al menos 100 m y a menos de 30 km/h
viajes = viajes[(viajes.tt >= 60) & (viajes.tt <= 3 * 3600) &
                (viajes.dis >= 100) & (viajes.vel <= 30)]

estaciones = pd.read_csv("estaciones.txt", sep=r"[\s,]+", engine="python",
                         names=["estacion", "lat", "lon"])


viajes = pd.read_csv("data/raw/rome_u_journeys.csv")
estaciones = pd.read_csv("results/tables/ubicacion_estaciones/coordenadas_estaciones.csv")
print(estaciones.head())
print(estaciones.columns)


# ---------- 1. Estación más cercana a origen y destino ----------
# pasamos lat/lon a metros para que la distancia sea real
def a_metros(lat, lon):
    lat0 = np.radians(41.9)                       # latitud de Roma
    x = np.radians(lon) * 6371000 * np.cos(lat0)
    y = np.radians(lat) * 6371000
    return np.column_stack([x, y])

arbol = cKDTree(a_metros(estaciones.lat, estaciones.lon))
_, viajes["estO"] = arbol.query(a_metros(viajes.latO, viajes.lonO))
_, viajes["estD"] = arbol.query(a_metros(viajes.latD, viajes.lonD))

# ---------- 2. Cada viaje = dos movimientos ----------
salidas = pd.DataFrame({"t": viajes.tsO, "est": viajes.estO, "d": -1})
llegadas = pd.DataFrame({"t": viajes.tsD, "est": viajes.estD, "d": +1})
ev = pd.concat([salidas, llegadas]).sort_values("t")

# el día va de 4:00 a 4:00 (reequilibrado nocturno)
ev["dia"] = (ev.t - pd.Timedelta(hours=4)).dt.normalize()
ev["dia"] = ev["dia"].clip(lower=ev.t.min().normalize())   # lo de antes de las 4:00 del día 1 cuenta como día 1

# ---------- 3. Sumatorio acumulado por estación y día ----------
ev["N"] = ev.groupby(["est", "dia"])["d"].cumsum()

# ---------- 4. Mínimo y máximo de cada día ----------
dia = ev.groupby(["est", "dia"])["N"].agg(minN="min", maxN="max")

# los días sin viajes en una estación cuentan como 0
todas = pd.MultiIndex.from_product([range(len(estaciones)), ev.dia.unique()],
                                   names=["est", "dia"])
dia = dia.reindex(todas, fill_value=0)

dia["patinetes"] = (-dia.minN).clip(lower=0)

# ---------- 5. Percentil 90 entre días ----------
pat = np.ceil(dia.groupby("est")["patinetes"].quantile(0.9))
dia["ocupacion"] = dia.index.get_level_values("est").map(pat) + dia.maxN.clip(lower=0)
anc = np.ceil(dia.groupby("est")["ocupacion"].quantile(0.9))

anc = np.maximum(anc, pat + 1)        # siempre un hueco libre para devolver
anc = np.ceil(anc * 1.15)             # 15 % de margen por averías
anc = np.maximum(anc, 4)              # mínimo físico de 4 anclajes

# ---------- 6. Totales ----------
resultado = estaciones.copy()
resultado["patinetes"] = pat.values.astype(int)
resultado["anclajes"] = anc.values.astype(int)
resultado.to_csv("resultado_estaciones.csv", index=False)

print("Flota total:", int(np.ceil(pat.sum() * 1.05)))
print("Anclajes totales:", int(anc.sum()))
print("Media de anclajes por estación:", round(anc.mean(), 1))