"""Fixed project parameters (decided in Phase 1).

Pinning the dates here makes runs reproducible:
results do not depend on the day the notebook is executed.
"""
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = PROJECT_ROOT / "data" / "raw"
SQL_DIR = PROJECT_ROOT / "sql"
RESULTS_DIR = PROJECT_ROOT / "results"

ONS_AREA = "RS"
TIMEZONE = "America/Sao_Paulo"

# Data period: the verified-load API starts on 2016-01-01.
# The end is the last complete month when Phase 2 started.
START_DATE = "2016-01-01"
END_DATE = "2026-10-31"

# Date-based split (Phase 1). 2024 is analysed separately (floods, Phase 4).
SPLITS = {
    "train": ("2016-01-01", "2022-12-31"),
    "val": ("2023-01-01", "2023-12-31"),
    "floods": ("2024-01-01", "2024-12-31"),
    "test": ("2025-01-01", "2026-10-31"),
}

# 2024 floods (Phase 4, notebook 03). Detected window (main version):
# 2024-04-30 → 2024-05-20. WIDENED window excluded from any fit:
# it covers the three counterfactual versions, the already-low days before and the doubtful June.
FLOOD_WINDOW_EXCLUDE = ("2024-04-27", "2024-06-30")

# First day with MMGD (distributed generation) included in val_cargaglobal (Phase 1).
MMGD_START = "2019-02-17"

# RS cities used for temperature.
# Population: IBGE, 2022 Census, table 4709 (queried via API on 2026-11-30).
CITIES = {
    "Porto Alegre": {"lat": -30.0346, "lon": -51.2177, "population_2022": 1_332_845, "ibge": "4314902"},
    "Caxias do Sul": {"lat": -29.1678, "lon": -51.1794, "population_2022": 463_501, "ibge": "4305108"},
    "Pelotas": {"lat": -31.7654, "lon": -52.3376, "population_2022": 325_685, "ibge": "4314407"},
    "Santa Maria": {"lat": -29.6842, "lon": -53.8069, "population_2022": 271_735, "ibge": "4316907"},
}
