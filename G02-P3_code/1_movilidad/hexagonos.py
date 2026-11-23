"""Agregación H3 y propuesta de una estación por grupo adaptativo de nodos.

Un nodo es un extremo de viaje: las repeticiones cuentan como actividad.
La jerarquía H3 da una asignación lógica única; sus contornos entre distintas
resoluciones no están perfectamente anidados. Se cuantifica esa diferencia.
"""

from numbers import Integral

import h3
import numpy as np
import pandas as pd


def _resolucion(valor):
    if isinstance(valor, bool) or not isinstance(valor, Integral) or not 0 <= valor <= 15:
        raise ValueError("La resolución H3 debe ser un entero entre 0 y 15.")


def crear_nodos(viajes):
    """Dos filas por viaje, conservando identidad, tipo y fecha de cada extremo."""
    requeridas = {"idS", "tsO", "tsD", "latO", "lonO", "latD", "lonD"}
    if faltan := requeridas.difference(viajes.columns):
        raise ValueError(f"Faltan columnas de viajes: {sorted(faltan)}")
    if viajes.empty:
        raise ValueError("Se necesita al menos un viaje.")
    ids = viajes["viaje_id"].to_numpy() if "viaje_id" in viajes else viajes.index.to_numpy()
    if pd.Index(ids).has_duplicates or pd.isna(ids).any():
        raise ValueError("viaje_id debe identificar cada viaje sin duplicados ni nulos.")
    extremos = []
    for tipo in ("O", "D"):
        extremos.append(pd.DataFrame({
            "nodo_id": [f"{tipo}_{i}" for i in ids],
            "viaje_id": ids,
            "idS": viajes["idS"].to_numpy(),
            "tipo": tipo,
            "instante": viajes[f"ts{tipo}"].to_numpy(),
            "lat": viajes[f"lat{tipo}"].to_numpy(dtype=float),
            "lon": viajes[f"lon{tipo}"].to_numpy(dtype=float),
        }))
    nodos = pd.concat(extremos, ignore_index=True)
    _validar_nodos(nodos)
    return nodos


def _validar_nodos(nodos):
    requeridas = {"nodo_id", "viaje_id", "idS", "tipo", "lat", "lon"}
    if faltan := requeridas.difference(nodos.columns):
        raise ValueError(f"Faltan columnas de nodos: {sorted(faltan)}")
    if nodos.empty or nodos.nodo_id.isna().any() or nodos.nodo_id.duplicated().any():
        raise ValueError("Los nodos deben ser no vacíos y tener identificadores únicos.")
    coordenadas = nodos[["lat", "lon"]].to_numpy(dtype=float)
    if (not np.isfinite(coordenadas).all()
            or (np.abs(coordenadas[:, 0]) > 90).any()
            or (np.abs(coordenadas[:, 1]) > 180).any()):
        raise ValueError("Coordenadas no finitas o fuera de rango.")
    if not nodos.tipo.isin(["O", "D"]).all() or nodos.idS.isna().any():
        raise ValueError("Cada nodo necesita un patinete y tipo O o D.")


def distancias_m(lat1, lon1, lat2, lon2):
    """Distancia de gran círculo en metros, con broadcasting de NumPy."""
    lat1, lon1, lat2, lon2 = [np.radians(np.asarray(x, dtype=float))
                            for x in (lat1, lon1, lat2, lon2)]
    a = (np.sin((lat2 - lat1) / 2) ** 2
         + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2)
    return 2 * 6_371_000 * np.arcsin(np.sqrt(np.clip(a, 0, 1)))


def _indexar(nodos, resolucion):
    # Evita repetir el cálculo cuando hay coordenadas idénticas.
    pares = list(zip(nodos.lat, nodos.lon))
    cache = {p: h3.latlng_to_cell(*p, resolucion) for p in dict.fromkeys(pares)}
    return np.array([cache[p] for p in pares], dtype=object)


def _grupos(celdas, posiciones):
    serie = pd.Series(celdas, index=posiciones)
    return [(str(celda), grupo.index.to_numpy())
            for celda, grupo in serie.groupby(serie, sort=True)]


def _estadisticas(grupo, celda):
    area = float(h3.cell_area(celda, unit="m^2"))
    lat, lon = h3.cell_to_latlng(celda)
    salidas = int(grupo.tipo.eq("O").sum())
    llegadas = int(grupo.tipo.eq("D").sum())
    return {
        "celda_h3": celda,
        "resolucion": h3.get_resolution(celda),
        "salidas": salidas,
        "llegadas": llegadas,
        "total": len(grupo),
        "balance": llegadas - salidas,
        "patinetes_distintos": int(grupo.idS.nunique()),
        "area_m2": area,
        "lado_equivalente_m": float(np.sqrt(2 * area / (3 * np.sqrt(3)))),
        "densidad_nodos_km2": len(grupo) / (area / 1_000_000),
        "lat": lat,
        "lon": lon,
    }


