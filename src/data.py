"""Lectura del dataset diario desde Neon, con protección del test."""
from __future__ import annotations

import pandas as pd
from sqlalchemy import text
from sqlalchemy.engine import Engine

from .config import CONJUNTOS


def cargar_dataset(engine: Engine, conjuntos=("train", "val"), solo_validos: bool = True,
                   permitir_test: bool = False) -> pd.DataFrame:
    """Lee v_dataset_diario para los conjuntos pedidos y añade la columna `conjunto`.

    El test solo se puede leer con permitir_test=True: así ningún análisis
    exploratorio ni de selección lo toca por accidente.
    """
    conjuntos = tuple(conjuntos)
    desconocidos = set(conjuntos) - set(CONJUNTOS)
    if desconocidos:
        raise ValueError(f"Conjuntos desconocidos: {desconocidos}")
    if "test" in conjuntos and not permitir_test:
        raise PermissionError("El test solo se lee en la evaluación final (permitir_test=True).")

    partes = []
    with engine.connect() as conn:
        for nombre in conjuntos:
            ini, fin = CONJUNTOS[nombre]
            df = pd.read_sql(
                text("SELECT * FROM v_dataset_diario WHERE fecha BETWEEN :ini AND :fin ORDER BY fecha"),
                conn, params={"ini": ini, "fin": fin},
            )
            df["conjunto"] = nombre
            partes.append(df)
    df = pd.concat(partes, ignore_index=True)
    df["fecha"] = pd.to_datetime(df["fecha"])
    if solo_validos:
        df = df[df["dia_completo"]].copy()
    return df.sort_values("fecha").reset_index(drop=True)


def tipo_dia(df: pd.DataFrame) -> pd.Series:
    """Laborable / sábado / domingo o feriado (los facultativos cuentan como laborables)."""
    t = pd.Series("Laborable", index=df.index)
    t[df["dia_semana"] == 6] = "Sábado"
    t[(df["dia_semana"] == 7) | df["es_feriado"]] = "Domingo o feriado"
    return t
