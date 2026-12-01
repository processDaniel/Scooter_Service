"""Balance longitudinal por segmentos; Wh, metros, segundos y unidades SI."""

import numpy as np


def energia_perfil(x, z, distancia_m, tiempo_s, p):
    """Estima energía, sin convertir un descenso en consumo negativo por defecto.

    x es la abscisa del perfil vial hipotético. Al usar otra distancia se
    reescala solo la abscisa, conservando el desnivel de los extremos: es una
    aproximación topográfica explícita, no una trayectoria GPS reconstruida.
    """
    x, z = np.asarray(x, dtype=float), np.asarray(z, dtype=float)
    if (len(x) < 2 or x.shape != z.shape or not np.isfinite([*x, *z]).all()
            or x[0] != 0 or (np.diff(x) <= 0).any()
            or not np.isfinite([distancia_m, tiempo_s]).all()
            or distancia_m <= 0 or tiempo_s <= 0):
        raise ValueError("El perfil, la distancia y el tiempo deben ser finitos y positivos.")
    for k in ("eta_motor", "eta_descarga", "eta_carga_total", "fraccion_tiempo_movimiento"):
        if not 0 < p[k] <= 1:
            raise ValueError(f"{k} debe pertenecer a (0, 1].")
    if not 0 <= p["eta_regeneracion_total"] <= 1:
        raise ValueError("Regeneración inválida.")
    for k in ("masa_vehiculo_kg", "masa_conductor_kg", "g_m_s2", "rho_kg_m3",
              "area_frontal_m2", "coef_aerodinamico", "coef_rodadura", "potencia_auxiliar_W",
              "paradas_adicionales_por_km", "viento_contrario_m_s", "fraccion_masa_rotatoria"):
        if not np.isfinite(p[k]) or p[k] < 0:
            raise ValueError(f"{k} no puede ser negativo ni no finito.")
    dx = np.diff(x) * distancia_m / x[-1]
    dz = np.diff(z)
    ds = np.hypot(dx, dz)
    alpha = np.arctan2(dz, dx)
    m = p["masa_vehiculo_kg"] + p["masa_conductor_kg"]
    v = ds.sum() / (tiempo_s * p["fraccion_tiempo_movimiento"])
    f_rr = p["coef_rodadura"] * m * p["g_m_s2"] * np.cos(alpha)
    f_a = .5 * p["rho_kg_m3"] * p["area_frontal_m2"] * p["coef_aerodinamico"] * (v + p["viento_contrario_m_s"]) ** 2
    f_h = m * p["g_m_s2"] * np.sin(alpha)
    trabajo = (f_rr + f_a + f_h) * ds / 3600
    e_positiva = np.maximum(trabajo, 0).sum()
    e_frenado = -np.minimum(trabajo, 0).sum()
    arranques = 1 + p["paradas_adicionales_por_km"] * distancia_m / 1000
    e_cinetica = .5 * m * (1 + p["fraccion_masa_rotatoria"]) * v ** 2 * arranques / 3600
    e_aux_dc = p["potencia_auxiliar_W"] * tiempo_s / 3600
    e_traccion_bat = e_positiva / (p["eta_motor"] * p["eta_descarga"])
    e_acel_bat = e_cinetica / (p["eta_motor"] * p["eta_descarga"])
    e_aux_bat = e_aux_dc / p["eta_descarga"]
    e_recuperable = (e_frenado + e_cinetica) * p["eta_regeneracion_total"]
    # Sin SOC medido no se atribuye carga neta a la batería en descensos.
    e_recuperada = min(e_recuperable, e_traccion_bat + e_acel_bat + e_aux_bat)
    e_bat = max(0.0, e_traccion_bat + e_acel_bat + e_aux_bat - e_recuperada)
    potencia_rueda = (f_rr + f_a + f_h) * v
    return {
        "energia_bateria_Wh": float(e_bat),
        "energia_recarga_Wh": float(e_bat / p["eta_carga_total"]),
        "consumo_Wh_km": float(e_bat / (distancia_m / 1000)),
        "energia_traccion_bateria_Wh": float(e_traccion_bat),
        "energia_aceleraciones_bateria_Wh": float(e_acel_bat),
        "energia_auxiliares_bateria_Wh": float(e_aux_bat),
        "energia_recuperada_Wh": float(e_recuperada),
        "trabajo_rodadura_rueda_Wh": float(np.sum(f_rr * ds) / 3600),
        "trabajo_aerodinamico_rueda_Wh": float(f_a * ds.sum() / 3600),
        "trabajo_pendiente_neto_rueda_Wh": float(np.sum(f_h * ds) / 3600),
        "trabajo_frenado_rueda_Wh": float(e_frenado),
        "potencial_ascenso_Wh": float(m * p["g_m_s2"] * np.maximum(dz, 0).sum() / 3600),
        "velocidad_modelada_kmh": float(3.6 * v),
        "potencia_bateria_media_W": float(e_bat * 3600 / tiempo_s),
        "corriente_equivalente_36V_A": float(e_bat * p["eta_descarga"] * 3600 / tiempo_s / p["tension_equivalente_V"]),
        "potencia_rueda_max_proxy_W": float(potencia_rueda.max()),
        "distancia_sobre_potencia_nominal_pct": float(100 * ds[potencia_rueda > p["potencia_motor_nominal_W"]].sum() / ds.sum()),
        "pendiente_max_modelada_pct": float(100 * np.max(np.abs(dz / dx))),
        "arranques_equivalentes": float(arranques),
        "distancia_modelo_3d_m": float(ds.sum()),
    }


def perfiles_bateria():
    """Los tres ejemplos permanecen separados; no se suman ni se intercambian."""
    return [
        {"perfil": "ejemplo_docente_36V_7800mAh", "tension_V": 36., "capacidad_Ah": 7.8,
         "capacidad_Wh": 280.8, "aplicabilidad": "Ejemplo de la diapositiva; no batería Lime verificada"},
        {"perfil": "Lime_15_9Ah_36V_hipotesis", "tension_V": 36., "capacidad_Ah": 15.9,
         "capacidad_Wh": 572.4, "aplicabilidad": "15,9 Ah del README; 36 V es una hipótesis pendiente de confirmar"},
        {"perfil": "pack_docente_74p6s", "tension_V": 22.8, "capacidad_Ah": 230.,
         "capacidad_Wh": 5244., "aplicabilidad": "Pack independiente de 25 kg; no instalado en el Lime del modelo"},
    ]
