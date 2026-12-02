"""Daily temperature from Open-Meteo (historical archive) for RS cities."""
from __future__ import annotations

import time

import pandas as pd
import requests

from .config import CITIES, TIMEZONE

URL = "https://archive-api.open-meteo.com/v1/archive"
VARIABLES = {
    "temperature_2m_mean": "temp_mean",
    "temperature_2m_max": "temp_max",
    "temperature_2m_min": "temp_min",
}


def fetch_city(city: str, start: str, end: str, retries: int = 4) -> tuple[pd.DataFrame, float | None]:
    """Return (daily DataFrame, elevation in metres) for one city."""
    c = CITIES[city]
    params = {
        "latitude": c["lat"], "longitude": c["lon"],
        "start_date": start, "end_date": end,
        "daily": ",".join(VARIABLES), "timezone": TIMEZONE,
    }
    for attempt in range(1, retries + 1):
        try:
            r = requests.get(URL, params=params, timeout=120)
            r.raise_for_status()
            j = r.json()
            break
        except requests.RequestException as exc:
            if attempt == retries:
                raise RuntimeError(f"Open-Meteo failed for {city}: {type(exc).__name__}") from exc
            time.sleep(2 ** attempt)

    df = pd.DataFrame(j["daily"]).rename(columns={"time": "date", **VARIABLES})
    df["date"] = pd.to_datetime(df["date"]).dt.date
    df.insert(1, "city", city)
    return df, j.get("elevation")


def fetch_all(start: str, end: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Weather for every city + a cities table with their elevation."""
    weather, cities = [], []
    for name, c in CITIES.items():
        df, elev = fetch_city(name, start, end)
        weather.append(df)
        cities.append({"city": name, "latitude": c["lat"], "longitude": c["lon"],
                       "population_2022": c["population_2022"], "ibge_code": c["ibge"],
                       "elevation_m": elev})
        time.sleep(0.5)
    return pd.concat(weather, ignore_index=True), pd.DataFrame(cities)