def agregar_hexagonos(nodos, resolucion=9):
    """Malla de resolución fija para describir la actividad del EDA."""
    _validar_nodos(nodos)
    _resolucion(resolucion)
    base = nodos.reset_index(drop=True)
    celdas = _indexar(base, resolucion)
    registros = [_estadisticas(base.iloc[pos], celda)
                 for celda, pos in _grupos(celdas, np.arange(len(base)))]
    return (pd.DataFrame(registros).sort_values(["total", "celda_h3"], ascending=[False, True])
            .reset_index(drop=True))


def hexagonos_adaptativos(nodos, umbral=250, res_min=7, res_max=13, compactar=True):
    """Devuelve estaciones y asignaciones sin perder ni duplicar nodos.

    Se divide una celda si supera el umbral. Si solo tiene un hijo ocupado,
    se compacta hasta que los nodos se separen o se alcance res_max: así un
    grupo muy concentrado no conserva innecesariamente un hexágono grande.
    El umbral es un máximo objetivo, no un mínimo ni una capacidad de anclajes.
    A res_max pueden persistir excesos, que quedan marcados en el resultado.
    """
    _validar_nodos(nodos)
    _resolucion(res_min)
    _resolucion(res_max)
    if res_min > res_max:
        raise ValueError("res_min no puede superar res_max.")
    if isinstance(umbral, bool) or not isinstance(umbral, Integral) or umbral < 1:
        raise ValueError("El umbral de nodos debe ser un entero positivo.")
    base = nodos.reset_index(drop=True).copy()
    finas = _indexar(base, res_max)
    unicas = sorted(set(finas))
    niveles = {}
    for res in range(res_min, res_max + 1):
        padres = {c: h3.cell_to_parent(c, res) for c in unicas}
        niveles[res] = np.array([padres[c] for c in finas], dtype=object)

    pendientes = [(c, pos, res_min)
                  for c, pos in _grupos(niveles[res_min], np.arange(len(base)))]
    hojas = []
    while pendientes:
        celda, posiciones, res = pendientes.pop()
        if res < res_max:
            hijos = _grupos(niveles[res + 1][posiciones], posiciones)
            if len(posiciones) > umbral or (compactar and len(hijos) == 1):
                pendientes.extend((hijo, pos, res + 1) for hijo, pos in hijos)
                continue
        hojas.append((celda, posiciones))

    asignada = np.empty(len(base), dtype=object)
    registros = []
    for celda, posiciones in hojas:
        grupo = base.iloc[posiciones]
        registro = _estadisticas(grupo, celda)
        # Punto observado más próximo al centroide de la actividad (aproximación
        # local para Roma); no supone que el emplazamiento esté autorizado.
        d = distancias_m(grupo.lat, grupo.lon, grupo.lat.mean(), grupo.lon.mean())
        candidato = grupo.iloc[int(np.argmin(d))]
        res = registro["resolucion"]
        fuera = sum(h3.latlng_to_cell(la, lo, res) != celda
                    for la, lo in zip(grupo.lat, grupo.lon))
        registro.update({
            "estacion_lat": float(candidato.lat),
            "estacion_lon": float(candidato.lon),
            "nodo_candidato": candidato.nodo_id,
            "supera_umbral": len(grupo) > umbral,
            "nodos_fuera_contorno": fuera,
        })
        registros.append(registro)
        asignada[posiciones] = celda

    estaciones = (pd.DataFrame(registros)
                  .sort_values(["total", "celda_h3"], ascending=[False, True])
                  .reset_index(drop=True))
    estaciones.insert(0, "estacion_id", [f"E{i:04d}" for i in range(1, len(estaciones) + 1)])
    por_celda = estaciones.set_index("celda_h3")
    base["celda_h3"] = asignada
    for campo in ("estacion_id", "resolucion", "estacion_lat", "estacion_lon"):
        base[campo] = base.celda_h3.map(por_celda[campo])
    base["distancia_estacion_m"] = distancias_m(
        base.lat, base.lon, base.estacion_lat, base.estacion_lon)
    distancias = base.groupby("estacion_id").distancia_estacion_m
    for campo, valores in {
        "distancia_media_m": distancias.mean(),
        "distancia_p95_m": distancias.quantile(0.95),
        "distancia_max_m": distancias.max(),
    }.items():
        estaciones[campo] = estaciones.estacion_id.map(valores)
    return estaciones, base


def geojson_hexagonos(tabla):
    """Contornos nominales H3, en el orden longitud/latitud de GeoJSON."""
    features = []
    for fila in tabla.to_dict(orient="records"):
        frontera = [[float(lon), float(lat)]
                    for lat, lon in h3.cell_to_boundary(fila["celda_h3"])]
        frontera.append(frontera[0])
        props = {k: (v.item() if isinstance(v, np.generic) else v) for k, v in fila.items()}
        features.append({
            "type": "Feature", "id": fila["celda_h3"], "properties": props,
            "geometry": {"type": "Polygon", "coordinates": [frontera]},
        })
    return {"type": "FeatureCollection", "features": features}
