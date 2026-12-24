import os
import uuid

import psycopg
import pytest
from psycopg import sql

from radar.db import connect, create_tables


@pytest.fixture
def conn():
    try:
        connection = connect()
    except psycopg.OperationalError:
        if os.environ.get("CI"):  # on GitHub a skipped test would look like a passed one
            raise
        pytest.skip("no database: docker compose up -d")
    name = sql.Identifier(f"test_{uuid.uuid4().hex[:8]}")  # a corner of its own, real data is never touched
    connection.execute(sql.SQL("CREATE SCHEMA {}").format(name))
    connection.execute(sql.SQL("SET search_path TO {}").format(name))
    create_tables(connection)
    connection.commit()
    yield connection
    connection.rollback()
    connection.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(name))
    connection.commit()
    connection.close()
