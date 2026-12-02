"""Download from the ONS verified-load API (carga verificada).

Known API problems (see docs/phase1_exploration.md):
- Empty fields that make the JSON invalid (`"val_cargammgd": ,`).
- Silent truncation on long ranges (~5,000 rows).
- Future intervals returned with load 0.0.
That is why data is downloaded month by month and each month is validated before saving.

The raw columns keep the API's original (Portuguese) field names, so they can be
traced back to the ONS documentation.
"""
from __future__ import annotations

import calendar
import json
import re
import time
from datetime import date, datetime, timedelta, timezone

import pandas as pd
import requests

from .config import ONS_AREA, RAW_DIR

URL = "https://apicarga.ons.org.br/prd/cargaverificada"
NUMERIC_COLUMNS = [
    "val_cargaglobal", "val_cargaglobalcons", "val_cargaglobalsmmgd",
    "val_cargasupervisionada", "val_carganaosupervisionada", "val_cargammgd",
    "val_consistencia",  # in MW, not a flag: almost always 0, sometimes a decimal
]
_EMPTY_FIELD = re.compile(r":\s*(?=[,}])")  # "field": ,  ->  "field": null,


def _parse(body: str) -> list[dict]:
    data = json.loads(_EMPTY_FIELD.sub(": null", body))
    if not isinstance(data, list):
        raise ValueError(f"Unexpected API response: {str(data)[:200]}")
    return data


def fetch_period(start: date, end: date, area: str = ONS_AREA, retries: int = 4) -> list[dict]:
    """One API request, with retries and growing waits."""
    params = {"dat_inicio": start.isoformat(), "dat_fim": end.isoformat(), "cod_areacarga": area}
    for attempt in range(1, retries + 1):
        try:
            r = requests.get(URL, params=params, timeout=180)
            r.raise_for_status()
            return _parse(r.text)
        except (requests.RequestException, ValueError) as exc:
            if attempt == retries:
                raise RuntimeError(f"Download failed for {start}..{end}: {type(exc).__name__}") from exc
            time.sleep(2 ** attempt)
    return []  # unreachable


def _days(start: date, end: date) -> set[str]:
    return {(start + timedelta(d)).isoformat() for d in range((end - start).days + 1)}


def fetch_month(year: int, month: int, area: str = ONS_AREA, force: bool = False) -> tuple[list[dict], dict]:
    """Download one full month and validate it.

    If the first response does not contain every day (truncation),
    the month is requested again week by week. Valid months are cached
    in data/raw/ons/ so the download is not repeated.
    """
    start = date(year, month, 1)
    end = date(year, month, calendar.monthrange(year, month)[1])
    expected = _days(start, end)
    cache = RAW_DIR / "ons" / f"{area}_{year}-{month:02d}.json"
    meta = cache.with_suffix(".meta.json")  # records what happened in the original download

    info = {"area": area, "month": start, "expected_days": len(expected), "from_cache": False,
            "truncated_first_response": False}

    if cache.exists() and meta.exists() and not force:
        rows = json.loads(cache.read_text(encoding="utf-8"))
        info["from_cache"] = True
        info["truncated_first_response"] = json.loads(meta.read_text())["truncated_first_response"]
    else:
        rows = fetch_period(start, end, area)
        if {r["dat_referencia"] for r in rows} != expected:
            info["truncated_first_response"] = True
            rows = []
            d = start
            while d <= end:
                chunk_end = min(d + timedelta(days=6), end)
                rows += fetch_period(d, chunk_end, area)
                d = chunk_end + timedelta(days=1)
                time.sleep(0.3)

    received = {r["dat_referencia"] for r in rows}
    keys = [r["din_referenciautc"] for r in rows]
    info.update({
        "rows": len(rows),
        "received_days": len(received & expected),
        "missing_days": sorted(expected - received),
        "out_of_range_days": sorted(received - expected),
        "duplicates": len(keys) - len(set(keys)),
    })
    info["ok"] = not info["missing_days"] and not info["out_of_range_days"]

    if info["ok"] and not info["from_cache"]:
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps(rows), encoding="utf-8")
        meta.write_text(json.dumps({
            "truncated_first_response": info["truncated_first_response"],
            "downloaded_at": datetime.now(timezone.utc).isoformat(),
        }))
    return rows, info


def to_dataframe(rows: list[dict], downloaded_at: datetime | None = None) -> pd.DataFrame:
    """Convert rows to proper types and drop exact duplicate timestamps.

    If a timestamp appears twice, keep the version with the most recent
    din_atualizacao (the latest ONS revision).
    """
    df = pd.DataFrame(rows)
    df["din_referenciautc"] = pd.to_datetime(df["din_referenciautc"], utc=True)
    df["din_atualizacao"] = pd.to_datetime(df["din_atualizacao"], utc=True)
    df["dat_referencia"] = pd.to_datetime(df["dat_referencia"]).dt.date
    for c in NUMERIC_COLUMNS:
        df[c] = pd.to_numeric(df[c], errors="coerce").astype("float64")
    df = (df.sort_values("din_atualizacao")
            .drop_duplicates(subset=["cod_areacarga", "din_referenciautc"], keep="last")
            .sort_values("din_referenciautc")
            .reset_index(drop=True))
    df["downloaded_at"] = downloaded_at or datetime.now(timezone.utc)
    return df.rename(columns={"cod_areacarga": "area"})
