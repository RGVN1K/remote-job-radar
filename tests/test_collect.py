import io
import json
from datetime import UTC, datetime
from urllib.error import HTTPError, URLError

import pytest

from radar import collect, daily, fetch
from radar.collect import collect_board, read_companies, save
from radar.fetch import FetchError, get_json
from test_sources import GREENHOUSE


@pytest.fixture
def web(monkeypatch):
    """A pretend internet: gives the queued answers one by one and records the waits."""
    answers, waits = [], []

    def fake_urlopen(request, timeout):
        answer = answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return io.BytesIO(answer)

    monkeypatch.setattr(fetch, "urlopen", fake_urlopen)
    monkeypatch.setattr(fetch.time, "sleep", waits.append)
    return answers, waits


def http_error(code):
    return HTTPError("https://example.com", code, "", {}, None)


def test_busy_site_is_asked_again_with_a_growing_wait(web):
    answers, waits = web
    answers += [http_error(429), URLError("down"), b'{"ok": true}']
    assert get_json("https://example.com") == {"ok": True}
    assert waits == [2, 4]


def test_missing_board_is_asked_once(web):
    answers, waits = web
    answers += [http_error(404), b"{}"]
    with pytest.raises(FetchError, match="404"):
        get_json("https://example.com")
    assert waits == [] and len(answers) == 1


def test_gives_up_after_three_tries(web):
    answers, _ = web
    answers += [http_error(503)] * 5
    with pytest.raises(FetchError, match="503"):
        get_json("https://example.com")
    assert len(answers) == 2


def test_failed_company_is_not_a_company_without_jobs():
    def broken(url):
        raise FetchError("HTTP 500")
    failed = collect_board("greenhouse", "acme", get=broken)
    empty = collect_board("greenhouse", "acme", get=lambda url: {"jobs": []})
    assert failed.jobs == empty.jobs == []
    assert failed.error == "HTTP 500" and empty.error is None


def test_one_broken_ad_does_not_lose_the_others():
    result = collect_board("greenhouse", "acme", get=lambda url: {"jobs": [GREENHOUSE, {"id": 1}, {**GREENHOUSE, "id": 43}]})
    assert [job.external_id for job in result.jobs] == ["42", "43"]
    assert result.unreadable == 1


def test_changed_answer_is_reported():
    assert collect_board("ashby", "acme", get=lambda url: ["surprise"]).error == "the answer has a new shape"


def test_save_writes_one_json_per_line(tmp_path):
    result = collect_board("greenhouse", "acme", get=lambda url: {"jobs": [GREENHOUSE]})
    path = save([result], tmp_path, datetime(2026, 12, 24, tzinfo=UTC))
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    assert rows[0]["location"] == "Remote - Türkiye" and rows[0]["workplace"] == "unknown"
    assert json.loads((tmp_path / "run-2026-12-24.json").read_text())["boards"][0]["jobs"] == 1


def test_web_page_instead_of_json_is_a_failure(web):
    web[0].append(b"<html>maintenance</html>")
    with pytest.raises(FetchError, match="not JSON"):
        get_json("https://example.com")


def test_nothing_collected_keeps_the_old_file(tmp_path, monkeypatch):
    (tmp_path / "companies.csv").write_text("source,board\nashby,acme\n", encoding="utf-8")
    monkeypatch.setattr(collect, "ROOT", tmp_path)
    monkeypatch.setattr(collect.time, "sleep", lambda seconds: None)
    monkeypatch.setattr(collect, "collect_board", lambda source, board: collect.BoardResult(source, board, error="HTTP 500"))
    with pytest.raises(SystemExit):
        collect.main()
    assert not (tmp_path / "data").exists()


def test_companies_file(tmp_path):
    file = tmp_path / "c.csv"
    file.write_text("source,board\nlever,a\nlever,a\nashby,b\n", encoding="utf-8")
    assert read_companies(file) == [("lever", "a"), ("ashby", "b")]
    file.write_text("source,board\nlinkedin,a\n", encoding="utf-8")
    with pytest.raises(ValueError, match="linkedin"):
        read_companies(file)


def test_a_failed_collection_stops_the_day(monkeypatch):
    done = []

    def nothing_collected():
        raise SystemExit("nothing")
    monkeypatch.setattr(daily.collect, "main", nothing_collected)
    monkeypatch.setattr(daily.store, "main", lambda: done.append("store"))
    with pytest.raises(SystemExit):
        daily.main()
    assert done == []
