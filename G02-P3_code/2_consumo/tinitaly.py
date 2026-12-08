"""Lectura del modelo digital de elevación TINITALY 1.1 (INGV) para Roma.

El DEM se descarga una vez del servicio WCS público del INGV en su sistema
nativo (UTM 32N, celdas de 10 m) y se guarda comprimido junto a este archivo.
Fuente: Tarquini et al., TINITALY/01, INGV. Licencia CC BY 4.0.
"""

from io import BytesIO
from pathlib import Path

import numpy as np
import requests
from PIL import Image

WCS = "https://tinitaly.pi.ingv.it/TINItaly_1_1/wcs"
COBERTURA = "TINItaly_1_1__tinitaly_dem"
CELDA_M = 10.0
SIN_DATO = -9999.0


def latlon_a_utm32(lat, lon):
    """Convierte WGS84 a UTM zona 32N (EPSG:32632), el sistema de TINITALY."""
    a, f, k0 = 6378137.0, 1 / 298.257223563, 0.9996
    e2 = f * (2 - f)
    ep2 = e2 / (1 - e2)
    phi = np.radians(np.asarray(lat, dtype=float))
    dlon = np.radians(np.asarray(lon, dtype=float) - 9.0)
    n = a / np.sqrt(1 - e2 * np.sin(phi) ** 2)
    t = np.tan(phi) ** 2
    c = ep2 * np.cos(phi) ** 2
    A = np.cos(phi) * dlon
    m = a * ((1 - e2 / 4 - 3 * e2**2 / 64 - 5 * e2**3 / 256) * phi
             - (3 * e2 / 8 + 3 * e2**2 / 32 + 45 * e2**3 / 1024) * np.sin(2 * phi)
             + (15 * e2**2 / 256 + 45 * e2**3 / 1024) * np.sin(4 * phi)
             - (35 * e2**3 / 3072) * np.sin(6 * phi))
    este = 500000 + k0 * n * (A + (1 - t + c) * A**3 / 6
                              + (5 - 18 * t + t**2 + 72 * c - 58 * ep2) * A**5 / 120)
    norte = k0 * (m + n * np.tan(phi) * (A**2 / 2 + (5 - t + 9 * c + 4 * c**2) * A**4 / 24
                                         + (61 - 58 * t + t**2 + 600 * c - 330 * ep2) * A**6 / 720))
    return este, norte


def descargar_dem(ruta, lat_min, lat_max, lon_min, lon_max):
    """Descarga el recorte del DEM que cubre la caja lat/lon y lo guarda en `ruta` (.npz)."""
    lat, lon = np.meshgrid(np.linspace(lat_min, lat_max, 50), np.linspace(lon_min, lon_max, 50))
    este, norte = latlon_a_utm32(lat, lon)
    # Bordes alineados con la malla de 10 m del DEM
    e0, e1 = np.floor(este.min() / CELDA_M) * CELDA_M, np.ceil(este.max() / CELDA_M) * CELDA_M
    n0, n1 = np.floor(norte.min() / CELDA_M) * CELDA_M, np.ceil(norte.max() / CELDA_M) * CELDA_M
    parametros = [("service", "WCS"), ("version", "2.0.1"), ("request", "GetCoverage"),
                  ("coverageId", COBERTURA), ("format", "image/tiff"),
                  ("subset", f"E({e0:.0f},{e1:.0f})"), ("subset", f"N({n0:.0f},{n1:.0f})")]
    respuesta = requests.get(WCS, params=parametros, timeout=300)
    respuesta.raise_for_status()
    if "tiff" not in respuesta.headers.get("content-type", ""):
        raise RuntimeError(f"El WCS no devolvió un GeoTIFF: {respuesta.text[:300]}")
    z = np.array(Image.open(BytesIO(respuesta.content)), dtype=np.float32)
    esperado = (round((n1 - n0) / CELDA_M), round((e1 - e0) / CELDA_M))
    if z.shape != esperado:
        raise RuntimeError(f"Tamaño inesperado del DEM: {z.shape} en lugar de {esperado}")
    z[z <= SIN_DATO] = np.nan
    Path(ruta).parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(ruta, z=z, este_oeste=e0, norte_arriba=n1, celda=CELDA_M)


def cargar_dem(ruta):
    datos = np.load(ruta)
    return {"z": datos["z"], "este_oeste": float(datos["este_oeste"]),
            "norte_arriba": float(datos["norte_arriba"]), "celda": float(datos["celda"])}


def altura(dem, lat, lon):
    """Altura (m) en cada punto, interpolando bilinealmente entre las 4 celdas vecinas."""
    este, norte = latlon_a_utm32(lat, lon)
    # Posición en la malla, medida desde el centro de la primera celda
    col = (este - dem["este_oeste"]) / dem["celda"] - 0.5
    fil = (dem["norte_arriba"] - norte) / dem["celda"] - 0.5
    z = dem["z"]
    c0 = np.clip(np.floor(col).astype(int), 0, z.shape[1] - 2)
    f0 = np.clip(np.floor(fil).astype(int), 0, z.shape[0] - 2)
    dc, df = col - c0, fil - f0
    fuera = (dc < 0) | (dc > 1) | (df < 0) | (df > 1)
    h = (z[f0, c0] * (1 - dc) * (1 - df) + z[f0, c0 + 1] * dc * (1 - df)
         + z[f0 + 1, c0] * (1 - dc) * df + z[f0 + 1, c0 + 1] * dc * df)
    return np.where(fuera, np.nan, h)
