"""Mapa interactivo del consumo por estación sobre el heightmap de TINITALY.

Genera un HTML autónomo (deck.gl desde CDN) con el relieve sombreado y las
estaciones propuestas. El tamaño de cada estación indica sus slots y el color la
métrica elegida en la leyenda. Al pasar el cursor por una estación se ven sus
datos de consumo y los flujos de viajes atendidos que salen de ella o llegan a
ella, coloreados según suban o bajen. Un clic deja fija la estación.
"""

import json
from pathlib import Path

import numpy as np

from mapa_alturas import COLORES_RELIEVE, imagen_relieve


def crear_mapa(estaciones, flujos, dem, ruta_html, margen=0.008):
    """`estaciones`: una fila por estación con sus métricas de consumo.
    `flujos`: una fila por par origen-destino distinto con `viajes`,
    `diferencia_altura_m` y `consumo_medio_Wh`."""
    e = estaciones.reset_index(drop=True)
    lat_min, lat_max = float(e.estacion_lat.min()) - margen, float(e.estacion_lat.max()) + margen
    lon_min, lon_max = float(e.estacion_lon.min()) - margen, float(e.estacion_lon.max()) + margen
    imagen, vmin, vmax = imagen_relieve(dem, lat_min, lat_max, lon_min, lon_max)

    def columna(tabla, nombre, decimales):
        return np.round(tabla[nombre].to_numpy(dtype=float), decimales).tolist()

    indice = {estacion: i for i, estacion in enumerate(e.estacion_id)}
    datos = {
        "id": e.estacion_id.tolist(),
        "lon": columna(e, "estacion_lon", 6), "lat": columna(e, "estacion_lat", 6),
        "h": columna(e, "altura_m", 1), "slots": e.slots.astype(int).tolist(),
        "pat": e.patinetes_iniciales.astype(int).tolist(),
        "sal": e.salidas.astype(int).tolist(), "lleg": e.llegadas.astype(int).tolist(),
        "int": e.internos.astype(int).tolist(), "subida": columna(e, "subida_pct", 1),
        "kwh": columna(e, "consumo_kWh", 2), "dia": columna(e, "consumo_Wh_dia", 1),
        "medio": columna(e, "consumo_medio_Wh", 1), "whkm": columna(e, "consumo_Wh_km", 2),
        "slot": columna(e, "consumo_Wh_slot_dia", 1),
    }
    f = flujos[flujos.estacionO.isin(indice) & flujos.estacionD.isin(indice)]
    datos_flujos = {
        "o": f.estacionO.map(indice).tolist(), "d": f.estacionD.map(indice).tolist(),
        "n": f.viajes.astype(int).tolist(), "dh": columna(f, "diferencia_altura_m", 1),
        "wh": columna(f, "consumo_medio_Wh", 1),
    }
    gradiente = ", ".join(f"{c} {p * 100:.0f}%" for p, c in COLORES_RELIEVE)
    html = (PLANTILLA
            .replace("__DATOS__", json.dumps(datos, ensure_ascii=False, separators=(",", ":")))
            .replace("__FLUJOS__", json.dumps(datos_flujos, separators=(",", ":")))
            .replace("__IMAGEN__", imagen)
            .replace("__LIMITES__", json.dumps([lon_min, lat_min, lon_max, lat_max]))
            .replace("__CENTRO__", json.dumps([(lon_min + lon_max) / 2, (lat_min + lat_max) / 2]))
            .replace("__GRADIENTE__", gradiente)
            .replace("__HMIN__", f"{vmin:.0f}").replace("__HMAX__", f"{vmax:.0f}")
            .replace("__NEST__", str(len(e)))
            .replace("__NVIAJES__", f"{int(e.salidas.sum()):,}".replace(",", ".")))
    Path(ruta_html).parent.mkdir(parents=True, exist_ok=True)
    Path(ruta_html).write_text(html, encoding="utf-8")
    return html


