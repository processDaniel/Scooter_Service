"""Ubicación de estaciones por cobertura a pie (LSCP).

Problema: elegir el menor número de estaciones para que un porcentaje objetivo
de los orígenes y destinos tenga una estación a menos de R metros a pie.

Pasos:
1. Proyectar las coordenadas a metros (aproximación plana, válida en una ciudad).
2. Agrupar los orígenes y destinos en celdas cuadradas:
   - celdas de 50 m = candidatos a estación, cada uno en el punto observado más
     cercano al centro de su actividad (un sitio por el que ya pasan patinetes);
   - celdas de 10 m = zonas de demanda, con su número de orígenes y destinos.
     Son tan pequeñas que medir la distancia desde su centro casi no cambia nada.
3. Resolver el LSCP con el algoritmo voraz: añadir cada vez el candidato que
   cubre más demanda todavía sin cubrir, hasta llegar al objetivo; después se
   quitan las estaciones que sobran. Es una heurística, no el óptimo exacto.
4. Asignar cada origen y destino a su estación más cercana.
"""

import numpy as np
import pandas as pd

M_POR_GRADO_LAT = 110_540


def proyectar(lat, lon, lat0, lon0):
    """Coordenadas en metros respecto a (lat0, lon0)."""
    x = (np.asarray(lon, dtype=float) - lon0) * np.cos(np.radians(lat0)) * 111_320
    y = (np.asarray(lat, dtype=float) - lat0) * M_POR_GRADO_LAT
    return x, y


def agrupar(nodos, lado_m):
    """Celdas cuadradas con actividad: peso, centro y punto candidato a estación.

    nodos: columnas x, y (metros), lat, lon. Devuelve una fila por celda con el
    número de nodos (nodos), el centro de su actividad (x, y) y el punto observado
    más cercano a ese centro (cand_x, cand_y, cand_lat, cand_lon).
    """
    if lado_m <= 0:
        raise ValueError("El lado de la celda debe ser positivo.")
    n = nodos.assign(cx=np.floor(nodos.x / lado_m).astype(int),
                     cy=np.floor(nodos.y / lado_m).astype(int))
    n["celda"] = n.cx.astype(str) + "_" + n.cy.astype(str)
    centro = n.groupby("celda")[["x", "y"]].transform("mean")
    n["d_centro"] = np.hypot(n.x - centro.x, n.y - centro.y)
    candidato = n.loc[n.groupby("celda").d_centro.idxmin()].set_index("celda")
    celdas = n.groupby("celda").agg(nodos=("x", "size"), x=("x", "mean"), y=("y", "mean"))
    celdas["cand_x"] = candidato.x
    celdas["cand_y"] = candidato.y
    celdas["cand_lat"] = candidato.lat
    celdas["cand_lon"] = candidato.lon
    return celdas.reset_index()


def pares_cobertura(candidatos, demanda, radio_m, bloque=200):
    """Pares (índice de candidato, índice de zona de demanda) a menos de radio_m.

    Se calcula por bloques de candidatos para no crear la matriz completa.
    """
    cx, cy = candidatos.cand_x.to_numpy(), candidatos.cand_y.to_numpy()
    dx, dy = demanda.x.to_numpy(), demanda.y.to_numpy()
    lista_c, lista_d = [], []
    for a in range(0, len(cx), bloque):
        d2 = (cx[a:a + bloque, None] - dx[None]) ** 2 + (cy[a:a + bloque, None] - dy[None]) ** 2
        i, j = np.nonzero(d2 <= radio_m ** 2)
        lista_c.append((i + a).astype(np.int32))
        lista_d.append(j.astype(np.int32))
    return np.concatenate(lista_c), np.concatenate(lista_d)


def lscp_voraz(pesos, candidatos, demandas, objetivo_pct=100.0):
    """Estaciones elegidas y curva de cobertura del algoritmo voraz.

    pesos: orígenes y destinos de cada zona de demanda.
    candidatos, demandas: pares de pares_cobertura.
    Devuelve la lista de candidatos elegidos (en orden) y la cobertura acumulada
    (%) tras añadir cada uno. Se detiene al alcanzar objetivo_pct.
    """
    if not 0 < objetivo_pct <= 100:
        raise ValueError("El objetivo de cobertura debe estar en (0, 100].")
    pesos = np.asarray(pesos, dtype=float)
    cubierta = np.zeros(len(pesos), dtype=bool)
    total = pesos.sum()
    n_candidatos = int(candidatos.max()) + 1
    elegidas, curva = [], []
    while 100 * pesos[cubierta].sum() / total < objetivo_pct - 1e-9:
        ganancia = np.bincount(candidatos, weights=pesos[demandas] * ~cubierta[demandas],
                               minlength=n_candidatos)
        mejor = int(np.argmax(ganancia))
        if ganancia[mejor] <= 0:
            break
        elegidas.append(mejor)
        cubierta[demandas[candidatos == mejor]] = True
        curva.append(100 * pesos[cubierta].sum() / total)
    return elegidas, np.array(curva)


