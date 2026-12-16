"""Movilidad LSCP con identidad, reserva de destino y recarga controlada.

Los viajes se procesan en su segundo exacto. El controlador se actualiza al
menos cada minuto; la energía se integra separando llegadas y salidas.
La redistribución instantánea conserva identidad y energía (sin rutas de furgoneta).
"""
from dataclasses import dataclass
import numpy as np
import pandas as pd

RESULTADOS = {1: 'atendido', 2: 'rechazado_sin_patinete',
              3: 'rechazado_sin_bateria', 4: 'rechazado_sin_slot_destino'}

@dataclass
class Bateria:
    capacidad_wh: float = 572.4
    potencia_carga_w: float = 72.0  # hacia la batería; hipótesis, no ficha de cargador
    rendimiento_carga: float = .90
    soc_inicio_cv_pct: float | None = None
    factor_final_cv: float = .5
    objetivo_pct: float = 90.
    inicio_carga_pct: float = 90.
    minimo_alquiler_pct: float = 20.
    reserva_llegada_pct: float = 5.
    fin_urgente_pct: float = 30.
    inicial_pct: float = 90.


def _repartir(capacidades, total):
    reparto = np.zeros(len(capacidades), dtype=int)
    for i in sorted(range(len(capacidades)), key=lambda i: (-capacidades[i], i)):
        reparto[i] = min(int(capacidades[i]), total)
        total -= reparto[i]
        if total == 0:
            break
    return reparto


