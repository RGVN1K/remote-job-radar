import pytest
from fastapi.testclient import TestClient
from psycopg.rows import dict_row, tuple_row

from radar import collect, find, sample
from radar.api import app
from radar.database import database
from radar.sample import choose, draw
from radar.store import store_run
from test_store import run


def ads(n, stratum="likely", start=0):
    return [(start + i, "acme", f"{stratum} {i}", stratum) for i in range(n)]


def test_the_choice_is_the_same_every_time_and_has_the_right_size():
    pool = ads(300) + ads(300, "possible", 300) + ads(300, "unlikely", 600)
    first = choose(pool, sample.SIZES)
    assert first == choose(pool, sample.SIZES)
    assert len(first) == len({ad for ad, _, _ in first}) == 150
    assert sum(split == "dev" for _, _, split in first) == 50


def test_the_same_ad_for_many_places_stays_in_one_split():
    pool = [(family * 10 + i, "acme", f"title {family}", "likely") for family in range(40) for i in range(8)]
    splits = {}
    for ad, _, split in choose(pool, {"likely": 60}):
        splits.setdefault(ad // 10, []).append(split)
    assert all(len(set(s)) == 1 and len(s) <= 2 for s in splits.values())


@pytest.fixture
def client(conn):
    report, jobs = run(1, "a", "b", "c")
    for job, title in zip(jobs, ["Data Analyst", "Senior Data Analyst", "Chef"]):
        job.update(title=title)
    store_run(conn, report, jobs)
    draw(conn, {"likely": 5, "possible": 5, "unlikely": 5})
    conn.row_factory = dict_row
    app.dependency_overrides[database] = lambda: conn
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_rough_groups(client, conn):
    rows = conn.execute("SELECT title, stratum FROM sample").fetchall()
    assert {r["title"]: r["stratum"] for r in rows} == {
        "Data Analyst": "likely", "Senior Data Analyst": "possible", "Chef": "possible"}


def test_a_sample_is_drawn_only_once(client, conn):
    conn.row_factory = tuple_row
    with pytest.raises(SystemExit):
        draw(conn)


def test_label_until_the_end_and_correct_one(client, conn):
    for done in range(3):
        answer = client.get("/label/ads").json()
        assert answer["done"] == done
        assert not {"stratum", "split"} & answer["ad"].keys()
        body = {"place": "yes", "field": "other"} if done else {"place": "no", "field": "qa", "level": "yes"}
        assert client.put(f"/label/{answer['ad']['job_id']}", json=body).status_code == 204
    assert client.get("/label/ads").json()["ad"] is None
    first = client.get("/label/ads?turn=1").json()["ad"]
    assert first["field"] == "qa"
    client.put(f"/label/{first['job_id']}", json={"place": "yes", "field": "other", "level": "yes"})
    assert conn.execute("SELECT count(*) AS n FROM labels").fetchone()["n"] == 3
    assert client.get("/label/ads?turn=1").json()["ad"]["level"] is None


@pytest.mark.parametrize("body", [{"place": "yes", "field": "qa"}, {"place": "maybe", "field": "other"}, {}])
def test_half_answers_are_refused(client, body):
    ad = client.get("/label/ads").json()["ad"]
    assert client.put(f"/label/{ad['job_id']}", json=body).status_code == 422


def test_export_has_no_texts(client, conn, tmp_path, monkeypatch):
    ad = client.get("/label/ads").json()["ad"]
    client.put(f"/label/{ad['job_id']}", json={"place": "yes", "field": "other"})
    conn.row_factory = tuple_row
    monkeypatch.setattr(sample, "ROOT", tmp_path)
    assert sample.export(conn) == 1
    lines = (tmp_path / "labels.csv").read_text(encoding="utf-8").splitlines()
    assert lines[0].startswith("source,board,external_id") and ad["title"] not in lines[1]


def test_find_adds_only_boards_that_answer(tmp_path, monkeypatch, capsys):
    (tmp_path / "companies.csv").write_text("source,board\nlever,known\n", encoding="utf-8")
    monkeypatch.setattr(find, "ROOT", tmp_path)

    def fake(source, board):
        _, jobs = run(1, "a")
        job = collect.Job(**{**jobs[0], "source": source, "board": board})
        return collect.BoardResult(source, board, jobs=[job] if (source, board) == ("ashby", "new") else [])
    monkeypatch.setattr(find, "collect_board", fake)
    find.main(["known", "New", "nobody", "--add"], pause=0)
    assert (tmp_path / "companies.csv").read_text(encoding="utf-8") == "source,board\nlever,known\nashby,new\n"
    assert "nobody            not found" in capsys.readouterr().out
