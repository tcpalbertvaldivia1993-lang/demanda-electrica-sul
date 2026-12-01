"""Parámetros fijos del proyecto (decididos en la Fase 1).

Fijar las fechas aquí hace que las ejecuciones sean reproducibles:
el resultado no depende del día en que se ejecuta el notebook.
"""
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = PROJECT_ROOT / "data" / "raw"
SQL_DIR = PROJECT_ROOT / "sql"

AREA_ONS = "RS"
ZONA_HORARIA = "America/Sao_Paulo"

# Período de datos: la API de carga verificada empieza en 2016-01-01.
# El final es el último mes completo al iniciar la Fase 2.
FECHA_INICIO = "2016-01-01"
FECHA_FIN = "2026-10-31"

# División por fechas (Fase 1). 2024 se analiza aparte (inundaciones, Fase 4).
CONJUNTOS = {
    "train": ("2016-01-01", "2022-12-31"),
    "val": ("2023-01-01", "2023-12-31"),
    "inundaciones": ("2024-01-01", "2024-12-31"),
    "test": ("2025-01-01", "2026-10-31"),
}

# Inundaciones de 2024 (Fase 4, notebook 03). Ventana detectada (versión principal):
# 2024-04-30 → 2024-05-20. Ventana AMPLIADA que se excluye de cualquier ajuste:
# cubre las tres versiones del contrafactual, los días previos ya bajos y el junio dudoso.
VENTANA_INUNDACION_EXCLUIR = ("2024-04-27", "2024-06-30")

# Primer día con MMGD dentro de val_cargaglobal (Fase 1).
INICIO_MMGD = "2019-02-17"

# Ciudades de RS para la temperatura.
# Población: IBGE, Censo 2022, tabla 4709 (consultada vía API el 2026-11-30).
CIUDADES = {
    "Porto Alegre": {"lat": -30.0346, "lon": -51.2177, "poblacion_2022": 1_332_845, "ibge": "4314902"},
    "Caxias do Sul": {"lat": -29.1678, "lon": -51.1794, "poblacion_2022": 463_501, "ibge": "4305108"},
    "Pelotas": {"lat": -31.7654, "lon": -52.3376, "poblacion_2022": 325_685, "ibge": "4314407"},
    "Santa Maria": {"lat": -29.6842, "lon": -53.8069, "poblacion_2022": 271_735, "ibge": "4316907"},
}
