"""Reading the daily dataset from Neon, with test-set protection."""
from __future__ import annotations

import pandas as pd
from sqlalchemy import text
from sqlalchemy.engine import Engine

from .config import SPLITS


def load_dataset(engine: Engine, splits=("train", "val"), valid_only: bool = True,
                 allow_test: bool = False) -> pd.DataFrame:
    """Read v_daily_dataset for the requested splits and add a `split` column.

    The test set can only be read with allow_test=True, so that no exploratory
    or selection analysis touches it by accident.
    """
    splits = tuple(splits)
    unknown = set(splits) - set(SPLITS)
    if unknown:
        raise ValueError(f"Unknown splits: {unknown}")
    if "test" in splits and not allow_test:
        raise PermissionError("The test set is only read in the final evaluation (allow_test=True).")

    parts = []
    with engine.connect() as conn:
        for name in splits:
            start, end = SPLITS[name]
            df = pd.read_sql(
                text("SELECT * FROM v_daily_dataset WHERE date BETWEEN :start AND :end ORDER BY date"),
                conn, params={"start": start, "end": end},
            )
            df["split"] = name
            parts.append(df)
    df = pd.concat(parts, ignore_index=True)
    df["date"] = pd.to_datetime(df["date"])
    if valid_only:
        df = df[df["complete_day"]].copy()
    return df.sort_values("date").reset_index(drop=True)


def day_type(df: pd.DataFrame) -> pd.Series:
    """Weekday / Saturday / Sunday or holiday (optional days off count as weekdays)."""
    t = pd.Series("Weekday", index=df.index)
    t[df["weekday"] == 6] = "Saturday"
    t[(df["weekday"] == 7) | df["is_holiday"]] = "Sunday or holiday"
    return t
