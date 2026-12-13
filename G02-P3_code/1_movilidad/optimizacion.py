"""Búsqueda del umbral de actividad por hexágono que maximiza el beneficio.

Para cada umbral se construyen los hexágonos adaptativos de hexagonos.py, se
asignan los viajes a sus estaciones y se evalúa una familia de diseños de flota
y slots con el simulador de slots.py.

Demanda y distancia a pie: con estaciones, el usuario tiene que andar desde su
origen hasta la estación y desde la estación de destino hasta su destino. Cada
extremo conserva el viaje con probabilidad exp(-d/d0), así que el viaje se
mantiene con probabilidad exp(-(dO + dD)/d0). Se sortea con números aleatorios
comunes: el viaje i usa el mismo número en todos los umbrales y diseños, de modo
que las diferencias entre escenarios no se deben al azar del sorteo.

Las cantidades monetarias no se fijan aquí: evaluar_disenos devuelve recursos e
ingresos, y aplicar_costes los convierte en beneficio con cualquier escenario.
"""

from numbers import Integral

import numpy as np
import pandas as pd

from hexagonos import hexagonos_adaptativos
from slots import dimensionar_referencia, preparar_eventos, simular


def asignar_estaciones(viajes, asignaciones):
    """Añade estación y distancia de acceso de cada extremo a cada viaje."""
    requeridas = {"viaje_id", "tipo", "estacion_id", "distancia_estacion_m"}
    if faltan := requeridas.difference(asignaciones.columns):
        raise ValueError(f"Faltan columnas de asignaciones: {sorted(faltan)}")
    salida = viajes.copy()
    for tipo in ("O", "D"):
        extremo = (asignaciones.loc[asignaciones.tipo == tipo]
                   .set_index("viaje_id")[["estacion_id", "distancia_estacion_m"]])
        if extremo.index.has_duplicates:
            raise ValueError(f"Hay viajes con más de un extremo {tipo}.")
        salida[f"estacion{tipo}"] = salida.viaje_id.map(extremo.estacion_id)
        salida[f"acceso{tipo}_m"] = salida.viaje_id.map(extremo.distancia_estacion_m)
    if salida[["estacionO", "estacionD"]].isna().any().any():
        raise ValueError("Hay viajes sin estación de origen o de destino.")
    return salida


def probabilidad_viaje(acceso_o_m, acceso_d_m, d0_m):
    """Probabilidad de que el viaje se siga haciendo con estaciones."""
    if not np.isfinite(d0_m) or d0_m <= 0:
        raise ValueError("La distancia característica d0 debe ser positiva.")
    d = np.asarray(acceso_o_m, dtype=float) + np.asarray(acceso_d_m, dtype=float)
    if not np.isfinite(d).all() or (d < 0).any():
        raise ValueError("Las distancias de acceso deben ser finitas y no negativas.")
    return np.exp(-d / d0_m)


def sorteos(n_viajes, replicas, semilla):
    """Matriz replicas × viajes de uniformes, fija para toda la búsqueda."""
    if isinstance(replicas, bool) or not isinstance(replicas, Integral) or replicas < 1:
        raise ValueError("El número de réplicas debe ser un entero positivo.")
    return np.random.default_rng(semilla).random((replicas, n_viajes))


def planes_demanda(viajes_est, estaciones, uniformes, d0_m, recarga_min=0):
    """Un plan de eventos por réplica con los viajes que se siguen haciendo.

    viajes_est debe estar en el mismo orden que las columnas de uniformes.
    """
    if uniformes.ndim != 2 or uniformes.shape[1] != len(viajes_est):
        raise ValueError("Los sorteos no corresponden a los viajes.")
    p = probabilidad_viaje(viajes_est.accesoO_m, viajes_est.accesoD_m, d0_m)
    planes = []
    for u in uniformes:
        conservados = viajes_est.loc[u < p]
        if conservados.empty:
            raise ValueError("Una réplica se queda sin viajes; aumenta d0 o reduce el umbral.")
        planes.append(preparar_eventos(conservados, estaciones, recarga_min))
    return planes, p


