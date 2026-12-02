"""Shared chart style (validated reference palette, light mode).

Colours by role:
- SERIES: colour of a single series (blue, slot 1).
- CATEG: up to 3 categories in the same chart. In scatter plots only
  the first 3 slots stay distinguishable for colour-blind readers.
"""
import matplotlib as mpl

from .config import PROJECT_ROOT

FIG_DIR = PROJECT_ROOT / "figures"

TEXT = "#191919"
TEXT_2 = "#666666"
GRID = "#e6e6e6"
SURFACE = "#ffffff"
SERIES = "#257de0"
SERIES_DARK = "#0f4a96"    # blue step 650: trend line over the daily series
NEUTRAL = "#b3b3b3"
CATEG = ["#257de0", "#f47230", "#00b894"]  # blue, orange, aqua (in this order, never cycled)
SHADE = "#efefef"           # shading for periods (COVID, etc.)


def apply():
    mpl.rcParams.update({
        "figure.facecolor": SURFACE, "axes.facecolor": SURFACE,
        "savefig.facecolor": SURFACE, "figure.dpi": 110, "savefig.dpi": 150,
        "font.size": 10, "axes.titlesize": 12, "axes.titleweight": "bold",
        "axes.titlelocation": "left", "axes.labelsize": 10,
        "text.color": TEXT, "axes.labelcolor": TEXT_2,
        "xtick.color": TEXT_2, "ytick.color": TEXT_2,
        "axes.edgecolor": "#cccccc", "axes.spines.top": False, "axes.spines.right": False,
        "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6,
        "axes.axisbelow": True, "lines.linewidth": 2,
        "legend.frameon": False, "legend.fontsize": 9,
        "axes.prop_cycle": mpl.cycler(color=CATEG),
    })


def save(fig, name: str):
    FIG_DIR.mkdir(exist_ok=True)
    fig.savefig(FIG_DIR / name, bbox_inches="tight")
    return FIG_DIR / name
