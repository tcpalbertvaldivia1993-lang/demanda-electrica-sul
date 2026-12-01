"""Conexión a Neon (PostgreSQL).

La URL se lee de DATABASE_URL en .env y nunca se imprime,
ni siquiera en los mensajes de error.
"""
import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def get_engine() -> Engine:
    load_dotenv(PROJECT_ROOT / ".env")
    url = os.getenv("DATABASE_URL")
    if not url:
        raise RuntimeError(
            "Falta DATABASE_URL. Copia .env.example a .env y complétalo."
        )
    # SQLAlchemy usa psycopg2 por defecto; forzamos psycopg (v3).
    if url.startswith("postgresql://"):
        url = "postgresql+psycopg://" + url[len("postgresql://"):]
    # hide_parameters evita que valores de consultas aparezcan en errores.
    return create_engine(url, pool_pre_ping=True, hide_parameters=True)


def run_sql_file(engine: Engine, path: str | Path) -> None:
    """Ejecuta un archivo .sql completo dentro de una transacción."""
    sql = Path(path).read_text(encoding="utf-8")
    with engine.begin() as conn:
        conn.exec_driver_sql(sql)


def upsert_df(engine: Engine, df, tabla: str, pk: list[str], chunksize: int = 2000) -> int:
    """Inserta un DataFrame; si la clave ya existe, actualiza la fila.

    Pasos: copia a una tabla de staging -> INSERT ... ON CONFLICT DO UPDATE
    -> borra la staging. Ejecutarlo dos veces deja el mismo resultado
    (idempotente) y recoge las revisiones del ONS.
    """
    stg = f"stg_{tabla}"
    cols = list(df.columns)
    lista = ", ".join(cols)
    resto = [c for c in cols if c not in pk]
    accion = ("DO UPDATE SET " + ", ".join(f"{c} = EXCLUDED.{c}" for c in resto)) if resto else "DO NOTHING"
    with engine.begin() as conn:
        df.to_sql(stg, conn, if_exists="replace", index=False, method="multi", chunksize=chunksize)
        res = conn.exec_driver_sql(
            f"INSERT INTO {tabla} ({lista}) SELECT {lista} FROM {stg} "
            f"ON CONFLICT ({', '.join(pk)}) {accion}"
        )
        conn.exec_driver_sql(f"DROP TABLE {stg}")
    return res.rowcount


def check_connection() -> str:
    """Devuelve 'OK' si Neon responde, sin mostrar la URL."""
    try:
        with get_engine().connect() as conn:
            conn.execute(text("SELECT 1"))
        return "OK"
    except RuntimeError:
        raise
    except Exception as exc:  # no propagamos el mensaje: podría incluir el host
        return f"ERROR de conexión ({type(exc).__name__})"


if __name__ == "__main__":
    print("Conexión a Neon:", check_connection())
