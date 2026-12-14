"""Inventario continuo, reserva de anclajes y búsqueda de diseños de movilidad.

Los vehículos son intercambiables. Por defecto no se redistribuyen ni se reinicia
el stock; con `redistribuciones` se devuelven los patinetes a su inventario
inicial en los instantes indicados (por ejemplo, cada noche a las 3:00).
La indisponibilidad tras una llegada es un escenario de duración fija, no un
modelo energético. Empates: llegada, disponibilidad y, por último, salida.
"""

from dataclasses import dataclass
from numbers import Integral

import numpy as np
import pandas as pd


@dataclass
class PlanEventos:
    viajes: pd.DataFrame
    estaciones: tuple
    origen: list
    destino: list
    eventos: list
    inicio_ns: int
    fin_ns: int
    recarga_min: float


def preparar_eventos(viajes, estaciones, recarga_min=0):
    """Prepara una vez los eventos para evaluar varios diseños sobre la misma red."""
    ids = tuple(estaciones)
    if not ids or len(ids) != len(set(ids)) or pd.isna(list(ids)).any():
        raise ValueError("Los identificadores de estación deben ser únicos y no nulos.")
    requeridas = {"viaje_id", "tsO", "tsD", "estacionO", "estacionD"}
    if faltan := requeridas.difference(viajes.columns):
        raise ValueError(f"Faltan columnas de viajes: {sorted(faltan)}")
    if not np.isfinite(recarga_min) or recarga_min < 0:
        raise ValueError("La indisponibilidad tras llegar debe ser finita y no negativa.")
    v = viajes.copy()
    if v.empty or v.viaje_id.isna().any() or v.viaje_id.duplicated().any():
        raise ValueError("Se necesitan viajes con identificadores únicos y no nulos.")
    for campo in ("tsO", "tsD"):
        v[campo] = pd.to_datetime(v[campo], errors="raise")
        if v[campo].isna().any():
            raise ValueError("Las fechas no pueden estar vacías.")
    if (v.tsD <= v.tsO).any():
        raise ValueError("Cada llegada debe ser posterior a su salida.")
    if not v.estacionO.isin(ids).all() or not v.estacionD.isin(ids).all():
        raise ValueError("Los viajes hacen referencia a estaciones desconocidas.")
    v = (v.assign(_orden_id=v.viaje_id.astype(str))
         .sort_values(["tsO", "_orden_id"]).drop(columns="_orden_id").reset_index(drop=True))
    indice = {s: i for i, s in enumerate(ids)}
    origen = v.estacionO.map(indice).astype(int).tolist()
    destino = v.estacionD.map(indice).astype(int).tolist()
    salidas = v.tsO.astype("int64").to_numpy()
    llegadas = v.tsD.astype("int64").to_numpy()
    disponibles = llegadas + int(round(recarga_min * 60 * 1_000_000_000))
    tiempos = np.concatenate([llegadas, disponibles, salidas])
    tipos = np.repeat(np.arange(3), len(v))
    posiciones = np.tile(np.arange(len(v)), 3)
    mascara = tiempos <= llegadas.max()
    orden = np.lexsort((posiciones[mascara], tipos[mascara], tiempos[mascara]))
    eventos = list(zip(tiempos[mascara][orden].tolist(), tipos[mascara][orden].tolist(),
                       posiciones[mascara][orden].tolist()))
    return PlanEventos(v, ids, origen, destino, eventos,
                       int(salidas.min()), int(llegadas.max()), float(recarga_min))


