"""Connection to PostgreSQL."""
import os
from pathlib import Path

import psycopg

LOCAL = "postgresql://radar:radar@localhost:5433/radar"  # the database of docker-compose.yml


def connect(url: str | None = None) -> psycopg.Connection:
    # UTC on every computer: otherwise the same ad can get another day on another machine.
    return psycopg.connect(url or os.environ.get("DATABASE_URL", LOCAL), connect_timeout=5, options="-c timezone=UTC")


def create_tables(conn: psycopg.Connection) -> None:
    conn.execute(Path(__file__).with_name("schema.sql").read_text(encoding="utf-8"))
