import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg.rows import dict_row

from radar import api, database
from radar.store import store_run
from test_store import run


@pytest.fixture
def client(conn):
    report, jobs = run(1, "a", "b", "c", "d")
    for job, title, location, workplace, published in zip(
            jobs, ["Junior Engineer", "Senior Engineer", "Graduate Analyst", "Chef"],
            ["İstanbul", "Berlin", "Türkiye, Remote", "Istanbul"], ["hybrid", "remote", "unknown", "onsite"],
            ["2026-11-01", "2026-12-01", "2026-12-10", None]):
        job.update(title=title, location=location, workplace=workplace,
                   published_at=published and f"{published}T00:00:00+00:00")
    store_run(conn, report, jobs)
    conn.row_factory = dict_row
    api.app.dependency_overrides[database.database] = lambda: conn
    yield TestClient(api.app)  # without "with": the start-up step would touch the real database
    api.app.dependency_overrides.clear()


def titles(client, query=""):
    answer = client.get(f"/jobs{query}")
    assert answer.status_code == 200, answer.text
    return [job["title"] for job in answer.json()["jobs"]]


def test_newest_first_and_unknown_dates_last(client):
    assert titles(client) == ["Graduate Analyst", "Senior Engineer", "Junior Engineer", "Chef"]


@pytest.mark.parametrize("query, expected", [
    ("?place=istanbul", ["Junior Engineer", "Chef"]),  # finds İstanbul and Istanbul
    ("?place=TÜRKİYE", ["Graduate Analyst"]),
    ("?title=junior&title=graduate", ["Graduate Analyst", "Junior Engineer"]),
    ("?workplace=remote&workplace=hybrid", ["Senior Engineer", "Junior Engineer"]),
    ("?title=engineer&place=berlin", ["Senior Engineer"]),
    ("?title=%25", []),  # a % is a letter here, not "everything"
    ("?title=' OR 1=1 --", []),
    ("?status=closed", []),
    ("?seen_since=2026-12-02T00:00:00Z", [])])
def test_filters(client, query, expected):
    assert titles(client, query) == expected


def test_pages_do_not_overlap_and_total_is_for_all(client):
    first, second = client.get("/jobs?limit=3").json(), client.get("/jobs?limit=3&offset=3").json()
    assert first["total"] == second["total"] == 4
    assert len({job["id"] for job in first["jobs"] + second["jobs"]}) == 4


def test_viewed_ads_step_back(client):
    job = client.get("/jobs?title=junior").json()["jobs"][0]
    for _ in range(2):  # saying it twice is no problem
        assert client.put(f"/jobs/{job['id']}/viewed").status_code == 204
    assert titles(client, "?title=junior") == []
    assert titles(client, "?title=junior&hide_viewed=false") == ["Junior Engineer"]
    client.delete(f"/jobs/{job['id']}/viewed")
    assert titles(client, "?title=junior") == ["Junior Engineer"]


def test_text_only_in_the_detail(client):
    job = client.get("/jobs").json()["jobs"][0]
    assert "description" not in job
    assert client.get(f"/jobs/{job['id']}").json()["description"] == "Text"


def test_unknown_ad(client):
    assert client.get("/jobs/999999").status_code == 404
    assert client.put("/jobs/999999/viewed").status_code == 404


@pytest.mark.parametrize("query", ["?limit=0", "?limit=1000", "?workplace=moon", "?offset=-1", "?status=maybe"])
def test_bad_questions_are_refused(client, query):
    assert client.get(f"/jobs{query}").status_code == 422


def test_health(client):
    assert client.get("/health").json() == {"last_collected": "2026-12-01T10:00:00Z", "open_ads": 4}


def test_no_database_is_503_not_a_crash(monkeypatch):
    def down():
        raise psycopg.OperationalError("down")
    monkeypatch.setattr(database, "connect", down)
    assert TestClient(api.app).get("/jobs").status_code == 503