def instantes_redistribucion(plan, cada_dias=1, hora=3):
    """Instantes (ns) en que se redistribuye: cada `cada_dias` días a la `hora` indicada.

    El primero es el día `cada_dias` contado desde el primer día con salidas, de
    modo que el inventario inicial cubre el primer periodo completo.
    """
    if isinstance(cada_dias, bool) or not isinstance(cada_dias, Integral) or cada_dias < 1:
        raise ValueError("El periodo de redistribución debe ser un número entero de días ≥ 1.")
    if not 0 <= hora < 24:
        raise ValueError("La hora de redistribución debe estar entre 0 y 24.")
    inicio = pd.Timestamp(plan.inicio_ns).normalize()
    instantes, k = [], 1
    while True:
        t = inicio + pd.Timedelta(days=k * cada_dias, hours=hora)
        if t.value >= plan.fin_ns:
            return instantes
        instantes.append(int(t.value))
        k += 1


def _instantes(redistribuciones):
    instantes = sorted(int(t) for t in (redistribuciones or ()))
    if len(set(instantes)) != len(instantes):
        raise ValueError("Los instantes de redistribución no pueden repetirse.")
    return instantes


def dimensionar_referencia(plan, redistribuciones=None):
    """Mínimos exactos para reproducir todos los viajes con la política declarada.

    B = -min(saldo de vehículos disponibles).
    S_físico = B + max(saldo de vehículos aparcados).
    S_reserva = B + max(saldo de aparcados + reservas en tránsito).
    Se incluye el estado inicial, con todos los saldos iguales a cero.

    Con redistribuciones, los saldos de aparcados y disponibles vuelven a cero en
    cada instante (la estación recupera su inventario inicial) y los mínimos son
    los del peor periodo. Las reservas de viajes en curso se conservan. Es exacto
    si no hay patinetes en tránsito al redistribuir; si los hay, es aproximado.
    """
    n = len(plan.estaciones)
    fisico, disponible, reservas = [0] * n, [0] * n, [0] * n
    balance = [0] * n
    min_disp, max_fisico, max_comprometido = [0] * n, [0] * n, [0] * n
    instantes, siguiente = _instantes(redistribuciones), 0
    for tiempo, tipo, j in plan.eventos:
        while siguiente < len(instantes) and tiempo >= instantes[siguiente]:
            fisico, disponible = [0] * n, [0] * n
            siguiente += 1
        o, d = plan.origen[j], plan.destino[j]
        if tipo == 0:
            reservas[d] -= 1
            fisico[d] += 1
            balance[d] += 1
            max_fisico[d] = max(max_fisico[d], fisico[d])
        elif tipo == 1:
            disponible[d] += 1
        else:
            disponible[o] -= 1
            min_disp[o] = min(min_disp[o], disponible[o])
            fisico[o] -= 1
            balance[o] -= 1
            reservas[d] += 1
        for i in {o, d}:
            max_comprometido[i] = max(max_comprometido[i], fisico[i] + reservas[i])
    inicial = -np.asarray(min_disp, dtype=int)
    return pd.DataFrame({
        "estacion_id": plan.estaciones,
        "patinetes_iniciales_min": inicial,
        "slots_fisicos_min": inicial + np.asarray(max_fisico),
        "slots_reserva_min": inicial + np.asarray(max_comprometido),
        "balance_final": balance,
        "salidas_solicitadas": np.bincount(plan.origen, minlength=n),
        "llegadas_previstas": np.bincount(plan.destino, minlength=n),
    })


def _vectores_diseno(plan, diseno):
    campos = {"estacion_id", "slots", "patinetes_iniciales"}
    if not campos.issubset(diseno.columns) or diseno.estacion_id.duplicated().any():
        raise ValueError("El diseño necesita una fila por estación, slots e inventario inicial.")
    if set(diseno.estacion_id) != set(plan.estaciones):
        raise ValueError("El diseño debe incluir exactamente las estaciones del plan.")
    tabla = diseno.set_index("estacion_id").loc[list(plan.estaciones)]
    valores = tabla[["slots", "patinetes_iniciales"]].to_numpy(dtype=float)
    if (not np.isfinite(valores).all() or (valores < 0).any()
            or (valores != np.floor(valores)).any()
            or (valores[:, 1] > valores[:, 0]).any()):
        raise ValueError("Slots e inventarios deben ser enteros no negativos, con inventario ≤ slots.")
    return valores[:, 0].astype(int).tolist(), valores[:, 1].astype(int).tolist()


