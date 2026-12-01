"""Dimensionado de anclajes (slots) de cada estación a partir del uso horario.

Cada origen (O) retira un patinete de la estación y cada destino (D) lo devuelve.
Por estación y día se cuentan salidas y llegadas en cada hora y se reconstruye la
ocupación relativa a la de las 00:00. Dentro de una hora no se conoce el orden de
los eventos, así que se usa la cota conservadora:

    ocupación en la hora h ∈ [inicio(h) − salidas(h), inicio(h) + llegadas(h)]

La amplitud diaria (máximo − mínimo de esa banda, incluido el 0 inicial) es el número
de anclajes que ese día evita tanto quedarse sin patinetes como sin huecos, si la
estación empieza con −mínimo patinetes. Se supone reequilibrado nocturno: cada día
empieza de nuevo. Todo el cálculo se hace con matrices estación × día × hora.
"""

import numpy as np
import pandas as pd

HORAS = 24


def perfiles_horarios(asignaciones, factor_demanda=1.0):
    """Salidas y llegadas por estación, día natural y hora, como matrices (E, D, 24).

    Incluye los días del periodo sin actividad en la estación (con ceros), para que
    los cuantiles se calculen sobre el calendario completo.
    """
    requeridas = {"estacion_id", "tipo", "instante"}
    if faltan := requeridas.difference(asignaciones.columns):
        raise ValueError(f"Faltan columnas: {sorted(faltan)}")
    if asignaciones.empty:
        raise ValueError("Se necesita al menos un nodo asignado.")
    if not asignaciones.tipo.isin(["O", "D"]).all():
        raise ValueError("El tipo de nodo debe ser O o D.")
    if factor_demanda <= 0:
        raise ValueError("factor_demanda debe ser positivo.")

    instante = pd.to_datetime(asignaciones.instante)
    fecha = instante.dt.normalize()
    estaciones = pd.Index(np.sort(asignaciones.estacion_id.unique()), name="estacion_id")
    dias = pd.date_range(fecha.min(), fecha.max(), freq="D")

    e = estaciones.get_indexer(asignaciones.estacion_id)
    d = dias.get_indexer(fecha)
    h = instante.dt.hour.to_numpy()
    llegada = asignaciones.tipo.eq("D").to_numpy().astype(int)

    conteo = np.zeros((2, len(estaciones), len(dias), HORAS))
    np.add.at(conteo, (llegada, e, d, h), 1)
    salidas, llegadas = conteo * factor_demanda
    return salidas, llegadas, estaciones, dias


def amplitud_diaria(salidas, llegadas):
    """Anclajes y patinetes iniciales necesarios cada día, con la cota horaria.

    Devuelve (anclajes, patinetes_iniciales), ambos con forma (..., D).
    """
    neto = llegadas - salidas
    inicio_hora = np.cumsum(neto, axis=-1) - neto
    maximo = np.maximum((inicio_hora + llegadas).max(axis=-1), 0)
    minimo = np.minimum((inicio_hora - salidas).min(axis=-1), 0)
    return maximo - minimo, -minimo


def amplitud_por_eventos(asignaciones_estacion):
    """Amplitud diaria exacta de una estación, ordenando cada evento por su instante.

    Sirve para comprobar cuánto sobrestima la cota horaria. Devuelve una Serie por día.
    """
    eventos = asignaciones_estacion.assign(
        instante=pd.to_datetime(asignaciones_estacion.instante),
        cambio=np.where(asignaciones_estacion.tipo.eq("D"), 1, -1),
    ).sort_values("instante", kind="stable")
    eventos["fecha"] = eventos.instante.dt.normalize()
    eventos["ocupacion"] = eventos.groupby("fecha").cambio.cumsum()
    por_dia = eventos.groupby("fecha").ocupacion
    return por_dia.max().clip(lower=0) - por_dia.min().clip(upper=0)


def dimensionar_anclajes(asignaciones, cuantil=0.9, margen=0.1, anclajes_min=4,
                         factor_demanda=1.0):
    """Número de anclajes recomendado para cada estación.

    anclajes = max(anclajes_min, ⌈cuantil_días(amplitud diaria) · (1 + margen)⌉)

    - cuantil: proporción de días del periodo en los que la estación no se llena ni se vacía.
    - margen: holgura para anclajes averiados, recargas y variación no observada.
    - factor_demanda: multiplica la demanda observada (p. ej. si los datos son una muestra
      de un solo operador). La amplitud no crece siempre en proporción a la demanda,
      por eso se aplica antes del cálculo y no al resultado.
    """
    if not 0 < cuantil <= 1:
        raise ValueError("cuantil debe estar en (0, 1].")
    if margen < 0 or anclajes_min < 0:
        raise ValueError("margen y anclajes_min no pueden ser negativos.")
    salidas, llegadas, estaciones, dias = perfiles_horarios(asignaciones, factor_demanda)
    amplitud, iniciales = amplitud_diaria(salidas, llegadas)
    actividad = salidas + llegadas

    necesidad = np.quantile(amplitud, cuantil, axis=1)
    tabla = pd.DataFrame({
        "dias_periodo": len(dias),
        "dias_con_actividad": (actividad.sum(axis=2) > 0).sum(axis=1),
        "pico_salidas_hora": salidas.max(axis=(1, 2)),
        "pico_llegadas_hora": llegadas.max(axis=(1, 2)),
        "hora_punta": actividad.mean(axis=1).argmax(axis=1),
        "amplitud_mediana": np.median(amplitud, axis=1),
        f"amplitud_p{round(100 * cuantil)}": necesidad,
        "amplitud_max": amplitud.max(axis=1),
        "patinetes_iniciales": np.ceil(np.quantile(iniciales, cuantil, axis=1)).astype(int),
        "anclajes": np.maximum(anclajes_min, np.ceil(necesidad * (1 + margen) - 1e-9)).astype(int),
    }, index=estaciones).reset_index()
    return tabla, (salidas, llegadas, estaciones, dias)
