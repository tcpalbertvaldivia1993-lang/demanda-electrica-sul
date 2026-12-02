"""Connection to Neon (PostgreSQL).

The URL is read from DATABASE_URL in .env and is never printed,
not even in error messages.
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
            "DATABASE_URL is missing. Copy .env.example to .env and fill it in."
        )
    # SQLAlchemy uses psycopg2 by default; force psycopg (v3).
    if url.startswith("postgresql://"):
        url = "postgresql+psycopg://" + url[len("postgresql://"):]
    # hide_parameters keeps query values out of error messages.
    return create_engine(url, pool_pre_ping=True, hide_parameters=True)


def run_sql_file(engine: Engine, path: str | Path) -> None:
    """Run a whole .sql file inside one transaction."""
    sql = Path(path).read_text(encoding="utf-8")
    with engine.begin() as conn:
        conn.exec_driver_sql(sql)


def upsert_df(engine: Engine, df, table: str, pk: list[str], chunksize: int = 2000) -> int:
    """Insert a DataFrame; if the key already exists, update the row.

    Steps: copy into a staging table -> INSERT ... ON CONFLICT DO UPDATE
    -> drop the staging table. Running it twice gives the same result
    (idempotent) and picks up ONS revisions.
    """
    stg = f"stg_{table}"
    cols = list(df.columns)
    col_list = ", ".join(cols)
    rest = [c for c in cols if c not in pk]
    action = ("DO UPDATE SET " + ", ".join(f"{c} = EXCLUDED.{c}" for c in rest)) if rest else "DO NOTHING"
    with engine.begin() as conn:
        df.to_sql(stg, conn, if_exists="replace", index=False, method="multi", chunksize=chunksize)
        res = conn.exec_driver_sql(
            f"INSERT INTO {table} ({col_list}) SELECT {col_list} FROM {stg} "
            f"ON CONFLICT ({', '.join(pk)}) {action}"
        )
        conn.exec_driver_sql(f"DROP TABLE {stg}")
    return res.rowcount


def check_connection() -> str:
    """Return 'OK' if Neon answers, without showing the URL."""
    try:
        with get_engine().connect() as conn:
            conn.execute(text("SELECT 1"))
        return "OK"
    except RuntimeError:
        raise
    except Exception as exc:  # do not propagate the message: it could include the host
        return f"Connection ERROR ({type(exc).__name__})"


if __name__ == "__main__":
    print("Neon connection:", check_connection())