def simular_carga(viajes, estaciones, horas_franja, bateria=None,
                  redistribucion=False, hora_redistribucion=3,
                  cargadores_por_estacion=2, auxiliares_w=2., dias_calentamiento=0, registrar_cargas_estaciones=()):
    """Devuelve el periodo posterior al calentamiento, sin reiniciar la flota.

    Todos los slots permiten anclar; solo `cargadores_por_estacion` vehículos
    cargan simultáneamente. Se priorizan baterías bajas. La carga normal se
    interrumpe para alquilar; la urgente bloquea alquiler hasta `fin_urgente_pct`.
    El consumo del viaje es conocido retrospectivamente; en operación requeriría
    una estimación previa. No se autoriza un viaje que agote la reserva de llegada.
    """
    b = bateria or Bateria()
    if not (b.capacidad_wh > 0 and b.potencia_carga_w > 0 and 0 < b.rendimiento_carga <= 1):
        raise ValueError('Capacidad, potencia y rendimiento de carga inválidos.')
    if not (0 <= b.reserva_llegada_pct <= b.minimo_alquiler_pct <= b.fin_urgente_pct <= b.objetivo_pct <= 100
            and 0 <= b.inicio_carga_pct <= b.objetivo_pct and 0 <= b.inicial_pct <= 100):
        raise ValueError('Umbrales de batería incoherentes.')
    if b.soc_inicio_cv_pct is not None and not (0 <= b.soc_inicio_cv_pct < 100 and 0 < b.factor_final_cv <= 1):
        raise ValueError('Parámetros de fase CV inválidos.')
    horas = set(horas_franja)
    if not horas.issubset(range(24)) or not 0 <= hora_redistribucion < 24:
        raise ValueError('Horario inválido.')
    if cargadores_por_estacion < 1 or int(cargadores_por_estacion) != cargadores_por_estacion or auxiliares_w < 0:
        raise ValueError('Cargadores y consumos auxiliares inválidos.')
    ids = estaciones.estacion_id.tolist()
    if len(set(ids)) != len(ids):
        raise ValueError('Estaciones duplicadas.')
    n = len(ids)
    if not set(registrar_cargas_estaciones).issubset(ids):
        raise ValueError('Estación de registro desconocida.')
    registrar={ids.index(x) for x in registrar_cargas_estaciones}
    tramos=[]
    indice = dict(zip(ids, range(n)))
    datos = estaciones[['slots', 'patinetes_iniciales']].to_numpy(dtype=float)
    if not np.isfinite(datos).all() or (datos < 0).any() or (datos != np.floor(datos)).any():
        raise ValueError('Slots e inventarios deben ser enteros no negativos.')
    slots, inicial = datos[:, 0].astype(int), datos[:, 1].astype(int)
    if (inicial > slots).any() or inicial.sum() == 0:
        raise ValueError('Inventario inicial incompatible con los slots.')
    v = (viajes.assign(_orden=viajes.viaje_id.astype(str)).sort_values(['tsO', '_orden'])
         .drop(columns='_orden').reset_index(drop=True).copy())
    if (v.empty or not v.viaje_id.is_unique or not v.estacionO.isin(ids).all()
            or not v.estacionD.isin(ids).all() or (v.tsD <= v.tsO).any()
            or not np.isfinite(v.consumo_Wh).all() or (v.consumo_Wh < 0).any()):
        raise ValueError('Viajes incompletos, duplicados o inválidos.')
    o = v.estacionO.map(indice).to_numpy()
    d = v.estacionD.map(indice).to_numpy()
    consumo = v.consumo_Wh.to_numpy(float)
    inicio = v.tsO.min().normalize()
    fin = v.tsD.max().normalize() + pd.Timedelta(days=1)
    total_min = int((fin - inicio).total_seconds() / 60)
    desde = int(dias_calentamiento * 1440)
    if not 0 <= desde < total_min:
        raise ValueError('El calentamiento debe dejar un periodo de evaluación.')
    tiempo = lambda serie: ((serie - inicio).dt.total_seconds() / 60).to_numpy()
    eventos = [(float(t), 1, j) for j, t in enumerate(tiempo(v.tsO))]
    eventos += [(float(t), 0, j) for j, t in enumerate(tiempo(v.tsD))]
    if redistribucion:
        eventos += [(float(k * 1440 + hora_redistribucion * 60), -1, -1)
                    for k in range(1, total_min // 1440)
                    if k * 1440 + hora_redistribucion * 60 < total_min]
    eventos.sort()  # redistribución, llegadas, salidas; mismo orden que slots.py
    posicion = np.repeat(np.arange(n), inicial)
    energia = np.full(len(posicion), b.capacidad_wh * b.inicial_pct / 100)
    urgente = np.zeros(len(posicion), bool)
    pendiente = np.zeros(len(posicion), bool)
    aparcados, reservas = inicial.copy(), np.zeros(n, int)
    estados = np.zeros(len(v), np.int8)
    vehiculos = np.full(len(v), -1, int)
    bat_salida, bat_llegada = np.full(len(v), np.nan), np.full(len(v), np.nan)
    carga_min = np.zeros((total_min - desde, n), dtype=np.float32)
    pico = np.zeros(n)
    pico_sistema = 0.
    movimientos = []
    energia_inicio = None
    energia_viajes = 0.
    evento = 0
    max_cargadores = np.minimum(slots, int(cargadores_por_estacion))

    def redistribuir(t):
        # Se excluyen vehículos en ruta y en carga urgente. La carga normal se interrumpe.
        libres = np.bincount(posicion[(posicion >= 0) & ~urgente], minlength=n)
        sobran = np.minimum(libres, np.maximum(aparcados - inicial, 0))
        faltan = np.maximum(0, np.minimum(inicial - aparcados, slots - aparcados - reservas))
        mover = int(min(sobran.sum(), faltan.sum()))
        quitar, poner = _repartir(sobran, mover), _repartir(faltan, mover)
        bolsa = []
        for i in np.flatnonzero(quitar):
            candidatos = np.flatnonzero((posicion == i) & ~urgente)
            elegidos = candidatos[np.argsort(-energia[candidatos], kind='stable')[:quitar[i]]]
            bolsa.extend((int(p), int(i)) for p in elegidos)
        cursor = 0
        for destino in np.flatnonzero(poner):
            for _ in range(poner[destino]):
                p, origen = bolsa[cursor]; cursor += 1
                posicion[p] = destino
                aparcados[origen] -= 1; aparcados[destino] += 1
                if t >= desde:
                    movimientos.append((inicio + pd.Timedelta(minutes=t), p, ids[origen], ids[destino], energia[p]))

    def cargar(t, dt, minuto):
        nonlocal pico_sistema
        anclado = posicion >= 0
        nivel = energia / b.capacidad_wh * 100
        urgente[:] = (urgente | (anclado & (nivel < b.minimo_alquiler_pct - 1e-9))) & (nivel < b.fin_urgente_pct - 1e-9)
        pendiente[:] = (pendiente | (anclado & (nivel < b.inicio_carga_pct - 1e-9))) & (nivel < b.objetivo_pct - 1e-9)
        en_franja = int(t // 60) % 24 in horas
        normal = pendiente & en_franja
        limite = np.where(normal, b.objetivo_pct, np.where(urgente, b.fin_urgente_pct, 0)) / 100 * b.capacidad_wh
        candidatos = np.flatnonzero(anclado & (energia < limite - 1e-9))
        if not len(candidatos):
            return
        orden = np.lexsort((candidatos, energia[candidatos], posicion[candidatos]))
        candidatos = candidatos[orden]
        sitios = posicion[candidatos]
        comienzos = np.r_[True, sitios[1:] != sitios[:-1]]
        rangos = np.arange(len(sitios)) - np.maximum.accumulate(np.where(comienzos, np.arange(len(sitios)), 0))
        candidatos = candidatos[rangos < max_cargadores[sitios]]
        potencia = np.full(len(candidatos), b.potencia_carga_w, dtype=float)
        if b.soc_inicio_cv_pct is not None:
            progreso = np.clip((nivel[candidatos]-b.soc_inicio_cv_pct)/(100-b.soc_inicio_cv_pct),0,1)
            potencia *= 1-(1-b.factor_final_cv)*progreso
        delta = np.minimum(potencia * dt / 60, limite[candidatos] - energia[candidatos])
        if registrar and minuto>=desde:
            for k,p in enumerate(candidatos):
                sitio=int(posicion[p])
                if sitio in registrar:
                    tramos.append((inicio+pd.Timedelta(minutes=t),inicio+pd.Timedelta(minutes=t+dt),
                        ids[sitio],int(p),100*energia[p]/b.capacidad_wh,
                        100*(energia[p]+delta[k])/b.capacidad_wh,float(delta[k]),
                        float(delta[k]/b.rendimiento_carga)))
        energia[candidatos] += delta
        # Al alcanzar el umbral se libera inmediatamente, incluso si hay una
        # salida justo en ese instante; no se añade un minuto ficticio de espera.
        urgente[candidatos] &= energia[candidatos] < b.fin_urgente_pct / 100 * b.capacidad_wh - 1e-9
        pendiente[candidatos] &= energia[candidatos] < b.objetivo_pct / 100 * b.capacidad_wh - 1e-9
        if minuto >= desde:
            carga_min[minuto - desde] += np.bincount(posicion[candidatos], weights=delta / b.rendimiento_carga, minlength=n)
            instantanea = np.bincount(posicion[candidatos], weights=potencia / b.rendimiento_carga, minlength=n)
            np.maximum(pico, instantanea + auxiliares_w, out=pico)
            pico_sistema = max(pico_sistema, float(instantanea.sum() + auxiliares_w * n))

    for minuto in range(total_min):
        if minuto == desde:
            energia_inicio = energia.sum()
        t, limite = float(minuto), float(minuto + 1)
        while t < limite - 1e-10:
            while evento < len(eventos) and eventos[evento][0] <= t + 1e-10:
                instante, tipo, j = eventos[evento]; evento += 1
                if tipo == -1:
                    redistribuir(instante)
                elif tipo == 0:
                    if estados[j] == 1:
                        posicion[vehiculos[j]] = d[j]
                        aparcados[d[j]] += 1; reservas[d[j]] -= 1
                else:
                    candidatos = np.flatnonzero(posicion == o[j])
                    aptos = candidatos[(~urgente[candidatos])
                          & (energia[candidatos] >= b.minimo_alquiler_pct / 100 * b.capacidad_wh - 1e-9)
                          & (energia[candidatos] >= consumo[j] + b.reserva_llegada_pct / 100 * b.capacidad_wh - 1e-9)]
                    if not len(candidatos): estados[j] = 2
                    elif not len(aptos): estados[j] = 3
                    elif aparcados[d[j]] + reservas[d[j]] - int(o[j] == d[j]) >= slots[d[j]]: estados[j] = 4
                    else:
                        p = aptos[np.argmax(energia[aptos])]
                        estados[j] = 1; vehiculos[j] = p
                        bat_salida[j] = energia[p] / b.capacidad_wh * 100
                        energia[p] -= consumo[j]
                        bat_llegada[j] = energia[p] / b.capacidad_wh * 100
                        posicion[p] = -1
                        aparcados[o[j]] -= 1; reservas[d[j]] += 1
                        if minuto >= desde: energia_viajes += consumo[j]
            proximo = min(limite, eventos[evento][0] if evento < len(eventos) else limite)
            if proximo > t:
                cargar(t, proximo - t, minuto)
            t = proximo
    if (posicion < 0).any() or reservas.any() or not np.array_equal(np.bincount(posicion, minlength=n), aparcados):
        raise AssertionError('No se conserva la flota o quedan viajes en ruta.')
    if (aparcados > slots).any() or (energia < -1e-7).any():
        raise AssertionError('Estado físico inválido.')
    residual = float(energia_inicio + carga_min.sum(dtype=float) * b.rendimiento_carga - energia_viajes - energia.sum())
    if abs(residual) > .05:
        raise AssertionError(f'No cierra el balance energético: {residual} Wh.')
    v['estado'] = estados; v['resultado'] = v.estado.map(RESULTADOS)
    v['patinete'] = np.where(vehiculos >= 0, vehiculos, np.nan)
    v['bateria_salida_pct'] = bat_salida; v['bateria_llegada_pct'] = bat_llegada
    v['bateria_agotada'] = False
    v = v[v.tsO >= inicio + pd.Timedelta(minutes=desde)].copy()
    indice_t = pd.date_range(inicio + pd.Timedelta(minutes=desde), periods=total_min - desde, freq='min', name='fecha')
    potencia = pd.DataFrame(carga_min * 60 + auxiliares_w, index=indice_t, columns=ids)
    energia_hora = potencia.resample('h').sum() / 60
    atendidos = v.estado.eq(1)
    solicitudes = v.estacionO.value_counts().reindex(ids, fill_value=0)
    aceptados = v.loc[atendidos, 'estacionO'].value_counts().reindex(ids, fill_value=0)
    por_estacion = estaciones[['estacion_id', 'slots', 'patinetes_iniciales']].copy()
    por_estacion['solicitudes'] = solicitudes.to_numpy()
    por_estacion['servicio_pct'] = np.divide(100 * aceptados.to_numpy(), solicitudes.to_numpy(), out=np.full(n, np.nan), where=solicitudes.to_numpy() > 0)
    por_estacion['energia_kWh'] = energia_hora.sum().to_numpy() / 1000
    por_estacion['pico_W'] = np.maximum(pico, auxiliares_w)
    por_estacion['patinetes_finales'] = aparcados
    por_estacion['bateria_final_media_pct'] = [energia[posicion == i].mean() / b.capacidad_wh * 100 if aparcados[i] else np.nan for i in range(n)]
    resumen = {'viajes_atendidos': int(atendidos.sum()), 'servicio_pct': float(100 * atendidos.mean()),
        'servicio_local_min_pct': float(por_estacion.loc[por_estacion.solicitudes >= 20, 'servicio_pct'].min()),
        'rechazos_bateria': int(v.estado.eq(3).sum()), 'energia_kWh': float(energia_hora.sum().sum()/1000),
        'energia_viajes_kWh': float(energia_viajes/1000),
        'variacion_bateria_flota_kWh': float((energia.sum()-energia_inicio)/1000),
        'residuo_balance_Wh': residual, 'pico_sistema_W': max(pico_sistema, auxiliares_w*n),
        'patinetes_movidos': len(movimientos), 'flota': int(inicial.sum()), 'slots': int(slots.sum())}
    return {'tramos_carga':pd.DataFrame(tramos,columns=['inicio','fin','estacion_id','patinete','SOC_inicio_pct','SOC_fin_pct','energia_bateria_Wh','energia_entrada_Wh']),
        'viajes': v, 'energia_horaria': energia_hora, 'potencia_minuto': potencia,
        'estaciones': por_estacion, 'resumen': resumen, 'bateria_final_pct': energia / b.capacidad_wh * 100,
        'movimientos': pd.DataFrame(movimientos, columns=['fecha','patinete','origen','destino','energia_Wh'])}
