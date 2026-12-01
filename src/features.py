"""Variables para los modelos.

Grados-día:
- HDD (frío)  = max(0, base_frio  - T)
- CDD (calor) = max(0, T - base_calor)

Los rezagos se calculan por FECHA (no por fila): si falta el día anterior,
el rezago queda vacío en lugar de tomar un día equivocado.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .data import tipo_dia

T0 = pd.Timestamp("2016-01-01")
COVID = (pd.Timestamp("2020-03-16"), pd.Timestamp("2020-06-30"))


def _valor_hace(d: pd.DataFrame, col: str, dias: int) -> np.ndarray:
    serie = d.set_index("fecha")[col]
    return serie.reindex(d["fecha"] - pd.Timedelta(days=dias)).to_numpy()


def agregar_variables(df: pd.DataFrame, base_frio: float = 16.0, base_calor: float = 16.0,
                      temp: str = "temp_media_pond", inercia: bool = False) -> pd.DataFrame:
    """Variables del propio día (enfoque *explicar*).

    inercia=True usa la media de la temperatura de hoy y de ayer
    (los edificios tardan en calentarse/enfriarse).
    """
    d = df.copy()
    d["T"] = d[temp]
    d["T_ayer"] = _valor_hace(d, "T", 1)
    t_efectiva = (d["T"] + d["T_ayer"]) / 2 if inercia else d["T"]
    d["hdd"] = np.maximum(0, base_frio - t_efectiva)
    d["cdd"] = np.maximum(0, t_efectiva - base_calor)
    d["t"] = (d["fecha"] - T0).dt.days / 365.25          # años desde 2016-01-01
    d["dow"] = d["dia_semana"].astype(str)                # 1 = lunes ... 7 = domingo
    d["mes_c"] = d["mes"].astype(str)
    nombres = d["nombre_feriado"].fillna("")
    d["feriado"] = d["es_feriado"].astype(int)
    d["carnaval_corpus"] = (nombres.str.contains("Carnaval|Corpus Christi") & ~d["es_feriado"]).astype(int)
    d["vispera"] = (nombres.str.contains("Véspera") & ~d["es_feriado"]).astype(int)
    # Vacaciones de fin de año: 26–31 dic y 2–6 ene (días no feriado).
    md = d["fecha"].dt.month * 100 + d["fecha"].dt.day
    d["fin_anio"] = (((md >= 1226) | md.between(102, 106)) & ~d["es_feriado"]).astype(int)
    d["covid"] = d["fecha"].between(*COVID).astype(int)
    d["tipo_dia"] = tipo_dia(d)
    return d


def agregar_rezagos(d: pd.DataFrame) -> pd.DataFrame:
    """Variables conocidas el día anterior (enfoque *pronosticar*).

    Requiere que `d` ya tenga hdd/cdd/feriado (de agregar_variables) y que
    contenga los días previos al período a predecir.
    """
    d = d.copy()
    for k in (1, 7):
        d[f"carga_lag{k}"] = _valor_hace(d, "carga_mwmed", k)
        d[f"feriado_lag{k}"] = _valor_hace(d, "feriado", k)
    d["hdd_lag1"] = _valor_hace(d, "hdd", 1)
    d["cdd_lag1"] = _valor_hace(d, "cdd", 1)
    return d
