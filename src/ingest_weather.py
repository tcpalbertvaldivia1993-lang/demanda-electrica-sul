"""Temperatura diaria de Open-Meteo (archivo histórico) para ciudades de RS."""
from __future__ import annotations

import time

import pandas as pd
import requests

from .config import CIUDADES, ZONA_HORARIA

URL = "https://archive-api.open-meteo.com/v1/archive"
VARIABLES = {
    "temperature_2m_mean": "temp_media",
    "temperature_2m_max": "temp_max",
    "temperature_2m_min": "temp_min",
}


def fetch_city(ciudad: str, inicio: str, fin: str, reintentos: int = 4) -> tuple[pd.DataFrame, float | None]:
    """Devuelve (DataFrame diario, elevación en metros) para una ciudad."""
    c = CIUDADES[ciudad]
    params = {
        "latitude": c["lat"], "longitude": c["lon"],
        "start_date": inicio, "end_date": fin,
        "daily": ",".join(VARIABLES), "timezone": ZONA_HORARIA,
    }
    for intento in range(1, reintentos + 1):
        try:
            r = requests.get(URL, params=params, timeout=120)
            r.raise_for_status()
            j = r.json()
            break
        except requests.RequestException as exc:
            if intento == reintentos:
                raise RuntimeError(f"Fallo Open-Meteo para {ciudad}: {type(exc).__name__}") from exc
            time.sleep(2 ** intento)

    df = pd.DataFrame(j["daily"]).rename(columns={"time": "fecha", **VARIABLES})
    df["fecha"] = pd.to_datetime(df["fecha"]).dt.date
    df.insert(1, "ciudad", ciudad)
    return df, j.get("elevation")


def fetch_all(inicio: str, fin: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Clima de todas las ciudades + tabla de ciudades con su elevación."""
    climas, ciudades = [], []
    for nombre, c in CIUDADES.items():
        df, elev = fetch_city(nombre, inicio, fin)
        climas.append(df)
        ciudades.append({"ciudad": nombre, "latitud": c["lat"], "longitud": c["lon"],
                         "poblacion_2022": c["poblacion_2022"], "cod_ibge": c["ibge"],
                         "elevacion_m": elev})
        time.sleep(0.5)
    return pd.concat(climas, ignore_index=True), pd.DataFrame(ciudades)
