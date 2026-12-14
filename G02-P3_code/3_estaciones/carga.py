"""Simulación de la batería y la carga de cada patinete en las estaciones.

Amplía la simulación de slots de 1_movilidad/slots.py: allí los patinetes son
intercambiables; aquí cada uno tiene identidad y nivel de batería.

Reglas de carga (las mismas en todos los escenarios):
- Un patinete anclado con menos del 20 % se carga a cualquier hora hasta el 30 %.
- Dentro de la franja de carga del escenario, todo patinete anclado se carga
  hasta el 90 %.
- No se alquila un patinete por debajo del 20 % ni uno en carga urgente. Sí se
  alquila uno que carga dentro de la franja; se elige el de más batería.

Reglas de movilidad (las mismas que slots.py): antes de autorizar una salida se
reserva un slot en el destino; sin redistribución ni reinicios de inventario.
El tiempo avanza en pasos de un minuto para la carga; los viajes se procesan en
su instante exacto, con las llegadas antes que las salidas simultáneas.
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd

RESULTADOS = {1: "atendido", 2: "rechazado_sin_patinete",
              3: "rechazado_sin_bateria", 4: "rechazado_sin_slot_destino"}


@dataclass
class Bateria:
    capacidad_wh: float = 572.4         # 36 V × 15,9 Ah (Lime Gen 3.0)
    potencia_carga_w: float = 72.0      # potencia que entra en la batería: 36 V × 2 A
    rendimiento_carga: float = 0.90     # energía que llega a la batería / energía de la estación
    objetivo_pct: float = 90.0          # tope de carga dentro de la franja
    minimo_alquiler_pct: float = 20.0   # por debajo: no se alquila y empieza la carga urgente
    fin_urgente_pct: float = 30.0       # la carga urgente termina al llegar aquí
    inicial_pct: float = 90.0           # batería de todos los patinetes al empezar


def simular_carga(viajes, estaciones, horas_franja, bateria=None):
    """Simula el mes con una franja de carga dada por sus horas del día (0-23).

    viajes: viaje_id, tsO, tsD, estacionO, estacionD, consumo_Wh.
    estaciones: estacion_id, slots, patinetes_iniciales.
    Devuelve los viajes con su resultado, la energía horaria pedida por cada
    estación (Wh) y un resumen por estación.
    """
    b = bateria or Bateria()
    horas_franja = set(horas_franja)
    if not horas_franja.issubset(range(24)):
        raise ValueError("Las horas de la franja deben estar entre 0 y 23.")
    ids = estaciones.estacion_id.tolist()
    indice = {s: i for i, s in enumerate(ids)}
    n = len(ids)
    slots = estaciones.slots.to_numpy(dtype=int)
    stock = estaciones.patinetes_iniciales.to_numpy(dtype=int)
    if (stock > slots).any():
        raise ValueError("Una estación tiene más patinetes iniciales que slots.")

    # Mismo orden que slots.py, para que sin batería el resultado coincida con el notebook 03.
    v = (viajes.assign(_orden=viajes.viaje_id.astype(str)).sort_values(["tsO", "_orden"])
         .drop(columns="_orden").reset_index(drop=True))
    if not v.estacionO.isin(ids).all() or not v.estacionD.isin(ids).all():
        raise ValueError("Hay viajes con estaciones desconocidas.")
    origen = v.estacionO.map(indice).to_numpy()
    destino = v.estacionD.map(indice).to_numpy()
    consumo = v.consumo_Wh.to_numpy(dtype=float)
    inicio = v.tsO.min().floor("D")
    fin = v.tsD.max().floor("D") + pd.Timedelta(days=1)  # medianoche tras la última llegada
    minutos = lambda ts: ((ts - inicio) / pd.Timedelta(minutes=1)).to_numpy()
    eventos = sorted([(t, 1, j) for j, t in enumerate(minutos(v.tsO))]
                     + [(t, 0, j) for j, t in enumerate(minutos(v.tsD))])

    # Estado de cada patinete: estación (-1 en ruta), energía en batería y carga urgente.
    cap = b.capacidad_wh
    estacion = np.repeat(np.arange(n), stock)
    energia_bat = np.full(len(estacion), b.inicial_pct / 100 * cap)
    urgente = np.zeros(len(estacion), dtype=bool)
    aparcados, reservas = stock.copy(), np.zeros(n, dtype=int)

    pasos = int((fin - inicio) / pd.Timedelta(minutes=1))
    energia_hora = np.zeros((pasos // 60, n))        # Wh que entrega cada estación
    pico_w = np.zeros(n)
    max_paso_wh = b.potencia_carga_w / 60

    def cargar(paso):
        en_franja = (paso // 60) % 24 in horas_franja
        anclado = estacion >= 0
        nivel = 100 * energia_bat / cap
        urgente[:] = (urgente | (anclado & (nivel < b.minimo_alquiler_pct))) & (nivel < b.fin_urgente_pct)
        tope = b.objetivo_pct if en_franja else 0.0
        limite = np.where(urgente, max(tope, b.fin_urgente_pct), tope) / 100 * cap
        cargando = anclado & (energia_bat < limite)
        if not cargando.any():
            return
        delta = np.minimum(max_paso_wh, limite[cargando] - energia_bat[cargando])
        energia_bat[cargando] += delta
        pedido = np.bincount(estacion[cargando], weights=delta / b.rendimiento_carga, minlength=n)
        energia_hora[paso // 60] += pedido
        np.maximum(pico_w, pedido * 60, out=pico_w)

    estado = np.zeros(len(v), dtype=int)
    vehiculo = np.full(len(v), -1)
    bat_salida = np.full(len(v), np.nan)
    bat_llegada = np.full(len(v), np.nan)
    agotada = np.zeros(len(v), dtype=bool)
    paso = 0
    for t, tipo, j in eventos:
        while paso + 1 <= t:
            cargar(paso)
            paso += 1
        o, d = origen[j], destino[j]
        if tipo == 0:                                   # llegada
            if estado[j] == 1:
                estacion[vehiculo[j]] = d
                aparcados[d] += 1
                reservas[d] -= 1
            continue
        en_origen = np.flatnonzero(estacion == o)       # salida
        alquilables = en_origen[~urgente[en_origen]
                                & (energia_bat[en_origen] >= b.minimo_alquiler_pct / 100 * cap)]
        if len(en_origen) == 0:
            estado[j] = 2
        elif len(alquilables) == 0:
            estado[j] = 3
        elif aparcados[d] + reservas[d] - int(o == d) >= slots[d]:
            estado[j] = 4
        else:
            p = alquilables[np.argmax(energia_bat[alquilables])]
            estado[j], vehiculo[j] = 1, p
            bat_salida[j] = 100 * energia_bat[p] / cap
            energia_bat[p] -= consumo[j]
            if energia_bat[p] < 0:
                agotada[j], energia_bat[p] = True, 0.0
            bat_llegada[j] = 100 * energia_bat[p] / cap
            estacion[p] = -1
            aparcados[o] -= 1
            reservas[d] += 1
    while paso < pasos:
        cargar(paso)
        paso += 1

    if (estacion < 0).any() or reservas.any():
        raise AssertionError("Quedan patinetes en ruta al final del periodo.")
    if not np.array_equal(np.bincount(estacion, minlength=n), aparcados):
        raise AssertionError("No se conserva la flota.")

    v["estado"] = estado
    v["resultado"] = v.estado.map(RESULTADOS)
    v["patinete"] = np.where(vehiculo >= 0, vehiculo, np.nan)
    v["bateria_salida_pct"] = bat_salida
    v["bateria_llegada_pct"] = bat_llegada
    v["bateria_agotada"] = agotada

    horas = pd.date_range(inicio, periods=len(energia_hora), freq="h")
    energia = pd.DataFrame(energia_hora, index=horas, columns=ids).rename_axis("hora")
    por_estacion = pd.DataFrame({
        "estacion_id": ids,
        "energia_kWh": energia_hora.sum(axis=0) / 1000,
        "pico_W": pico_w,
        "patinetes_finales": aparcados,
        "bateria_final_media_pct": [100 * energia_bat[estacion == i].mean() / cap if aparcados[i] else np.nan
                                    for i in range(n)],
    })
    return {"viajes": v, "energia_horaria": energia, "estaciones": por_estacion,
            "bateria_final_pct": 100 * energia_bat / cap}
