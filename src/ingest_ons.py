"""Descarga de la API de carga verificada del ONS.

Problemas conocidos de la API (ver docs/fase1_exploracion.md):
- Campos vacíos que dejan el JSON inválido (`"val_cargammgd": ,`).
- Truncamiento silencioso en rangos largos (~5.000 filas).
- Intervalos futuros con carga 0.0.
Por eso se descarga mes a mes y cada mes se valida antes de guardarlo.
"""
from __future__ import annotations

import calendar
import json
import re
import time
from datetime import date, datetime, timedelta, timezone

import pandas as pd
import requests

from .config import AREA_ONS, RAW_DIR

URL = "https://apicarga.ons.org.br/prd/cargaverificada"
COLUMNAS_NUM = [
    "val_cargaglobal", "val_cargaglobalcons", "val_cargaglobalsmmgd",
    "val_cargasupervisionada", "val_carganaosupervisionada", "val_cargammgd",
    "val_consistencia",  # en MW, no es una bandera: casi siempre 0, a veces decimal
]
_CAMPO_VACIO = re.compile(r":\s*(?=[,}])")  # "campo": ,  ->  "campo": null,


def _parse(texto: str) -> list[dict]:
    datos = json.loads(_CAMPO_VACIO.sub(": null", texto))
    if not isinstance(datos, list):
        raise ValueError(f"Respuesta inesperada de la API: {str(datos)[:200]}")
    return datos


def fetch_period(ini: date, fim: date, area: str = AREA_ONS, reintentos: int = 4) -> list[dict]:
    """Una petición a la API, con reintentos y espera creciente."""
    params = {"dat_inicio": ini.isoformat(), "dat_fim": fim.isoformat(), "cod_areacarga": area}
    for intento in range(1, reintentos + 1):
        try:
            r = requests.get(URL, params=params, timeout=180)
            r.raise_for_status()
            return _parse(r.text)
        except (requests.RequestException, ValueError) as exc:
            if intento == reintentos:
                raise RuntimeError(f"Fallo al descargar {ini}..{fim}: {type(exc).__name__}") from exc
            time.sleep(2 ** intento)
    return []  # inalcanzable


def _dias(ini: date, fim: date) -> set[str]:
    return {(ini + timedelta(d)).isoformat() for d in range((fim - ini).days + 1)}


def fetch_month(anio: int, mes: int, area: str = AREA_ONS, forzar: bool = False) -> tuple[list[dict], dict]:
    """Descarga un mes completo y lo valida.

    Si la primera respuesta no trae todos los días (truncamiento),
    se vuelve a pedir semana a semana. Los meses válidos se guardan
    en data/raw/ons/ para no repetir la descarga.
    """
    ini = date(anio, mes, 1)
    fim = date(anio, mes, calendar.monthrange(anio, mes)[1])
    esperados = _dias(ini, fim)
    cache = RAW_DIR / "ons" / f"{area}_{anio}-{mes:02d}.json"
    meta = cache.with_suffix(".meta.json")  # guarda lo ocurrido en la descarga original

    info = {"area": area, "mes": ini, "dias_esperados": len(esperados), "desde_cache": False,
            "truncado_primera_respuesta": False}

    if cache.exists() and meta.exists() and not forzar:
        filas = json.loads(cache.read_text(encoding="utf-8"))
        info["desde_cache"] = True
        info["truncado_primera_respuesta"] = json.loads(meta.read_text())["truncado_primera_respuesta"]
    else:
        filas = fetch_period(ini, fim, area)
        if {f["dat_referencia"] for f in filas} != esperados:
            info["truncado_primera_respuesta"] = True
            filas = []
            d = ini
            while d <= fim:
                fin_tramo = min(d + timedelta(days=6), fim)
                filas += fetch_period(d, fin_tramo, area)
                d = fin_tramo + timedelta(days=1)
                time.sleep(0.3)

    recibidos = {f["dat_referencia"] for f in filas}
    claves = [f["din_referenciautc"] for f in filas]
    info.update({
        "filas": len(filas),
        "dias_recibidos": len(recibidos & esperados),
        "dias_faltantes": sorted(esperados - recibidos),
        "dias_fuera_de_rango": sorted(recibidos - esperados),
        "duplicados": len(claves) - len(set(claves)),
    })
    info["ok"] = not info["dias_faltantes"] and not info["dias_fuera_de_rango"]

    if info["ok"] and not info["desde_cache"]:
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps(filas), encoding="utf-8")
        meta.write_text(json.dumps({
            "truncado_primera_respuesta": info["truncado_primera_respuesta"],
            "descargado_en": datetime.now(timezone.utc).isoformat(),
        }))
    return filas, info


def to_dataframe(filas: list[dict], descargado_en: datetime | None = None) -> pd.DataFrame:
    """Convierte las filas a tipos correctos y elimina duplicados exactos de instante.

    Si un instante aparece dos veces, se queda la versión con
    din_atualizacao más reciente (la última revisión del ONS).
    """
    df = pd.DataFrame(filas)
    df["din_referenciautc"] = pd.to_datetime(df["din_referenciautc"], utc=True)
    df["din_atualizacao"] = pd.to_datetime(df["din_atualizacao"], utc=True)
    df["dat_referencia"] = pd.to_datetime(df["dat_referencia"]).dt.date
    for c in COLUMNAS_NUM:
        df[c] = pd.to_numeric(df[c], errors="coerce").astype("float64")
    df = (df.sort_values("din_atualizacao")
            .drop_duplicates(subset=["cod_areacarga", "din_referenciautc"], keep="last")
            .sort_values("din_referenciautc")
            .reset_index(drop=True))
    df["descargado_en"] = descargado_en or datetime.now(timezone.utc)
    return df.rename(columns={"cod_areacarga": "area"})
