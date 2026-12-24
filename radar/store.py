"""Put the collected files into the database:  python -m radar.store"""
import json
from datetime import datetime
from pathlib import Path

import psycopg

from .collect import ROOT
from .db import connect, create_tables

# %(name)s is filled in by the driver, never by us: an ad text can not become a command (SQL injection).
UPSERT = """
INSERT INTO jobs (board_id, external_id, title, location, workplace, url, description, published_at, first_seen, last_seen)
VALUES (%(board_id)s, %(external_id)s, %(title)s, %(location)s, %(workplace)s, %(url)s, %(description)s,
        %(published_at)s, %(now)s, %(now)s)
ON CONFLICT (board_id, external_id) DO UPDATE SET
    title = EXCLUDED.title, location = EXCLUDED.location, workplace = EXCLUDED.workplace, url = EXCLUDED.url,
    description = EXCLUDED.description, published_at = EXCLUDED.published_at, last_seen = EXCLUDED.last_seen,
    missing_since = NULL, closed_at = NULL  -- it is back
"""

MARK_MISSING = """
UPDATE jobs SET missing_since = %(now)s
WHERE board_id = %(board_id)s AND last_seen < %(now)s AND missing_since IS NULL
"""


def clean(value):
    """PostgreSQL text can not hold the character number zero, JSON can."""
    return value.replace("\x00", "") if isinstance(value, str) else value


def store_run(conn: psycopg.Connection, report: dict, jobs: list[dict]) -> dict[str, int] | None:
    """Everything or nothing: an error in the middle leaves the database as it was. None: nothing to do."""
    now = datetime.fromisoformat(report["collected_at"])
    with conn.transaction():
        latest = conn.execute("SELECT max(collected_at) FROM board_runs").fetchone()[0]
        if latest and now <= latest:
            return None  # stored before, or older than what we know
        missing = 0
        for board in report["boards"]:
            key = (board["source"], board["board"])
            conn.execute("INSERT INTO boards (source, board) VALUES (%s, %s) ON CONFLICT DO NOTHING", key)
            board_id = conn.execute("SELECT id FROM boards WHERE (source, board) = (%s, %s)", key).fetchone()[0]
            conn.execute("INSERT INTO board_runs VALUES (%s, %s, %s, %s, %s)",
                         (board_id, now, board["jobs"], board["unreadable"], board["error"]))
            if board["error"]:
                continue  # no answer is not an empty list
            rows = [{**{k: clean(v) for k, v in job.items()}, "board_id": board_id, "now": now}
                    for job in jobs if (job["source"], job["board"]) == key]
            with conn.cursor() as cursor:
                cursor.executemany(UPSERT, rows)
            if not board["unreadable"]:  # an ad we could not read may look missing, so then nobody is marked
                missing += conn.execute(MARK_MISSING, {"board_id": board_id, "now": now}).rowcount
        new = conn.execute("SELECT count(*) FROM jobs WHERE first_seen = %s", (now,)).fetchone()[0]
    return {"ads": len(jobs), "new": new, "missing": missing}


def main() -> None:
    with connect() as conn:
        create_tables(conn)
        for run_file in sorted((ROOT / "data").glob("run-*.json")):
            report = json.loads(run_file.read_text(encoding="utf-8"))
            lines = run_file.with_name(run_file.name.replace("run-", "jobs-")).with_suffix(".jsonl")
            with lines.open(encoding="utf-8") as file:
                result = store_run(conn, report, [json.loads(line) for line in file])
            print(f"{run_file.stem}: " + ("already stored" if result is None else
                  ", ".join(f"{count} {name}" for name, count in result.items())))


if __name__ == "__main__":
    main()
