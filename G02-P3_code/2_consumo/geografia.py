"""Red OSM dirigida y perfiles del DEM público Mapzen Skadi, sin API key."""

from functools import lru_cache
from math import hypot, isqrt
import gzip
import json

import networkx as nx
import numpy as np
from scipy.ndimage import gaussian_filter1d
from scipy.spatial import cKDTree

RADIO = 6_371_000.


def distancia_m(lat1, lon1, lat2, lon2):
    a, b, c, d = [np.radians(np.asarray(v, dtype=float)) for v in (lat1, lon1, lat2, lon2)]
    h = np.sin((c-a)/2)**2 + np.cos(a)*np.cos(c)*np.sin((d-b)/2)**2
    return 2 * RADIO * np.arcsin(np.sqrt(np.clip(h, 0, 1)))


class Relieve:
    def __init__(self, archivo):
        with gzip.open(archivo, "rb") as f:
            b = f.read()
        self.n = isqrt(len(b)//2)
        if self.n*self.n*2 != len(b):
            raise ValueError("El fichero HGT no forma una malla cuadrada.")
        self.datos = np.frombuffer(b, dtype=">i2").reshape(self.n, self.n)
        self.paso_grados = 1 / (self.n-1)

    def alturas(self, lat, lon):
        lat, lon = np.broadcast_arrays(np.asarray(lat, dtype=float), np.asarray(lon, dtype=float))
        if ((lat < 41) | (lat > 42) | (lon < 12) | (lon > 13)).any():
            raise ValueError("Coordenadas fuera de N41E012.")
        r, c = (42-lat)*(self.n-1), (lon-12)*(self.n-1)
        i = np.minimum(np.floor(r).astype(int), self.n-2)
        j = np.minimum(np.floor(c).astype(int), self.n-2)
        a, b = r-i, c-j
        v = np.stack([self.datos[i,j], self.datos[i+1,j], self.datos[i,j+1], self.datos[i+1,j+1]]).astype(float)
        z = v[0]*(1-a)*(1-b) + v[1]*a*(1-b) + v[2]*(1-a)*b + v[3]*a*b
        return np.where((v == -32768).any(axis=0), np.nan, z)

    def recorte(self, bbox):
        sur, oeste, norte, este = bbox
        i0, i1 = int((42-norte)*(self.n-1)), int(np.ceil((42-sur)*(self.n-1)))
        j0, j1 = int((oeste-12)*(self.n-1)), int(np.ceil((este-12)*(self.n-1)))
        z = self.datos[i0:i1+1,j0:j1+1].astype(float)
        z[z == -32768] = np.nan
        return z, [42-i1/(self.n-1), 12+j0/(self.n-1), 42-i0/(self.n-1), 12+j1/(self.n-1)]


def permitir(tags):
    if tags.get("highway") in {"motorway", "motorway_link", "trunk", "trunk_link", "steps", "construction", "proposed", "raceway", "corridor"}:
        return False
    bici = tags.get("bicycle", "")
    if bici in {"no", "private", "dismount", "use_sidepath"}:
        return False
    if tags.get("access") in {"no", "private"} and bici not in {"yes", "designated", "permissive"}:
        return False
    if tags.get("highway") in {"footway", "pedestrian"} and bici not in {"yes", "designated", "permissive"}:
        return False
    return True


def interpolar_estructuras(x, z, intervalos):
    """Proxy del tablero/galería entre accesos: evita seguir el suelo bajo él.

    No son cotas de ingeniería: los accesos proceden igualmente del DEM.
    """
    corregida = np.asarray(z, dtype=float).copy()
    for inicio, fin in intervalos:
        i = max(0, int(np.searchsorted(x, inicio, side="right"))-1)
        j = min(len(x)-1, int(np.searchsorted(x, fin, side="left")))
        if j > i:
            corregida[i:j+1] = np.interp(x[i:j+1], [x[i],x[j]], [corregida[i],corregida[j]])
    return corregida


def construir_red(archivo):
    with gzip.open(archivo, "rt", encoding="utf-8") as f:
        datos = json.load(f)
    nodos = {n["id"]: (n["lat"], n["lon"]) for n in datos["elements"] if n["type"] == "node"}
    g = nx.DiGraph()
    for via in datos["elements"]:
        if via["type"] != "way" or not permitir(via.get("tags", {})):
            continue
        t, ids = via["tags"], via["nodes"]
        sentido = t.get("oneway:bicycle", t.get("oneway", "yes" if t.get("junction") == "roundabout" else "no"))
        if t.get("oneway:bicycle") == "no" or any("opposite" in t.get(k, "") for k in ("cycleway", "cycleway:left", "cycleway:right")):
            sentido = "no"
        if sentido == "-1":
            ids = ids[::-1]
        dirigido = sentido in {"yes", "1", "true", "-1"}
        for u, v in zip(ids, ids[1:]):
            if u not in nodos or v not in nodos or u == v:
                continue
            la, lo = nodos[u]
            lb, lob = nodos[v]
            longitud = float(distancia_m(la, lo, lb, lob))
            if longitud <= 0:
                continue
            attrs = {"length":longitud, "osmid":via["id"], "highway":t["highway"],
                     "bridge":t.get("bridge", "no") != "no", "tunnel":t.get("tunnel", "no") != "no",
                     "surface":t.get("surface", "desconocida")}
            for a, b in ([(u,v)] if dirigido else [(u,v),(v,u)]):
                if not g.has_edge(a,b) or longitud < g[a][b]["length"]:
                    g.add_edge(a,b,**attrs)
    for n in g:
        la, lo = nodos[n]
        g.nodes[n].update(lat=la,lon=lo,x=RADIO*np.cos(np.radians(41.875))*np.radians(lo), y=RADIO*np.radians(la))
    estadisticas = {"nodos_antes_componente":len(g), "arcos_antes_componente":g.number_of_edges()}
    componente = max(nx.weakly_connected_components(g), key=len)
    g = g.subgraph(componente).copy()
    estadisticas.update(nodos=len(g),arcos=g.number_of_edges(),componentes_fuertes=nx.number_strongly_connected_components(g))
    # Garantiza que la heurística euclídea sea una cota inferior de cada arco.
    factor = min(a["length"] / hypot(g.nodes[u]["x"]-g.nodes[v]["x"],g.nodes[u]["y"]-g.nodes[v]["y"])
                 for u,v,a in g.edges(data=True)) * (1-1e-12)
    g.graph.update(factor_heuristica=factor, **estadisticas)
    return g


class Rutas:
    def __init__(self, red, relieve, parametros):
        self.g, self.dem, self.p = red, relieve, parametros
        self.ids = list(red)
        self.xy = np.array([[red.nodes[n]["x"],red.nodes[n]["y"]] for n in self.ids])
        self.arbol = cKDTree(self.xy)

    def snap(self, lat, lon):
        xy = np.column_stack([RADIO*np.cos(np.radians(41.875))*np.radians(lon), RADIO*np.radians(lat)])
        _, indices = self.arbol.query(xy)
        return np.array([self.ids[i] for i in np.atleast_1d(indices)])

    @lru_cache(maxsize=4096)
    def camino(self, origen, destino):
        g = self.g
        def heuristica(a,b):
            return g.graph["factor_heuristica"] * hypot(g.nodes[a]["x"]-g.nodes[b]["x"],g.nodes[a]["y"]-g.nodes[b]["y"])
        return nx.astar_path(g,origen,destino,heuristic=heuristica,weight="length")

    def perfil(self, fila, nodo_o, nodo_d):
        datos = {"viaje_id":int(fila.viaje_id),"nodoO":int(nodo_o),"nodoD":int(nodo_d)}
        g = self.g
        a, b = g.nodes[nodo_o],g.nodes[nodo_d]
        datos["snapO_m"] = float(distancia_m(fila.latO,fila.lonO,a["lat"],a["lon"]))
        datos["snapD_m"] = float(distancia_m(fila.latD,fila.lonD,b["lat"],b["lon"]))
        try:
            camino = self.camino(int(nodo_o),int(nodo_d))
        except nx.NetworkXNoPath:
            return {**datos,"estado_ruta":"sin_ruta_dirigida"}
        coordenadas = np.array([[fila.latO,fila.lonO]] + [[g.nodes[n]["lat"],g.nodes[n]["lon"]] for n in camino] + [[fila.latD,fila.lonD]])
        conservar = np.r_[True, np.any(np.diff(coordenadas,axis=0) != 0,axis=1)]
        coordenadas = coordenadas[conservar]
        if len(camino) == 1:
            return {**datos,"estado_ruta":"mismo_nodo_recorrido_no_identificable"}
        ds = distancia_m(coordenadas[:-1,0],coordenadas[:-1,1],coordenadas[1:,0],coordenadas[1:,1])
        x = np.r_[0,np.cumsum(ds)]
        total = float(x[-1])
        muestras = max(2,int(np.ceil(total/self.p["paso_perfil_m"]))+1)
        xp = np.linspace(0,total,muestras)
        lat = np.interp(xp,x,coordenadas[:,0])
        lon = np.interp(xp,x,coordenadas[:,1])
        z = self.dem.alturas(lat,lon)
        if not np.isfinite(z).all():
            return {**datos,"estado_ruta":"dem_sin_datos"}
        arcos = [g[u][v] for u,v in zip(camino,camino[1:])]
        intervalos = []
        posicion = datos["snapO_m"]
        for arco in arcos:
            final = posicion + arco["length"]
            if arco["bridge"] or arco["tunnel"]:
                if intervalos and abs(intervalos[-1][1]-posicion) < .001:
                    intervalos[-1] = (intervalos[-1][0],final)
                else:
                    intervalos.append((posicion,final))
            posicion = final
        corregida = interpolar_estructuras(xp,z,intervalos) if self.p.get("interpolar_puentes_tuneles",True) else z.copy()
        suav = gaussian_filter1d(corregida,self.p["suavizado_sigma_muestras"],mode="nearest") if self.p["suavizado_sigma_muestras"] > 0 else corregida.copy()
        suav += np.linspace(z[0]-suav[0],z[-1]-suav[-1],len(z))
        longitud_red = sum(a["length"] for a in arcos)
        datos.update({
            "estado_ruta":"ruta_estimada_osm", "distancia_red_m":float(longitud_red),
            "distancia_ruta_conectores_m":total,
            "ascenso_ruta_m":float(np.maximum(np.diff(suav),0).sum()),
            "descenso_ruta_m":float(-np.minimum(np.diff(suav),0).sum()),
            "ascenso_sin_suavizar_m":float(np.maximum(np.diff(z),0).sum()),
            "estructuras_interpoladas":len(intervalos) if self.p.get("interpolar_puentes_tuneles",True) else 0,
            "altura_origen_m":float(z[0]),"altura_destino_m":float(z[-1]),
            "pendiente_max_ruta_pct":float(100*np.max(np.abs(np.diff(suav)/np.diff(xp)))),
            "fraccion_puentes_tuneles":sum(a["length"] for a in arcos if a["bridge"] or a["tunnel"])/longitud_red,
            "fraccion_superficie_desconocida":sum(a["length"] for a in arcos if a["surface"] == "desconocida")/longitud_red,
            "nodos_cruces_proxy":sum(len(set(g.predecessors(n))|set(g.successors(n))) > 2 for n in camino[1:-1]),
            "coordenadas_latlon":coordenadas.round(7).tolist(),
            "x_m":xp.tolist(),"z_m":suav.tolist(),"z_bruta_m":z.tolist(),
        })
        return datos