def _repartir(capacidades, total):
    """Reparte `total` unidades llenando primero las mayores capacidades."""
    reparto, restante = [0] * len(capacidades), total
    for i in sorted(range(len(capacidades)), key=lambda i: (-capacidades[i], i)):
        if restante == 0:
            break
        reparto[i] = min(capacidades[i], restante)
        restante -= reparto[i]
    return reparto


def simular(plan, diseno, registrar_estaciones=(), tiempos_ocupacion=False,
            redistribuciones=None):
    """Reproduce viajes enlazados con reserva de destino y conservación de flota.

    Una salida rechazada no genera llegada ni disponibilidad ficticias. Al
    salir de una estación hacia sí misma se libera y reserva el mismo anclaje.
    Estados: 1 atendido, 2 sin patinete listo, 3 sin anclaje reservable.

    En cada instante de `redistribuciones` una furgoneta lleva los patinetes
    listos que sobran respecto al inventario inicial a las estaciones a las que
    les faltan, sin superar sus slots libres. Los patinetes en tránsito o
    cargando no se mueven. Se cuenta cada patinete movido una vez.
    """
    slots, inicial = _vectores_diseno(plan, diseno)
    n, nv = len(slots), len(plan.viajes)
    aparcados, listos, reservas = inicial.copy(), inicial.copy(), [0] * n
    estados = [0] * nv
    max_ocupados, max_comprometidos = inicial.copy(), inicial.copy()
    ultima = [plan.inicio_ns] * n
    vacia_ns, llena_ns = [0] * n, [0] * n
    elegidas = set(registrar_estaciones)
    if not elegidas.issubset(plan.estaciones):
        raise ValueError("Se ha pedido registrar una estación desconocida.")
    registrar = {i for i, s in enumerate(plan.estaciones) if s in elegidas}
    registros = []
    en_transito = 0
    instantes, siguiente = _instantes(redistribuciones), 0
    movidos_por_vez = []

    def anotar(i, t, accion):
        if i in registrar:
            registros.append((t, plan.estaciones[i], accion, aparcados[i], listos[i],
                              aparcados[i] - listos[i], reservas[i], slots[i]))

    def acumular(i, t):
        if tiempos_ocupacion:
            dt = t - ultima[i]
            if listos[i] == 0:
                vacia_ns[i] += dt
            if aparcados[i] + reservas[i] == slots[i]:
                llena_ns[i] += dt
            ultima[i] = t

    def redistribuir(t):
        sobran = [max(0, min(listos[i], aparcados[i] - inicial[i])) for i in range(n)]
        faltan = [max(0, min(inicial[i] - aparcados[i], slots[i] - aparcados[i] - reservas[i]))
                  for i in range(n)]
        mover = min(sum(sobran), sum(faltan))
        if mover:
            quitar, poner = _repartir(sobran, mover), _repartir(faltan, mover)
            for i in range(n):
                if quitar[i] or poner[i]:
                    acumular(i, t)
                    cambio = poner[i] - quitar[i]
                    aparcados[i] += cambio
                    listos[i] += cambio
                    max_ocupados[i] = max(max_ocupados[i], aparcados[i])
                    max_comprometidos[i] = max(max_comprometidos[i], aparcados[i] + reservas[i])
                    anotar(i, t, "redistribucion")
        movidos_por_vez.append(mover)

    for i in registrar:
        anotar(i, plan.inicio_ns, "inicio")
    for tiempo, tipo, j in plan.eventos:
        while siguiente < len(instantes) and tiempo >= instantes[siguiente]:
            redistribuir(instantes[siguiente])
            siguiente += 1
        o, d = plan.origen[j], plan.destino[j]
        afectados = {o, d} if tipo == 2 else {d}
        for i in afectados:
            acumular(i, tiempo)
        if tipo == 0:
            if estados[j] != 1:
                continue
            reservas[d] -= 1
            aparcados[d] += 1
            en_transito -= 1
            accion = "llegada"
        elif tipo == 1:
            if estados[j] != 1:
                continue
            listos[d] += 1
            accion = "disponible"
        else:
            if listos[o] == 0:
                estados[j], accion = 2, "rechazo_sin_patinete"
            elif aparcados[d] + reservas[d] - int(o == d) >= slots[d]:
                estados[j], accion = 3, "rechazo_sin_slot_destino"
            else:
                estados[j], accion = 1, "salida"
                listos[o] -= 1
                aparcados[o] -= 1
                reservas[d] += 1
                en_transito += 1
        for i in afectados:
            max_ocupados[i] = max(max_ocupados[i], aparcados[i])
            max_comprometidos[i] = max(max_comprometidos[i], aparcados[i] + reservas[i])
            if not (0 <= listos[i] <= aparcados[i]
                    and reservas[i] >= 0 and aparcados[i] + reservas[i] <= slots[i]):
                raise AssertionError("Inventario o reservas fuera de los límites físicos.")
            anotar(i, tiempo, accion)
    for i in range(n):
        acumular(i, plan.fin_ns)
        anotar(i, plan.fin_ns, "fin")
    if sum(aparcados) + en_transito != sum(inicial) or sum(reservas) != en_transito:
        raise AssertionError("No se conserva la flota o las reservas.")
    if en_transito or sum(reservas):
        raise AssertionError("Quedan viajes sin devolver al final del periodo.")
    estados = np.asarray(estados, dtype=np.int8)
    if (estados == 0).any():
        raise AssertionError("Hay solicitudes sin procesar.")
    solicitudes = np.bincount(plan.origen, minlength=n)
    aceptados = np.bincount(np.asarray(plan.origen)[estados == 1], minlength=n)
    sin_stock = np.bincount(np.asarray(plan.origen)[estados == 2], minlength=n)
    sin_slot = np.bincount(np.asarray(plan.origen)[estados == 3], minlength=n)
    servicio = np.divide(100 * aceptados, solicitudes,
                         out=np.full(n, np.nan), where=solicitudes > 0)
    por_estacion = pd.DataFrame({
        "estacion_id": plan.estaciones, "slots": slots, "patinetes_iniciales": inicial,
        "solicitudes": solicitudes, "viajes_atendidos": aceptados,
        "rechazos_sin_patinete": sin_stock, "rechazos_sin_slot_destino": sin_slot,
        "servicio_pct": servicio, "patinetes_finales": aparcados,
        "disponibles_finales": listos,
        "cargando_finales": np.asarray(aparcados) - np.asarray(listos),
        "ocupacion_max": max_ocupados, "comprometidos_max": max_comprometidos,
    })
    if tiempos_ocupacion:
        duracion = plan.fin_ns - plan.inicio_ns
        por_estacion["tiempo_sin_patinete_pct"] = 100 * np.asarray(vacia_ns) / duracion
        por_estacion["tiempo_sin_slot_reservable_pct"] = 100 * np.asarray(llena_ns) / duracion
    traza = pd.DataFrame(registros, columns=[
        "fecha", "estacion_id", "evento", "ocupados", "disponibles", "cargando", "reservados", "slots"])
    if not traza.empty:
        traza["fecha"] = pd.to_datetime(traza.fecha)
    resumen = {
        "solicitudes": nv, "viajes_atendidos": int((estados == 1).sum()),
        "servicio_pct": float(100 * (estados == 1).mean()),
        "rechazos_sin_patinete": int((estados == 2).sum()),
        "rechazos_sin_slot_destino": int((estados == 3).sum()),
        "devoluciones_aceptadas": int((estados == 1).sum()),
        "devoluciones_fallidas": 0,
        "slots_totales": sum(slots), "flota_inicial": sum(inicial),
        "redistribuciones": len(movidos_por_vez),
        "patinetes_redistribuidos": int(sum(movidos_por_vez)),
    }
    return {"resumen": resumen, "por_estacion": por_estacion, "estados": estados, "traza": traza}