def referencia_media(planes):
    """Mínimos de flota y slots para atender todos los viajes, promediados por réplica."""
    tablas = [dimensionar_referencia(plan).set_index("estacion_id") for plan in planes]
    estaciones = list(planes[0].estaciones)
    media = sum(t.loc[estaciones, ["patinetes_iniciales_min", "slots_reserva_min"]]
                for t in tablas) / len(tablas)
    return pd.DataFrame({
        "estacion_id": estaciones,
        "patinetes_iniciales_min": np.ceil(media.patinetes_iniciales_min.to_numpy()).astype(int),
        "slots_reserva_min": np.ceil(media.slots_reserva_min.to_numpy()).astype(int),
    })


def evaluar_disenos(planes, referencia, factores_stock, factores_slots,
                    minimo_solicitudes_local=20):
    """Simula la familia de diseños sobre todas las réplicas de demanda.

    Igual que slots.explorar_disenos: el inventario es una fracción de la
    referencia y la capacidad otra, nunca menor que el inventario. Tras simular
    se eliminan los slots nunca comprometidos en ninguna réplica, lo que no
    cambia ninguna trayectoria. Las magnitudes de demanda son medias por réplica.
    Los planes deben llevar la columna «ingreso» (euros sin IVA por viaje).
    """
    estaciones = list(planes[0].estaciones)
    if any(list(p.estaciones) != estaciones for p in planes):
        raise ValueError("Todas las réplicas deben tener las mismas estaciones.")
    if any("ingreso" not in p.viajes for p in planes):
        raise ValueError("Los viajes de cada plan necesitan la columna ingreso.")
    for factores in (factores_stock, factores_slots):
        if any(not np.isfinite(f) or not 0 < f <= 1 for f in factores):
            raise ValueError("Los factores deben estar entre 0 (excluido) y 1.")
    ref = referencia.set_index("estacion_id").loc[estaciones]
    n, r = len(estaciones), len(planes)
    probados, registros, disenos = set(), [], {}
    for f_stock in sorted(set(factores_stock)):
        stock = np.floor(ref.patinetes_iniciales_min.to_numpy() * f_stock).astype(int)
        for f_slots in sorted(set(factores_slots)):
            slots = np.maximum(stock, np.ceil(ref.slots_reserva_min.to_numpy() * f_slots).astype(int))
            slots = np.maximum(slots, 1)
            firma = (stock.tobytes(), slots.tobytes())
            if firma in probados:
                continue
            probados.add(firma)
            diseno = pd.DataFrame({"estacion_id": estaciones, "slots": slots,
                                   "patinetes_iniciales": stock})
            solicitudes, atendidos = np.zeros(n), np.zeros(n)
            comprometidos = np.zeros(n, dtype=int)
            ingresos = sin_patinete = sin_slot = 0.0
            for plan in planes:
                resultado = simular(plan, diseno)
                locales = resultado["por_estacion"]
                solicitudes += locales.solicitudes.to_numpy()
                atendidos += locales.viajes_atendidos.to_numpy()
                comprometidos = np.maximum(comprometidos, locales.comprometidos_max.to_numpy(dtype=int))
                ingresos += plan.viajes.ingreso.to_numpy()[resultado["estados"] == 1].sum()
                sin_patinete += resultado["resumen"]["rechazos_sin_patinete"]
                sin_slot += resultado["resumen"]["rechazos_sin_slot_destino"]
            slots_finales = np.maximum(1, comprometidos)
            diseno["slots"] = slots_finales
            elegibles = solicitudes / r >= minimo_solicitudes_local
            local = 100 * atendidos[elegibles] / solicitudes[elegibles]
            diseno_id = f"D{len(registros) + 1:03d}"
            registros.append({
                "diseno_id": diseno_id, "factor_stock": f_stock, "factor_slots": f_slots,
                "estaciones": n, "flota": int(stock.sum()), "slots": int(slots_finales.sum()),
                "solicitudes": solicitudes.sum() / r, "viajes_atendidos": atendidos.sum() / r,
                "rechazos_sin_patinete": sin_patinete / r, "rechazos_sin_slot": sin_slot / r,
                "servicio_pct": 100 * atendidos.sum() / solicitudes.sum(),
                "servicio_local_min_pct": float(local.min()) if elegibles.any() else 100.0,
                "ingresos": ingresos / r,
            })
            disenos[diseno_id] = diseno
    return pd.DataFrame(registros), disenos


