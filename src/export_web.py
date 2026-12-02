"""Export the already-computed results to JSON for the static dashboard in web/.

The web page does not connect to Neon: it only reads these files. So no
credentials are needed in the browser or on Vercel.

Sources (no model is refitted):
- results/*.csv and selection_phase5.json (notebooks 03 and 04)
- the predictions table and v_daily_dataset in Neon

Usage:  .venv/bin/python -m src.export_web
"""
from __future__ import annotations

import json
from datetime import datetime, timezone

import numpy as np
import pandas as pd
from sqlalchemy import text

from .config import PROJECT_ROOT, RESULTS_DIR
from .data import day_type, load_dataset
from .db import get_engine

OUTPUT = PROJECT_ROOT / "web" / "data"

SEASON = {12: "summer", 1: "summer", 2: "summer", 3: "autumn", 4: "autumn", 5: "autumn",
          6: "winter", 7: "winter", 8: "winter", 9: "spring", 10: "spring", 11: "spring"}
SEASONS = ["summer", "autumn", "winter", "spring"]
RESIDUAL_MODELS = ["E6 selected", "P1 lags + calendar"]
MAIN_FLOOD_VERSION = "Jan–Apr median"


def _num(x, nd=1):
    """Rounded JSON number; NaN -> None."""
    if x is None or pd.isna(x):
        return None
    return round(float(x), nd)


def _list(series: pd.Series, nd=1) -> list:
    return [_num(v, nd) for v in series]


def _save(name: str, data) -> None:
    path = OUTPUT / name
    path.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"  {name}: {path.stat().st_size / 1024:.0f} KB")


def export_summary() -> None:
    met = pd.read_csv(RESULTS_DIR / "metrics.csv")
    effect = pd.read_csv(RESULTS_DIR / "temperature_effect.csv")
    sel = json.loads((RESULTS_DIR / "selection_phase5.json").read_text(encoding="utf-8"))
    floods = pd.read_csv(RESULTS_DIR / "floods_2024_summary.csv")

    metrics = [{
        "stage": r.stage, "approach": r.approach, "model": r.model, "split": r.split,
        "MAE": _num(r.MAE, 1), "RMSE": _num(r.RMSE, 1), "R2": _num(r.R2, 4), "n": int(r.n),
    } for r in met.itertuples()]

    effects = [{
        "without": r["without temperature"], "with": r["with temperature"],
        "rmse_without": _num(r["RMSE without"]), "rmse_with": _num(r["RMSE with"]),
        "reduction_pct": _num(r["RMSE reduction %"], 2),
        "r2_without": _num(r["R² without"], 4), "r2_with": _num(r["R² with"], 4),
    } for _, r in effect.iterrows()]

    flood_versions = [{
        "version": r["version"], "adjustment_pct": _num(r["adjustment_%"]), "start": r["start"],
        "last_day": r["last_affected_day"], "days": int(r["days"]),
        "mean_drop_pct": _num(r["mean_drop_%"]), "mean_drop_mw": _num(r["mean_drop_MW"], 0),
        "worst_day": r["worst_day"], "worst_day_pct": _num(r["worst_day_%"]),
        "energy_gwh": _num(r["energy_GWh"], 0),
    } for _, r in floods.iterrows()]

    _save("summary.json", {
        "generated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "selection": {
            "frozen_at": sel["frozen_at"],
            "cold_base": sel["explain_options"]["cold_base"],
            "heat_base": sel["explain_options"]["heat_base"],
            "extras": sel["chosen_extras"],
            "test": sel["test"],
            "final_fit": sel["final_fit"],
            "formulas": sel["formulas"],
        },
        "metrics": metrics,
        "temperature_effect": effects,
        "floods": flood_versions,
    })


