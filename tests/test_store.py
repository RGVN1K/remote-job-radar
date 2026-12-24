"""These tests use a real PostgreSQL, because the rules live in SQL. Without a database they are skipped."""
import copy

import psycopg
import pytest

from radar.check import check_missing
from radar.store import store_run


def run(day, *ids, error=None, unreadable=0, source="lever", **changes):
    report = {"collected_at": f"2026-12-{day:02}T10:00:00+00:00",
              "boards": [{"source": source, "board": "acme", "jobs": len(ids), "error": error, "unreadable": unreadable}]}
    jobs = [{"source": source, "board": "acme", "external_id": i, "title": f"Job {i}", "location": "Istanbul",
             "workplace": "remote", "url": f"https://example.com/{i}", "description": "Text", "published_at": None,
             **changes} for i in ids]
    return report, jobs


def status(conn):
    return dict(conn.execute("SELECT external_id, status FROM job_list").fetchall())


def test_new_and_missing(conn):
    assert store_run(conn, *run(1, "a", "b")) == {"ads": 2, "new": 2, "missing": 0}
    assert store_run(conn, *run(2, "b", "c")) == {"ads": 2, "new": 1, "missing": 1}
    assert status(conn) == {"a": "missing", "b": "open", "c": "open"}


def test_same_run_twice_changes_nothing(conn):
    store_run(conn, *run(2, "a"))
    assert store_run(conn, *run(2, "a")) is None
    assert store_run(conn, *run(1, "b")) is None  # older than what is known
    assert status(conn) == {"a": "open"}


@pytest.mark.parametrize("problem", [{"error": "HTTP 500"}, {"unreadable": 1}])
def test_a_bad_answer_marks_nobody_missing(conn, problem):
    store_run(conn, *run(1, "a", "b"))
    store_run(conn, *run(2, **problem))
    assert status(conn) == {"a": "open", "b": "open"}


def test_an_ad_that_returns_is_open_and_keeps_its_first_day(conn):
    store_run(conn, *run(1, "a"))
    store_run(conn, *run(2))
    check_missing(conn, status=lambda url: 404, pause=0)
    assert status(conn) == {"a": "closed"}
    store_run(conn, *run(3, "a", title="New title"))
    assert status(conn) == {"a": "open"}
    title, first = conn.execute("SELECT title, first_seen FROM jobs").fetchone()
    assert title == "New title" and first.day == 1


@pytest.mark.parametrize("code, expected", [(404, "closed"), (200, "missing"), (503, "missing"), (None, "missing")])
def test_only_not_found_closes_an_ad(conn, code, expected):
    store_run(conn, *run(1, "a"))
    store_run(conn, *run(2))
    check_missing(conn, status=lambda url: code, pause=0)
    assert status(conn) == {"a": expected}


def test_ashby_is_not_guessed(conn):
    store_run(conn, *run(1, "a", source="ashby"))
    store_run(conn, *run(2, source="ashby"))
    assert check_missing(conn, status=lambda url: 404, pause=0) == {"not clear": 1}
    assert status(conn) == {"a": "missing"}


def test_an_error_in_the_middle_saves_nothing(conn):
    report, jobs = run(1, "a", "b")
    broken = copy.deepcopy(jobs)
    broken[1]["workplace"] = "on the moon"
    with pytest.raises(psycopg.errors.CheckViolation):
        store_run(conn, report, broken)
    assert status(conn) == {}
    assert store_run(conn, report, jobs)["new"] == 2


def test_an_ad_text_is_never_a_command(conn):
    nasty = "'); DROP TABLE jobs; --\x00"
    store_run(conn, *run(1, "a", description=nasty))
    assert conn.execute("SELECT description FROM jobs").fetchone()[0] == nasty.rstrip("\x00")


def test_viewed_is_apart_from_status(conn):
    store_run(conn, *run(1, "a"))
    conn.execute("INSERT INTO viewed (job_id) SELECT id FROM jobs")
    store_run(conn, *run(2))
    assert conn.execute("SELECT status, viewed FROM job_list").fetchone() == ("missing", True)
