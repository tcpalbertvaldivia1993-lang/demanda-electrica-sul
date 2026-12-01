"""Feriados nacionales, estatales (RS) y puntos facultativos."""
from __future__ import annotations

import holidays
import pandas as pd


def feriados_rs(anio_ini: int, anio_fin: int) -> pd.DataFrame:
    """Una fila por (fecha, nombre) con tipo: nacional, estadual o facultativo."""
    anios = range(anio_ini, anio_fin + 1)
    nacionales = holidays.Brazil(years=anios)
    publicos_rs = holidays.Brazil(subdiv="RS", years=anios)
    todos = holidays.Brazil(subdiv="RS", years=anios, categories=("public", "optional"))

    filas = []
    for fecha in sorted(todos):
        for nombre in todos.get_list(fecha):
            if fecha in nacionales and nombre in nacionales.get_list(fecha):
                tipo = "nacional"
            elif fecha in publicos_rs and nombre in publicos_rs.get_list(fecha):
                tipo = "estadual"
            else:
                tipo = "facultativo"
            filas.append({"fecha": fecha, "nombre": nombre, "tipo": tipo})
    return pd.DataFrame(filas)
