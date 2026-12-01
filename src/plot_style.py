"""Estilo común de gráficos (paleta de referencia validada, modo claro).

Colores por función:
- SERIE: color de una sola serie (azul, slot 1).
- CATEG: hasta 3 categorías en el mismo gráfico. Con dispersión solo
  los 3 primeros slots se distinguen bien con daltonismo.
"""
from pathlib import Path

import matplotlib as mpl
import matplotlib.pyplot as plt

from .config import PROJECT_ROOT

FIG_DIR = PROJECT_ROOT / "figures"

TEXTO = "#191919"
TEXTO_2 = "#666666"
GRID = "#e6e6e6"
SUPERFICIE = "#ffffff"
SERIE = "#257de0"
SERIE_OSCURA = "#0f4a96"   # azul paso 650: línea de tendencia sobre la serie diaria
NEUTRO = "#b3b3b3"
CATEG = ["#257de0", "#f47230", "#00b894"]  # azul, naranja, aqua (en este orden, nunca ciclado)
SOMBRA = "#efefef"          # sombreado de períodos (COVID, etc.)


def aplicar():
    mpl.rcParams.update({
        "figure.facecolor": SUPERFICIE, "axes.facecolor": SUPERFICIE,
        "savefig.facecolor": SUPERFICIE, "figure.dpi": 110, "savefig.dpi": 150,
        "font.size": 10, "axes.titlesize": 12, "axes.titleweight": "bold",
        "axes.titlelocation": "left", "axes.labelsize": 10,
        "text.color": TEXTO, "axes.labelcolor": TEXTO_2,
        "xtick.color": TEXTO_2, "ytick.color": TEXTO_2,
        "axes.edgecolor": "#cccccc", "axes.spines.top": False, "axes.spines.right": False,
        "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6,
        "axes.axisbelow": True, "lines.linewidth": 2,
        "legend.frameon": False, "legend.fontsize": 9,
        "axes.prop_cycle": mpl.cycler(color=CATEG),
    })


def guardar(fig, nombre: str):
    FIG_DIR.mkdir(exist_ok=True)
    fig.savefig(FIG_DIR / nombre, bbox_inches="tight")
    return FIG_DIR / nombre