def cobertura_pct(pesos, candidatos, demandas, elegidas):
    """Porcentaje de la demanda a menos del radio de alguna estación elegida."""
    pesos = np.asarray(pesos, dtype=float)
    cubierta = np.zeros(len(pesos), dtype=bool)
    cubierta[demandas[np.isin(candidatos, elegidas)]] = True
    return 100 * pesos[cubierta].sum() / pesos.sum()


def quitar_redundantes(pesos, candidatos, demandas, elegidas, objetivo_pct):
    """Quita estaciones mientras se siga cumpliendo el objetivo.

    Se prueban primero las que cubren menos demanda en exclusiva.
    """
    elegidas = list(elegidas)
    pesos = np.asarray(pesos, dtype=float)
    cambio = True
    while cambio:
        cambio = False
        # Cuántas estaciones elegidas cubren cada zona de demanda
        veces = np.bincount(demandas[np.isin(candidatos, elegidas)], minlength=len(pesos))
        exclusiva = {}
        for c in elegidas:
            suyas = demandas[candidatos == c]
            exclusiva[c] = pesos[suyas[veces[suyas] == 1]].sum()
        for c in sorted(elegidas, key=exclusiva.get):
            resto = [e for e in elegidas if e != c]
            if resto and cobertura_pct(pesos, candidatos, demandas, resto) >= objetivo_pct - 1e-9:
                elegidas = resto
                cambio = True
                break
    return elegidas


def ubicar_estaciones(nodos, candidatos, demanda, radio_m, objetivo_pct):
    """LSCP completo para un radio: estaciones elegidas y asignación de cada nodo.

    nodos: x, y, tipo (O/D) de cada extremo de viaje. candidatos y demanda: celdas
    de agrupar(). Las estaciones se numeran E0001, E0002... de mayor a menor
    actividad, como en el notebook 02.
    """
    pares_c, pares_d = pares_cobertura(candidatos, demanda, radio_m)
    elegidas, _ = lscp_voraz(demanda.nodos, pares_c, pares_d, objetivo_pct)
    elegidas = quitar_redundantes(demanda.nodos, pares_c, pares_d, elegidas, objetivo_pct)
    estaciones = pd.DataFrame({
        "estacion_id": np.arange(len(elegidas)),
        "celda": candidatos.celda.to_numpy()[elegidas],
        "x": candidatos.cand_x.to_numpy()[elegidas], "y": candidatos.cand_y.to_numpy()[elegidas],
        "estacion_lat": candidatos.cand_lat.to_numpy()[elegidas],
        "estacion_lon": candidatos.cand_lon.to_numpy()[elegidas],
    })
    asignaciones = nodos.copy()
    asignaciones["estacion_id"], asignaciones["distancia_estacion_m"] = asignar(nodos, estaciones)

    # Actividad de cada estación y numeración por actividad
    conteo = asignaciones.groupby(["estacion_id", "tipo"]).size().unstack(fill_value=0)
    estaciones["salidas"] = estaciones.estacion_id.map(conteo.get("O")).fillna(0).astype(int)
    estaciones["llegadas"] = estaciones.estacion_id.map(conteo.get("D")).fillna(0).astype(int)
    estaciones["total"] = estaciones.salidas + estaciones.llegadas
    estaciones["balance"] = estaciones.llegadas - estaciones.salidas
    distancias = asignaciones.groupby("estacion_id").distancia_estacion_m
    estaciones["distancia_media_m"] = estaciones.estacion_id.map(distancias.mean())
    estaciones["distancia_p95_m"] = estaciones.estacion_id.map(distancias.quantile(0.95))
    estaciones = estaciones.sort_values(["total", "celda"], ascending=[False, True]).reset_index(drop=True)
    nuevos = {viejo: f"E{i:04d}" for i, viejo in enumerate(estaciones.estacion_id, start=1)}
    estaciones["estacion_id"] = estaciones.estacion_id.map(nuevos)
    asignaciones["estacion_id"] = asignaciones.estacion_id.map(nuevos)
    return estaciones, asignaciones


def asignar(nodos, estaciones):
    """Estación más cercana y distancia (m) de cada nodo.

    estaciones: columnas estacion_id, x, y.
    """
    ex, ey = estaciones.x.to_numpy(), estaciones.y.to_numpy()
    mas_cercana = np.empty(len(nodos), dtype=int)
    distancia = np.empty(len(nodos))
    nx, ny = nodos.x.to_numpy(), nodos.y.to_numpy()
    for a in range(0, len(nx), 5000):
        d = np.hypot(nx[a:a + 5000, None] - ex[None], ny[a:a + 5000, None] - ey[None])
        mas_cercana[a:a + 5000] = d.argmin(axis=1)
        distancia[a:a + 5000] = d.min(axis=1)
    return estaciones.estacion_id.to_numpy()[mas_cercana], distancia