def aplicar_costes(tabla, dias, coste_patinete, coste_slot, coste_estacion,
                   fraccion_variable=0.0):
    """Beneficio diario: ingresos netos de costes variables menos infraestructura.

    Los costes son euros por unidad y día; fraccion_variable es la parte de los
    ingresos que se va en pasarela de pago, marketing, etc.
    """
    if dias <= 0 or not 0 <= fraccion_variable < 1:
        raise ValueError("Días positivos y fracción variable en [0, 1).")
    t = tabla.copy()
    t["ingresos_dia"] = t.ingresos / dias
    t["costes_variables_dia"] = fraccion_variable * t.ingresos_dia
    t["coste_patinetes_dia"] = coste_patinete * t.flota
    t["coste_slots_dia"] = coste_slot * t.slots
    t["coste_estaciones_dia"] = coste_estacion * t.estaciones
    t["coste_infraestructura_dia"] = (t.coste_patinetes_dia + t.coste_slots_dia
                                      + t.coste_estaciones_dia)
    t["beneficio_dia"] = t.ingresos_dia - t.costes_variables_dia - t.coste_infraestructura_dia
    return t


def elegir(tabla, objetivo_global_pct=None, objetivo_local_pct=None):
    """Diseño de mayor beneficio, opcionalmente con objetivos mínimos de servicio.

    Devuelve None si ningún diseño cumple los objetivos.
    """
    factibles = tabla
    if objetivo_global_pct is not None:
        factibles = factibles.loc[factibles.servicio_pct >= objetivo_global_pct - 1e-9]
    if objetivo_local_pct is not None:
        factibles = factibles.loc[factibles.servicio_local_min_pct >= objetivo_local_pct - 1e-9]
    if factibles.empty:
        return None
    return factibles.sort_values(["beneficio_dia", "flota", "slots"],
                                 ascending=[False, True, True]).iloc[0].copy()


def evaluar_umbral(nodos, viajes, umbral, uniformes, d0_m, factores_stock, factores_slots,
                   res_min=7, res_max=13, compactar=True, minimo_solicitudes_local=20):
    """Hexágonos, asignación, demanda con distancia a pie y familia de diseños.

    viajes necesita viaje_id, tsO, tsD e ingreso, en el orden de los sorteos.
    """
    estaciones, asignaciones = hexagonos_adaptativos(
        nodos, umbral=umbral, res_min=res_min, res_max=res_max, compactar=compactar)
    viajes_est = asignar_estaciones(viajes, asignaciones)
    ids = estaciones.estacion_id.tolist()
    planes, p = planes_demanda(viajes_est, ids, uniformes, d0_m)
    referencia = referencia_media(planes)
    tabla, disenos = evaluar_disenos(planes, referencia, factores_stock, factores_slots,
                                     minimo_solicitudes_local)
    resumen = {
        "umbral_nodos": umbral, "estaciones": len(estaciones),
        "nodos_medios_por_estacion": len(asignaciones) / len(estaciones),
        "nodos_medianos_por_estacion": float(estaciones.total.median()),
        "acceso_mediano_m": float(asignaciones.distancia_estacion_m.median()),
        "acceso_p95_m": float(asignaciones.distancia_estacion_m.quantile(0.95)),
        "retencion_media_pct": float(100 * p.mean()),
        "viajes_conservados": float(np.mean([len(plan.viajes) for plan in planes])),
        "flota_referencia": int(referencia.patinetes_iniciales_min.sum()),
        "slots_referencia": int(referencia.slots_reserva_min.sum()),
    }
    return {"resumen": resumen, "estaciones": estaciones, "viajes": viajes_est,
            "tabla": tabla, "disenos": disenos}
