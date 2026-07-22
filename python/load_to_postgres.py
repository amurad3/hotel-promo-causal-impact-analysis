"""
load_to_postgres.py
--------------------
Creates the hotel_promo database (if needed), applies sql/01_schema.sql, and
loads data/raw/*.csv into properties, treatment_assignment, and
daily_performance.

Usage:
    python python/load_to_postgres.py
"""

from __future__ import annotations

import os

import pandas as pd
import psycopg2
from sqlalchemy import create_engine

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
RAW_DIR = os.path.join(ROOT, "data", "raw")
SCHEMA_SQL = os.path.join(ROOT, "sql", "01_schema.sql")

DB_NAME = "hotel_promo"
PG_USER = os.environ.get("PGUSER", "postgres")
PG_HOST = os.environ.get("PGHOST", "localhost")
PG_PORT = os.environ.get("PGPORT", "5432")
PG_PASSWORD = os.environ.get("PGPASSWORD", "postgres")


def ensure_database() -> None:
    conn = psycopg2.connect(
        dbname="postgres", user=PG_USER, host=PG_HOST, port=PG_PORT, password=PG_PASSWORD
    )
    conn.autocommit = True
    with conn.cursor() as cur:
        cur.execute("SELECT 1 FROM pg_database WHERE datname = %s", (DB_NAME,))
        if cur.fetchone() is None:
            cur.execute(f"CREATE DATABASE {DB_NAME}")
            print(f"Created database '{DB_NAME}'.")
        else:
            print(f"Database '{DB_NAME}' already exists.")
    conn.close()


def apply_schema(engine) -> None:
    with open(SCHEMA_SQL, "r", encoding="utf-8") as f:
        schema_sql = f.read()
    with engine.begin() as conn:
        for statement in schema_sql.split(";"):
            statement = statement.strip()
            if statement:
                conn.exec_driver_sql(statement)
    print("Applied schema.")


def load_tables(engine) -> None:
    properties = pd.read_csv(os.path.join(RAW_DIR, "properties.csv"))
    treatment_assignment = pd.read_csv(os.path.join(RAW_DIR, "treatment_assignment.csv"))
    daily_performance = pd.read_csv(os.path.join(RAW_DIR, "daily_performance.csv"))

    properties.to_sql("properties", engine, if_exists="append", index=False)
    treatment_assignment.to_sql("treatment_assignment", engine, if_exists="append", index=False)
    daily_performance.to_sql("daily_performance", engine, if_exists="append", index=False)

    print(f"Loaded properties: {len(properties)} rows")
    print(f"Loaded treatment_assignment: {len(treatment_assignment)} rows")
    print(f"Loaded daily_performance: {len(daily_performance)} rows")


def main() -> None:
    ensure_database()
    engine = create_engine(f"postgresql+psycopg2://{PG_USER}:{PG_PASSWORD}@{PG_HOST}:{PG_PORT}/{DB_NAME}")
    apply_schema(engine)
    load_tables(engine)


if __name__ == "__main__":
    main()
