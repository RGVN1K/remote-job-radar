"""The database connection of one request."""
from collections.abc import Iterator
from typing import Annotated

import psycopg
from fastapi import Depends
from psycopg.rows import dict_row

from .db import connect


def database() -> Iterator[psycopg.Connection]:
    """One connection for each request, closed at the end also when something fails."""
    with connect() as conn:
        conn.row_factory = dict_row
        yield conn


Database = Annotated[psycopg.Connection, Depends(database)]
