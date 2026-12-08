"""Mapa interactivo de los viajes sobre el heightmap de TINITALY.

Genera un HTML autónomo (deck.gl desde CDN) con el relieve sombreado, los
orígenes y destinos de cada viaje y, al pasar el cursor por un punto, su pareja
origen/destino resaltada junto con la pendiente, la diferencia de altura y el consumo.
"""

import base64
import json
from io import BytesIO
from pathlib import Path

import numpy as np
from matplotlib.colors import LightSource, LinearSegmentedColormap
from PIL import Image

from tinitaly import altura

COLORES_RELIEVE = [(0.00, "#2f6f5e"), (0.20, "#7fae6e"), (0.45, "#e3d58c"),
                   (0.70, "#c48c55"), (0.90, "#8a5a44"), (1.00, "#efe7dc")]


def imagen_relieve(dem, lat_min, lat_max, lon_min, lon_max, celda_m=10):
    """Relieve sombreado como JPEG en base64, con filas equiespaciadas en Mercator
    para que encaje sin deformación sobre el mapa web."""
    lat_c = np.radians((lat_min + lat_max) / 2)
    ancho = int((lon_max - lon_min) * 111_320 * np.cos(lat_c) / celda_m)
    alto = int((lat_max - lat_min) * 110_574 / celda_m)
    merc = lambda lat: np.log(np.tan(np.pi / 4 + np.radians(lat) / 2))
    y = np.linspace(merc(lat_max), merc(lat_min), alto)
    lats = np.degrees(2 * np.arctan(np.exp(y)) - np.pi / 2)
    lons = np.linspace(lon_min, lon_max, ancho)
    lon2, lat2 = np.meshgrid(lons, lats)
    z = altura(dem, lat2.ravel(), lon2.ravel()).reshape(lat2.shape)
    z = np.where(np.isnan(z), np.nanmin(z), z)
    vmin, vmax = float(np.floor(z.min())), float(np.ceil(z.max()))
    cmap = LinearSegmentedColormap.from_list("relieve", COLORES_RELIEVE)
    rgb = LightSource(azdeg=315, altdeg=40).shade(
        z, cmap=cmap, vmin=vmin, vmax=vmax, vert_exag=4, dx=celda_m, dy=celda_m, blend_mode="soft")
    buffer = BytesIO()
    Image.fromarray((rgb[:, :, :3] * 255).astype(np.uint8)).save(buffer, "JPEG", quality=88)
    return base64.b64encode(buffer.getvalue()).decode(), vmin, vmax


def crear_mapa(viajes, dem, ruta_html, margen=0.006):
    v = viajes.dropna(subset=["consumo_Wh"]).reset_index(drop=True)
    lat_min = float(min(v.latO.min(), v.latD.min())) - margen
    lat_max = float(max(v.latO.max(), v.latD.max())) + margen
    lon_min = float(min(v.lonO.min(), v.lonD.min())) - margen
    lon_max = float(max(v.lonO.max(), v.lonD.max())) + margen
    imagen, vmin, vmax = imagen_relieve(dem, lat_min, lat_max, lon_min, lon_max)

    def columna(nombre, decimales):
        return np.round(v[nombre].to_numpy(dtype=float), decimales).tolist()

    datos = {
        "id": v.viaje_id.astype(int).tolist(), "patinete": v.idS.astype(str).tolist(),
        "lonO": columna("lonO", 6), "latO": columna("latO", 6),
        "lonD": columna("lonD", 6), "latD": columna("latD", 6),
        "hO": columna("altura_origen_m", 1), "hD": columna("altura_destino_m", 1),
        "dh": columna("diferencia_altura_m", 1), "pend": columna("pendiente_pct", 2),
        "km": columna("distancia_km", 2), "base": columna("consumo_base_Wh", 1),
        "vert": columna("consumo_vertical_Wh", 1), "total": columna("consumo_Wh", 1),
    }
    gradiente = ", ".join(f"{c} {p * 100:.0f}%" for p, c in COLORES_RELIEVE)
    html = (PLANTILLA
            .replace("__DATOS__", json.dumps(datos, separators=(",", ":")))
            .replace("__IMAGEN__", imagen)
            .replace("__LIMITES__", json.dumps([lon_min, lat_min, lon_max, lat_max]))
            .replace("__CENTRO__", json.dumps([(lon_min + lon_max) / 2, (lat_min + lat_max) / 2]))
            .replace("__GRADIENTE__", gradiente)
            .replace("__HMIN__", f"{vmin:.0f}").replace("__HMAX__", f"{vmax:.0f}")
            .replace("__NVIAJES__", f"{len(v):,}".replace(",", ".")))
    Path(ruta_html).parent.mkdir(parents=True, exist_ok=True)
    Path(ruta_html).write_text(html, encoding="utf-8")
    return html


