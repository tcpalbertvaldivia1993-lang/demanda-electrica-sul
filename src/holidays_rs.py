"""National and state (RS) holidays, plus optional days off ("pontos facultativos").

Holiday names are kept in Portuguese, as returned by the `holidays` library.
"""
from __future__ import annotations

import holidays
import pandas as pd


def rs_holidays(first_year: int, last_year: int) -> pd.DataFrame:
    """One row per (date, name) with type: national, state or optional."""
    years = range(first_year, last_year + 1)
    national = holidays.Brazil(years=years)
    public_rs = holidays.Brazil(subdiv="RS", years=years)
    everything = holidays.Brazil(subdiv="RS", years=years, categories=("public", "optional"))

    rows = []
    for day in sorted(everything):
        for name in everything.get_list(day):
            if day in national and name in national.get_list(day):
                kind = "national"
            elif day in public_rs and name in public_rs.get_list(day):
                kind = "state"
            else:
                kind = "optional"
            rows.append({"date": day, "name": name, "type": kind})
    return pd.DataFrame(rows)