def explorar_disenos(plan, referencia, factores, coste_slot=1, coste_patinete=5,
                     modulo_slots=1, minimo_solicitudes_local=20, redistribuciones=None):
    """Búsqueda reproducible en una familia de diseños; no es un óptimo global."""
    if (not isinstance(modulo_slots, Integral) or isinstance(modulo_slots, bool)
            or modulo_slots < 1):
        raise ValueError("El módulo de slots debe ser un entero positivo.")
    factores = sorted(set(factores) | {1.0})
    if any(not np.isfinite(f) or not 0 < f <= 1 for f in factores):
        raise ValueError("Los factores deben estar entre 0 (excluido) y 1.")
    if not np.isfinite([coste_slot, coste_patinete]).all() or min(coste_slot, coste_patinete) <= 0:
        raise ValueError("Los costes relativos deben ser finitos y positivos.")
    ref = referencia.set_index("estacion_id").loc[list(plan.estaciones)]
    probados, registros, disenos = set(), [], {}
    for factor_stock in factores:
        for factor_slots in factores:
            stock = np.floor(ref.patinetes_iniciales_min.to_numpy() * factor_stock).astype(int)
            slots = np.maximum(stock, np.ceil(ref.slots_reserva_min.to_numpy() * factor_slots).astype(int))
            slots = ((np.maximum(slots, 1) + modulo_slots - 1) // modulo_slots) * modulo_slots
            firma = (stock.tobytes(), slots.tobytes())
            if firma in probados:
                continue
            probados.add(firma)
            diseno_id = f"D{len(registros) + 1:03d}"
            diseno = pd.DataFrame({"estacion_id": plan.estaciones, "slots": slots,
                                   "patinetes_iniciales": stock})
            resultado = simular(plan, diseno, redistribuciones=redistribuciones)
            locales = resultado["por_estacion"]
            # Eliminar capacidad nunca comprometida conserva toda la trayectoria:
            # cada salida aceptada sigue cabiendo y las antes bloqueadas no ganan
            # espacio. El máximo incluye el stock inicial y las reservas en curso.
            slots_antes = int(slots.sum())
            slots = np.maximum(1, locales.comprometidos_max.to_numpy(dtype=int))
            slots = ((slots + modulo_slots - 1) // modulo_slots) * modulo_slots
            diseno["slots"] = slots
            elegibles = locales.solicitudes >= minimo_solicitudes_local
            minimo_local = locales.loc[elegibles, "servicio_pct"].min() if elegibles.any() else 100.0
            registros.append({
                "diseno_id": diseno_id, "factor_stock": factor_stock, "factor_slots": factor_slots,
                **resultado["resumen"], "slots_totales": int(slots.sum()),
                "slots_antes_compactar": slots_antes,
                "servicio_local_min_pct": minimo_local,
                "coste_relativo": float(coste_slot * slots.sum() + coste_patinete * stock.sum()),
            })
            disenos[diseno_id] = diseno
    return pd.DataFrame(registros), disenos


def elegir_diseno(comparativa, disenos, objetivo_pct=98, objetivo_local_pct=90):
    for valor in (objetivo_pct, objetivo_local_pct):
        if not np.isfinite(valor) or not 0 <= valor <= 100:
            raise ValueError("Los objetivos de servicio deben estar entre 0 y 100.")
    factibles = comparativa.loc[
        (comparativa.servicio_pct >= objetivo_pct - 1e-9)
        & (comparativa.servicio_local_min_pct >= objetivo_local_pct - 1e-9)]
    if factibles.empty:
        raise ValueError("No hay un diseño evaluado que cumpla ambos objetivos de servicio.")
    elegido = factibles.sort_values(["coste_relativo", "slots_totales", "flota_inicial", "diseno_id"]).iloc[0]
    return elegido.copy(), disenos[elegido.diseno_id].copy()