PLANTILLA = r"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Consumo por estación sobre el relieve de Roma</title>
<script src="https://unpkg.com/deck.gl@9.1.15/dist.min.js"></script>
<style>
  html, body { margin: 0; height: 100%; background: #e9e6df; font-family: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; }
  #mapa { position: absolute; inset: 0; }
  .panel { position: absolute; z-index: 2; background: rgba(255,255,255,.93); border-radius: 10px;
           box-shadow: 0 2px 12px rgba(0,0,0,.18); color: #1f2933; font-size: 13px; line-height: 1.45; }
  #titulo { top: 14px; left: 14px; padding: 12px 16px; max-width: 300px; }
  #titulo h1 { margin: 0 0 4px; font-size: 16px; font-weight: 650; }
  #titulo p { margin: 0; color: #52606d; }
  #leyenda { top: 14px; right: 14px; padding: 12px 14px; width: 230px; }
  #leyenda .barra { height: 10px; border-radius: 3px; margin: 6px 0 2px; }
  #leyenda .relieve { background: linear-gradient(90deg, __GRADIENTE__); }
  #leyenda .escala { display: flex; justify-content: space-between; color: #52606d; font-size: 12px; font-variant-numeric: tabular-nums; }
  #leyenda label { display: flex; align-items: center; gap: 7px; margin-top: 5px; cursor: pointer; }
  #leyenda select { width: 100%; margin-top: 5px; font: inherit; padding: 2px 4px; }
  #leyenda .linea { width: 18px; height: 3px; border-radius: 2px; display: inline-block; }
  #leyenda input[type=range] { width: 100%; margin: 4px 0 0; }
  #leyenda .sub { font-weight: 600; margin-top: 11px; }
  #leyenda .nota { color: #52606d; font-size: 12px; margin-top: 4px; }
  #credito { bottom: 14px; right: 14px; padding: 7px 12px; font-size: 12px; }
  #credito a { color: #1f2933; }
  #osm { bottom: 14px; left: 14px; padding: 4px 9px; font-size: 11px; color: #52606d; }
  #osm a { color: #52606d; }
  .deck-tooltip { font-family: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif !important; }
  .tt { min-width: 250px; }
  .tt b.cab { display: block; font-size: 13px; margin-bottom: 5px; }
  .tt table { border-collapse: collapse; width: 100%; font-variant-numeric: tabular-nums; }
  .tt td { padding: 1px 0; } .tt td:last-child { text-align: right; padding-left: 14px; }
  .tt tr.sep td { border-top: 1px solid rgba(255,255,255,.35); padding-top: 4px; }
  .tt tr.total td { font-weight: 650; }
</style>
</head>
<body>
<div id="mapa"></div>
<div id="titulo" class="panel">
  <h1>Consumo por estación sobre el relieve</h1>
  <p>__NEST__ estaciones propuestas y __NVIAJES__ viajes atendidos en la simulación de febrero de 2021.
     Pasa el cursor por una estación para ver su consumo y sus flujos; haz clic para dejarla fija.</p>
</div>
<div id="leyenda" class="panel">
  <div class="sub" style="margin-top:0">Color de las estaciones</div>
  <select id="metrica">
    <option value="dia">Consumo de salidas (Wh/día)</option>
    <option value="slot">Consumo por slot (Wh/slot·día)</option>
    <option value="medio">Consumo medio por viaje (Wh)</option>
    <option value="h">Altura de la estación (m)</option>
  </select>
  <div class="barra" id="barraEstaciones"></div>
  <div class="escala"><span id="emin"></span><span id="emax"></span></div>
  <div class="nota">El tamaño indica el número de slots.</div>
  <div class="sub">Flujos de la estación</div>
  <label><input type="radio" name="sentido" value="sal" checked>Viajes que salen</label>
  <label><input type="radio" name="sentido" value="lleg">Viajes que llegan</label>
  <label style="cursor:default"><span class="linea" style="background:#c2410c"></span>En subida</label>
  <label style="cursor:default"><span class="linea" style="background:#1d4ed8"></span>En bajada</label>
  <div class="sub">Altura del terreno</div>
  <div class="barra relieve"></div>
  <div class="escala"><span>__HMIN__ m</span><span>__HMAX__ m</span></div>
  <div class="sub">Opacidad del relieve</div>
  <input type="range" id="opacidad" min="0" max="1" step="0.05" value="0.8">
</div>
<div id="credito" class="panel">Heightmap de TINITALY · <a href="https://tinitaly.pi.ingv.it/" target="_blank" rel="noopener">INGV</a>, CC BY 4.0</div>
<div id="osm" class="panel">Mapa base © Esri, HERE, Garmin · © <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap</a></div>
<script>
const E = __DATOS__;
const F = __FLUJOS__;
const N = E.id.length;
const LIMITES = __LIMITES__;
const IMAGEN = "data:image/jpeg;base64,__IMAGEN__";
const RAMPA = [[243, 236, 252], [196, 167, 240], [126, 87, 214], [76, 29, 149], [36, 10, 77]];
const SUBIDA = [194, 65, 12], BAJADA = [29, 78, 216], LLANO = [100, 116, 139];
const UNIDAD = { dia: "Wh/día", slot: "Wh/slot·día", medio: "Wh", h: "m" };

const estado = { hover: null, fija: null, metrica: "dia", sentido: "sal", opacidad: 0.8 };

const num = (x, d = 1) => x.toLocaleString("es-ES", { minimumFractionDigits: d, maximumFractionDigits: d });
const signo = (x, d = 1) => (x > 0 ? "+" : x < 0 ? "−" : "") + num(Math.abs(x), d);

// Escala de color por percentiles 2-98 para que unas pocas estaciones extremas no la aplasten.
function rango(valores) {
  const v = [...valores].sort((a, b) => a - b);
  return [v[Math.floor(0.02 * (v.length - 1))], v[Math.ceil(0.98 * (v.length - 1))]];
}
function colorRampa(t) {
  t = Math.min(1, Math.max(0, t)) * (RAMPA.length - 1);
  const i = Math.min(RAMPA.length - 2, Math.floor(t)), f = t - i;
  return RAMPA[i].map((c, k) => Math.round(c + f * (RAMPA[i + 1][k] - c)));
}
document.getElementById("barraEstaciones").style.background =
  `linear-gradient(90deg, ${RAMPA.map((c) => `rgb(${c})`).join(", ")})`;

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

const indices = [...Array(N).keys()];
const posicion = (i) => [E.lon[i], E.lat[i]];

function flujosDe(sel) {
  if (sel === null) return [];
  const lista = [];
  for (let k = 0; k < F.n.length; k++) {
    if (F.o[k] === F.d[k]) continue;
    if ((estado.sentido === "sal" ? F.o[k] : F.d[k]) === sel) lista.push(k);
  }
  return lista;
}

function capas() {
  const sel = estado.hover !== null ? estado.hover : estado.fija;
  const [vmin, vmax] = rango(E[estado.metrica]);
  document.getElementById("emin").textContent = `${num(vmin, 0)} ${UNIDAD[estado.metrica]}`;
  document.getElementById("emax").textContent = `${num(vmax, 0)} ${UNIDAD[estado.metrica]}`;
  const flujos = flujosDe(sel);
  const otros = new Set(flujos.map((k) => (estado.sentido === "sal" ? F.d[k] : F.o[k])));
  const colorFlujo = (k) => (F.dh[k] > 1 ? SUBIDA : F.dh[k] < -1 ? BAJADA : LLANO);

  return [
    capaTeselas("fondo", "World_Light_Gray_Base"),
    new deck.BitmapLayer({ id: "relieve", image: IMAGEN, bounds: LIMITES, opacity: estado.opacidad }),
    capaTeselas("nombres", "World_Light_Gray_Reference"),
    new deck.LineLayer({
      id: "flujos", data: flujos,
      getSourcePosition: (k) => posicion(F.o[k]), getTargetPosition: (k) => posicion(F.d[k]),
      getColor: (k) => [...colorFlujo(k), 200], getWidth: (k) => 1 + 1.6 * Math.sqrt(F.n[k]),
      widthUnits: "pixels",
    }),
    new deck.ScatterplotLayer({
      id: "estaciones", data: indices, pickable: true,
      getPosition: posicion, radiusUnits: "pixels",
      getRadius: (i) => 3.5 + 1.5 * Math.sqrt(E.slots[i]),
      getFillColor: (i) => [...colorRampa((E[estado.metrica][i] - vmin) / (vmax - vmin || 1)),
                            sel === null || i === sel || otros.has(i) ? 235 : 70],
      stroked: true, lineWidthUnits: "pixels",
      getLineColor: (i) => (i === sel ? [17, 24, 39] : otros.has(i) ? [255, 255, 255] : [255, 255, 255, 160]),
      getLineWidth: (i) => (i === sel ? 3 : otros.has(i) ? 2 : 1),
      updateTriggers: { getFillColor: [estado.metrica, sel, estado.sentido],
                        getLineColor: [sel, estado.sentido], getLineWidth: [sel, estado.sentido] },
    }),
  ];
}

function tooltip({ index, layer }) {
  if (index < 0 || !layer || layer.id !== "estaciones") return null;
  const i = index;
  return {
    className: "deck-tooltip",
    html: `<div class="tt"><b class="cab">Estación ${E.id[i]} · ${num(E.h[i])} m</b>
      <table>
        <tr><td>Slots · patinetes iniciales</td><td>${E.slots[i]} · ${E.pat[i]}</td></tr>
        <tr><td>Salidas · llegadas atendidas</td><td>${E.sal[i]} · ${E.lleg[i]}</td></tr>
        <tr><td>Viajes internos</td><td>${E.int[i]}</td></tr>
        <tr><td>Salidas en subida</td><td>${num(E.subida[i])} %</td></tr>
        <tr class="sep"><td>Consumo de las salidas</td><td>${num(E.kwh[i], 2)} kWh</td></tr>
        <tr class="total"><td>Consumo diario</td><td>${num(E.dia[i])} Wh/día</td></tr>
        <tr><td>Por slot</td><td>${num(E.slot[i])} Wh/slot·día</td></tr>
        <tr><td>Medio por viaje</td><td>${num(E.medio[i])} Wh</td></tr>
        <tr><td>Medio por distancia</td><td>${num(E.whkm[i], 2)} Wh/km</td></tr>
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
    const h = index >= 0 && layer && layer.id === "estaciones" ? index : null;
    if (h !== estado.hover) { estado.hover = h; actualizar(); }
  },
  onClick: ({ index, layer }) => {
    const i = index >= 0 && layer && layer.id === "estaciones" ? index : null;
    estado.fija = i === estado.fija ? null : i; actualizar();
  },
});

function actualizar() { mapa.setProps({ layers: capas() }); }
document.getElementById("opacidad").addEventListener("input", (e) => { estado.opacidad = +e.target.value; actualizar(); });
document.getElementById("metrica").addEventListener("change", (e) => { estado.metrica = e.target.value; actualizar(); });
document.querySelectorAll("input[name=sentido]").forEach((r) =>
  r.addEventListener("change", (e) => { estado.sentido = e.target.value; actualizar(); }));
</script>
</body>
</html>
"""
