"""The ads over HTTP:  uvicorn radar.api:app"""
from collections.abc import Iterator
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Annotated, Literal

import psycopg
from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.responses import JSONResponse
from psycopg.rows import dict_row
from pydantic import BaseModel

from .db import connect, create_tables
from .models import Workplace


@asynccontextmanager
async def prepare(app: FastAPI):
    with connect() as conn:
        create_tables(conn)
    yield


app = FastAPI(title="Remote job radar", version="0.3.0", lifespan=prepare)


def database() -> Iterator[psycopg.Connection]:
    """One connection for each request, closed at the end also when something fails."""
    with connect() as conn:
        conn.row_factory = dict_row
        yield conn


Database = Annotated[psycopg.Connection, Depends(database)]


class JobSummary(BaseModel):
    id: int
    board: str
    title: str
    location: str
    workplace: Workplace
    url: str
    published_at: datetime | None
    first_seen: datetime
    status: Literal["open", "missing", "closed"]
    viewed: bool


class JobDetail(JobSummary):
    description: str


class JobPage(BaseModel):
    total: int
    jobs: list[JobSummary]


@app.exception_handler(psycopg.OperationalError)
def no_database(request: Request, error: psycopg.OperationalError) -> JSONResponse:
    return JSONResponse({"detail": "the database does not answer"}, status_code=503)


@app.get("/jobs")
def list_jobs(
    db: Database,
    title: Annotated[list[str], Query(description="Any of these in the title")] = [],
    place: Annotated[list[str], Query(description="Any of these in the location")] = [],
    workplace: Annotated[list[Workplace], Query()] = [],
    status: Literal["open", "missing", "closed"] = "open",
    seen_since: Annotated[datetime | None, Query(description="First collected at or after this moment")] = None,
    hide_viewed: bool = True,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> JobPage:
    # The conditions are fixed text; what the caller sends only travels as a value.
    where, values = ["status = %(status)s"], {"status": status, "limit": limit, "offset": offset}
    if hide_viewed:
        where.append("NOT viewed")
    if title:
        where.append("EXISTS (SELECT 1 FROM unnest(%(title)s::text[]) w WHERE strpos(plain(title), plain(w)) > 0)")
        values["title"] = title
    if place:
        where.append("EXISTS (SELECT 1 FROM unnest(%(place)s::text[]) w WHERE strpos(plain(location), plain(w)) > 0)")
        values["place"] = place
    if workplace:
        where.append("workplace = ANY(%(workplace)s)")
        values["workplace"] = [str(kind) for kind in workplace]
    if seen_since:
        where.append("first_seen >= %(seen_since)s")
        values["seen_since"] = seen_since
    condition = " AND ".join(where)
    total = db.execute(f"SELECT count(*) AS n FROM job_list WHERE {condition}", values).fetchone()["n"]
    jobs = db.execute(f"""SELECT * FROM job_list WHERE {condition}
                          ORDER BY published_at DESC NULLS LAST, id LIMIT %(limit)s OFFSET %(offset)s""", values).fetchall()
    return JobPage(total=total, jobs=jobs)


@app.get("/jobs/{job_id}")
def get_job(job_id: int, db: Database) -> JobDetail:
    job = db.execute("SELECT * FROM job_list WHERE id = %s", (job_id,)).fetchone()
    if job is None:
        raise HTTPException(404, "no such ad")
    return JobDetail(**job)


@app.put("/jobs/{job_id}/viewed", status_code=204)
def mark_viewed(job_id: int, db: Database) -> None:
    get_job(job_id, db)  # 404 when it does not exist
    db.execute("INSERT INTO viewed (job_id) VALUES (%s) ON CONFLICT DO NOTHING", (job_id,))


@app.delete("/jobs/{job_id}/viewed", status_code=204)
def unmark_viewed(job_id: int, db: Database) -> None:
    get_job(job_id, db)
    db.execute("DELETE FROM viewed WHERE job_id = %s", (job_id,))


@app.get("/health")
def health(db: Database) -> dict[str, datetime | int | None]:
    """An old last_collected means that the ads are old too, even when everything else works."""
    return db.execute("""SELECT (SELECT max(collected_at) FROM board_runs) AS last_collected,
                                (SELECT count(*) FROM job_list WHERE status = 'open') AS open_ads""").fetchone()
