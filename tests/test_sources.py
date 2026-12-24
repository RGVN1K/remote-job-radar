from datetime import UTC, datetime

import pytest

from radar.models import Workplace
from radar.sources import parse_ashby, parse_greenhouse, parse_lever, workplace
from radar.text import html_to_text

# Invented ads in the shape the sites send. Real ad texts belong to the companies, so none are stored here.
LEVER = {"id": "a1", "text": " Junior Engineer ", "hostedUrl": "https://example.com/a1", "createdAt": 1767225600000,
         "workplaceType": "remote", "categories": {"location": "Turkey", "allLocations": ["Turkey", "Poland"]},
         "descriptionPlain": "About us", "additionalPlain": "",
         "lists": [{"text": "You have", "content": "<li>Python</li><li>SQL &amp; Git</li>"}]}
GREENHOUSE = {"id": 42, "title": "Data Engineer", "absolute_url": "https://example.com/42",
              "location": {"name": "Remote - Türkiye"}, "updated_at": "2026-12-20T10:00:00-05:00",
              "first_published": "2026-11-01T10:00:00-05:00",
              "content": "&lt;p&gt;Hello &amp;amp; welcome&lt;/p&gt;&lt;ul&gt;&lt;li&gt;Python&lt;/li&gt;&lt;/ul&gt;"}
ASHBY = {"id": "b2", "title": "Analyst", "jobUrl": "https://example.com/b2", "location": "Istanbul",
         "secondaryLocations": [{"location": "Remote, EMEA"}], "isRemote": True, "workplaceType": "Hybrid",
         "publishedAt": "2026-11-10T16:33:17.148+00:00", "descriptionPlain": "Text"}


def test_lever_keeps_the_requirements():
    job = parse_lever(LEVER, "acme")
    assert job.title == "Junior Engineer"
    assert job.location == "Turkey; Poland"
    assert "Python" in job.description and "SQL & Git" in job.description
    assert job.published_at == datetime(2026, 1, 1, tzinfo=UTC)


@pytest.mark.parametrize("fields", [
    {"description": "<p>Only HTML</p>"}, {"openingPlain": "Only", "descriptionBodyPlain": "HTML"}])
def test_lever_text_can_sit_in_other_fields(fields):
    job = parse_lever({**LEVER, "descriptionPlain": "", "lists": [], **fields}, "acme")
    assert job.description.split() == ["Only", "HTML"]


def test_greenhouse_text_is_unescaped_and_date_is_the_first_one():
    job = parse_greenhouse(GREENHOUSE, "acme")
    assert job.description == "Hello & welcome\nPython"
    assert job.published_at.month == 11
    assert job.workplace is Workplace.UNKNOWN


def test_ashby_hybrid_is_not_called_remote():
    job = parse_ashby(ASHBY, "acme")
    assert job.workplace is Workplace.HYBRID
    assert job.location == "Istanbul; Remote, EMEA"


@pytest.mark.parametrize("written, expected", [
    ("Remote", "remote"), ("on-site", "onsite"), ("OnSite", "onsite"), ("hybrid", "hybrid"),
    ("unspecified", "unknown"), ("", "unknown"), (None, "unknown")])
def test_workplace_spellings(written, expected):
    assert workplace(written) == expected


def test_same_id_on_two_boards_is_two_jobs():
    assert parse_greenhouse(GREENHOUSE, "acme").key != parse_greenhouse(GREENHOUSE, "other").key


@pytest.mark.parametrize("html, text", [
    (None, ""), ("<p>a</p><p>b</p>", "a\nb"), ("<b>one</b> word", "one word"), ("a<br>b", "a\nb")])
def test_html_to_text(html, text):
    assert html_to_text(html) == text