def export_series(engine) -> pd.DataFrame:
    # The test was already evaluated (Phase 5); here it is only read for display.
    ds = load_dataset(engine, ("train", "val", "floods", "test"), allow_test=True)
    ds["day_type"] = day_type(ds)
    pred = pd.read_sql(text("SELECT model, date, split, actual_mw, pred_mw FROM predictions "
                            "WHERE stage = 'final'"), engine, parse_dates=["date"])

    split = pred.drop_duplicates("date").set_index("date")["split"]
    wide = pred.pivot(index="date", columns="model", values="pred_mw")
    df = ds.set_index("date").join(wide).join(split.rename("final_split"))
    df["final_split"] = df["final_split"].fillna("excluded")   # flood window and days without lags

    _save("series.json", {
        "date": [d.strftime("%Y-%m-%d") for d in df.index],
        "split": list(df["final_split"]),
        "day_type": list(df["day_type"]),
        "actual": _list(df["load_mw"]),
        "mmgd": _list(df["mmgd_mw"]),
        "temp": _list(df["temp_mean_wtd"], 2),
        "pred": {m: _list(df[m]) for m in wide.columns},
    })
    return pred.merge(ds[["date", "month", "weekday", "is_holiday", "is_optional_holiday", "holiday_name",
                          "temp_mean_wtd"]], on="date", how="left")


def export_residuals(r: pd.DataFrame) -> None:
    r = r[r.model.isin(RESIDUAL_MODELS)].copy()
    r["res"] = r.actual_mw - r.pred_mw
    r["res_pct"] = 100 * r.res / r.pred_mw
    r["season"] = r.month.map(SEASON)

    def agg(g):
        return pd.Series({"bias_pct": g.res_pct.mean(), "MAE": g.res.abs().mean(),
                          "RMSE": np.sqrt((g.res ** 2).mean()), "days": len(g)})

    seas = r.groupby(["model", "split", "season"]).apply(agg, include_groups=False).reset_index()
    by_season = [{"model": x.model, "split": x.split, "season": x.season,
                  "bias_pct": _num(x.bias_pct), "MAE": _num(x.MAE), "RMSE": _num(x.RMSE),
                  "days": int(x.days)} for x in seas.itertuples()]

    e6 = r[r.model == "E6 selected"].copy()
    names = {1: "Mon", 2: "Tue", 3: "Wed", 4: "Thu", 5: "Fri", 6: "Sat", 7: "Sun"}
    e6["day"] = np.where(e6.is_holiday, "holiday",
                         np.where(e6.is_optional_holiday, "optional", e6.weekday.map(names)))
    td = e6.groupby(["day", "split"])["res_pct"].agg(["mean", "std", "count"]).reset_index()
    by_day = [{"day": x.day, "split": x.split, "bias_pct": _num(x.mean),
               "sd_pct": _num(x.std), "days": int(x.count)} for x in td.itertuples()]

    worst = e6[e6.split == "test"].assign(a=lambda z: z.res.abs()).nlargest(15, "a")
    worst_days = [{"date": x.date.strftime("%Y-%m-%d"), "actual": _num(x.actual_mw, 0), "pred": _num(x.pred_mw, 0),
                   "res_pct": _num(x.res_pct), "temp": _num(x.temp_mean_wtd), "day": x.day,
                   "holiday": x.holiday_name if isinstance(x.holiday_name, str) else None}
                  for x in worst.itertuples()]

    _save("residuals.json", {"seasons": SEASONS, "by_season": by_season,
                             "by_day": by_day, "worst_test_e6": worst_days})


def export_floods() -> None:
    d = pd.read_csv(RESULTS_DIR / "floods_2024_daily.csv")
    summ = pd.read_csv(RESULTS_DIR / "floods_2024_summary.csv").set_index("version")
    _save("floods.json", {
        "version": MAIN_FLOOD_VERSION,
        "band7_pct": _num(summ.loc[MAIN_FLOOD_VERSION, "band7_%"], 2),
        "date": list(d.date),
        "actual": _list(d.load_mw),
        "expected": _list(d.expected_adj),
        "effect_pct": _list(d["effect_%"], 2),
        "effect_7d_pct": _list(d["effect_7d_%"], 2),
        "in_window": [bool(v) for v in d.in_window],
    })


def main() -> None:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    engine = get_engine()
    print("Exporting to web/data/:")
    export_summary()
    r = export_series(engine)
    export_residuals(r)
    export_floods()


if __name__ == "__main__":
    main()