PLANTILLA = r"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Consumo por viaje sobre el relieve de Roma</title>
<script src="https://unpkg.com/deck.gl@9.1.15/dist.min.js"></script>
<style>
  html, body { margin: 0; height: 100%; background: #e9e6df; font-family: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; }
  #mapa { position: absolute; inset: 0; }
  .panel { position: absolute; z-index: 2; background: rgba(255,255,255,.93); border-radius: 10px;
           box-shadow: 0 2px 12px rgba(0,0,0,.18); color: #1f2933; font-size: 13px; line-height: 1.45; }
  #titulo { top: 14px; left: 14px; padding: 12px 16px; max-width: 290px; }
  #titulo h1 { margin: 0 0 4px; font-size: 16px; font-weight: 650; }
  #titulo p { margin: 0; color: #52606d; }
  #leyenda { top: 14px; right: 14px; padding: 12px 14px; width: 210px; }
  #leyenda .barra { height: 10px; border-radius: 3px; background: linear-gradient(90deg, __GRADIENTE__); margin: 6px 0 2px; }
  #leyenda .escala { display: flex; justify-content: space-between; color: #52606d; font-size: 12px; font-variant-numeric: tabular-nums; }
  #leyenda label { display: flex; align-items: center; gap: 7px; margin-top: 6px; cursor: pointer; }
  #leyenda .punto { width: 10px; height: 10px; border-radius: 50%; display: inline-block; }
  #leyenda input[type=range] { width: 100%; margin: 4px 0 0; }
  #leyenda .sub { font-weight: 600; margin-top: 10px; }
  #credito { bottom: 14px; right: 14px; padding: 7px 12px; font-size: 12px; }
  #credito a { color: #1f2933; }
  #osm { bottom: 14px; left: 14px; padding: 4px 9px; font-size: 11px; color: #52606d; }
  #osm a { color: #52606d; }
  .deck-tooltip { font-family: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif !important; }
  .tt { min-width: 230px; }
  .tt b.cab { display: block; font-size: 13px; margin-bottom: 5px; }
  .tt table { border-collapse: collapse; width: 100%; font-variant-numeric: tabular-nums; }
  .tt td { padding: 1px 0; } .tt td:last-child { text-align: right; padding-left: 14px; }
  .tt tr.total td { border-top: 1px solid rgba(255,255,255,.35); padding-top: 4px; font-weight: 650; }
</style>
</head>
<body>
<div id="mapa"></div>
<div id="titulo" class="panel">
  <h1>Consumo por viaje sobre el relieve</h1>
  <p>__NVIAJES__ viajes validados del piloto de Roma. Pasa el cursor por un punto para ver su origen y destino.</p>
</div>
<div id="leyenda" class="panel">
  <div class="sub" style="margin-top:0">Altura del terreno</div>
  <div class="barra"></div>
  <div class="escala"><span>__HMIN__ m</span><span>__HMAX__ m</span></div>
  <label><input type="checkbox" id="verO" checked><span class="punto" style="background:#1d4ed8"></span>Orígenes</label>
  <label><input type="checkbox" id="verD" checked><span class="punto" style="background:#be123c"></span>Destinos</label>
  <div class="sub">Opacidad del relieve</div>
  <input type="range" id="opacidad" min="0" max="1" step="0.05" value="0.8">
</div>
<div id="credito" class="panel">Heightmap de TINITALY · <a href="https://tinitaly.pi.ingv.it/" target="_blank" rel="noopener">INGV</a>, CC BY 4.0</div>
<div id="osm" class="panel">Mapa base © Esri, HERE, Garmin · © <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap</a></div>
<script>
const D = __DATOS__;
const N = D.id.length;
const LIMITES = __LIMITES__;
const IMAGEN = "data:image/jpeg;base64,__IMAGEN__";
const COLOR = { O: [29, 78, 216], D: [190, 18, 60] };

const estado = { hover: null, opacidad: 0.8, verO: true, verD: true };

const num = (x, d = 1) => x.toLocaleString("es-ES", { minimumFractionDigits: d, maximumFractionDigits: d });
const signo = (x, d = 1) => (x > 0 ? "+" : x < 0 ? "−" : "") + num(Math.abs(x), d);

function capaTeselas(id, estilo) {
  return new deck.TileLayer({
    id, data: `https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/${estilo}/MapServer/tile/{z}/{y}/{x}`,
    minZoom: 0, maxZoom: 16, tileSize: 256,
    renderSubLayers: (props) => {
      const [[w, s], [e, n]] = props.tile.boundingBox;
      return new deck.BitmapLayer(props, { data: null, image: props.data, bounds: [w, s, e, n] });
    },
  });
}

// Orígenes y destinos intercalados en una sola capa para que ninguno tape al otro.
// Para el punto k: viaje = viajeDe[k], tipo = 0 origen / 1 destino.
let puntos;
function prepararPuntos() {
  const tipos = [estado.verO && 0, estado.verD && 1].filter((t) => t !== false);
  const n = N * tipos.length;
  const pos = new Float32Array(2 * n), color = new Uint8Array(3 * n);
  const viajeDe = new Int32Array(n), tipoDe = new Uint8Array(n);
  let k = 0;
  for (let i = 0; i < N; i++) {
    for (const t of tipos) {
      pos[2 * k] = t ? D.lonD[i] : D.lonO[i]; pos[2 * k + 1] = t ? D.latD[i] : D.latO[i];
      color.set(t ? COLOR.D : COLOR.O, 3 * k);
      viajeDe[k] = i; tipoDe[k] = t; k++;
    }
  }
  puntos = { n, pos, color, viajeDe, tipoDe };
}
prepararPuntos();

function capas() {
  const h = estado.hover;
  const lista = [
    capaTeselas("fondo", "World_Light_Gray_Base"),
    new deck.BitmapLayer({ id: "relieve", image: IMAGEN, bounds: LIMITES, opacity: estado.opacidad }),
    capaTeselas("nombres", "World_Light_Gray_Reference"),
    new deck.ScatterplotLayer({
      id: "puntos", pickable: true, radiusUnits: "meters", getRadius: 8,
      radiusMinPixels: 1.6, radiusMaxPixels: 7, stroked: false,
      opacity: h === null ? 0.6 : 0.15,
      data: { length: puntos.n, attributes: {
        getPosition: { value: puntos.pos, size: 2 },
        getFillColor: { value: puntos.color, size: 3, normalized: true } } },
    }),
  ];
  if (h !== null) {
    const o = [D.lonO[h], D.latO[h]], d = [D.lonD[h], D.latD[h]];
    lista.push(
      new deck.LineLayer({ id: "enlace", data: [{ o, d }], getSourcePosition: (x) => x.o,
        getTargetPosition: (x) => x.d, getColor: [17, 24, 39, 230], getWidth: 2.5 }),
      new deck.ScatterplotLayer({ id: "resaltado", data: [{ p: o, c: COLOR.O }, { p: d, c: COLOR.D }],
        getPosition: (x) => x.p, getFillColor: (x) => x.c, radiusUnits: "pixels", getRadius: 8,
        stroked: true, getLineColor: [255, 255, 255], lineWidthUnits: "pixels", getLineWidth: 3 }),
    );
  }
  return lista;
}

function tooltip({ index, layer }) {
  if (index < 0 || !layer || layer.id !== "puntos") return null;
  const i = puntos.viajeDe[index], esOrigen = puntos.tipoDe[index] === 0;
  const vert = D.vert[i];
  return {
    className: "deck-tooltip",
    html: `<div class="tt"><b class="cab">Viaje ${D.id[i]} · ${esOrigen ? "origen" : "destino"}</b>
      <table>
        <tr><td>Altura origen → destino</td><td>${num(D.hO[i])} → ${num(D.hD[i])} m</td></tr>
        <tr><td>Diferencia de altura</td><td>${signo(D.dh[i])} m</td></tr>
        <tr><td>Pendiente media</td><td>${signo(D.pend[i], 2)} %</td></tr>
        <tr><td>Distancia recorrida</td><td>${num(D.km[i], 2)} km</td></tr>
        <tr><td>Consumo en llano</td><td>${num(D.base[i])} Wh</td></tr>
        <tr><td>Efecto del desnivel</td><td>${signo(vert)} Wh</td></tr>
        <tr class="total"><td>Consumo estimado</td><td>${num(D.total[i])} Wh</td></tr>
      </table></div>`,
    style: { background: "rgba(17,24,39,.94)", color: "#f8fafc", borderRadius: "8px", padding: "10px 12px", fontSize: "12.5px" },
  };
}

const mapa = new deck.DeckGL({
  container: "mapa",
  initialViewState: { longitude: __CENTRO__[0], latitude: __CENTRO__[1], zoom: 12.2, minZoom: 10, maxZoom: 18 },
  controller: true,
  layers: capas(),
  getTooltip: tooltip,
  getCursor: ({ isHovering }) => (isHovering ? "pointer" : "grab"),
  onHover: ({ index, layer }) => {
    const h = index >= 0 && layer && layer.id === "puntos" ? puntos.viajeDe[index] : null;
    if (h !== estado.hover) { estado.hover = h; mapa.setProps({ layers: capas() }); }
  },
});

const actualizar = () => mapa.setProps({ layers: capas() });
document.getElementById("opacidad").addEventListener("input", (e) => { estado.opacidad = +e.target.value; actualizar(); });
document.getElementById("verO").addEventListener("change", (e) => { estado.verO = e.target.checked; prepararPuntos(); actualizar(); });
document.getElementById("verD").addEventListener("change", (e) => { estado.verD = e.target.checked; prepararPuntos(); actualizar(); });
</script>
</body>
</html>
"""
