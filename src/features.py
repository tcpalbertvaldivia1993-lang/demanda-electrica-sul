"""Model features.

Degree-days:
- HDD (cold) = max(0, cold_base - T)
- CDD (heat) = max(0, T - heat_base)

Lags are computed by DATE (not by row): if the previous day is missing,
the lag is left empty instead of taking the wrong day.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .data import day_type

T0 = pd.Timestamp("2016-01-01")
COVID = (pd.Timestamp("2020-03-16"), pd.Timestamp("2020-06-30"))


def _value_days_ago(d: pd.DataFrame, col: str, days: int) -> np.ndarray:
    series = d.set_index("date")[col]
    return series.reindex(d["date"] - pd.Timedelta(days=days)).to_numpy()


def add_features(df: pd.DataFrame, cold_base: float = 16.0, heat_base: float = 16.0,
                 temp: str = "temp_mean_wtd", inertia: bool = False) -> pd.DataFrame:
    """Same-day features (*explain* approach).

    inertia=True uses the mean of today's and yesterday's temperature
    (buildings take time to warm up / cool down).
    """
    d = df.copy()
    d["T"] = d[temp]
    d["T_prev"] = _value_days_ago(d, "T", 1)
    t_eff = (d["T"] + d["T_prev"]) / 2 if inertia else d["T"]
    d["hdd"] = np.maximum(0, cold_base - t_eff)
    d["cdd"] = np.maximum(0, t_eff - heat_base)
    d["t"] = (d["date"] - T0).dt.days / 365.25            # years since 2016-01-01
    d["dow"] = d["weekday"].astype(str)                    # 1 = Monday ... 7 = Sunday
    d["month_c"] = d["month"].astype(str)
    names = d["holiday_name"].fillna("")
    d["holiday"] = d["is_holiday"].astype(int)
    # Holiday names come from the `holidays` library, in Portuguese.
    d["carnival_corpus"] = (names.str.contains("Carnaval|Corpus Christi") & ~d["is_holiday"]).astype(int)
    d["eve"] = (names.str.contains("Véspera") & ~d["is_holiday"]).astype(int)
    # Year-end holidays: 26–31 Dec and 2–6 Jan (non-holiday days).
    md = d["date"].dt.month * 100 + d["date"].dt.day
    d["year_end"] = (((md >= 1226) | md.between(102, 106)) & ~d["is_holiday"]).astype(int)
    d["covid"] = d["date"].between(*COVID).astype(int)
    d["day_type"] = day_type(d)
    return d


def add_lags(d: pd.DataFrame) -> pd.DataFrame:
    """Features known the day before (*forecast* approach).

    Requires `d` to already have hdd/cdd/holiday (from add_features) and to
    contain the days before the period to predict.
    """
    d = d.copy()
    for k in (1, 7):
        d[f"load_lag{k}"] = _value_days_ago(d, "load_mw", k)
        d[f"holiday_lag{k}"] = _value_days_ago(d, "holiday", k)
    d["hdd_lag1"] = _value_days_ago(d, "hdd", 1)
    d["cdd_lag1"] = _value_days_ago(d, "cdd", 1)
    return d
