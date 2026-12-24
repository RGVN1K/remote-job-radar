"""Turn the answer of each job site into Job objects.

The functions here never touch the network: a dict goes in, a Job comes out. That makes them easy to test.
"""
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from .models import Job, Workplace
from .text import html_to_text


def workplace(value: str | None) -> Workplace:
    """The sites spell the same thing differently: OnSite, on-site, onsite."""
    cleaned = (value or "").lower().replace("-", "").replace("_", "").strip()
    try:
        return Workplace(cleaned)
    except ValueError:
        return Workplace.UNKNOWN


def when(value: str | None) -> datetime | None:
    if not value:
        return None
    moment = datetime.fromisoformat(value)
    return moment if moment.tzinfo else moment.replace(tzinfo=UTC)


def parse_lever(raw: dict[str, Any], board: str) -> Job:
    groups = raw.get("categories") or {}
    places = groups.get("allLocations") or [groups.get("location") or ""]
    # The requirements live in "lists", outside the description. Without them the ad looks complete but is not.
    lists = [f"{part.get('text', '')}\n{html_to_text(part.get('content'))}" for part in raw.get("lists") or []]
    about = raw.get("descriptionPlain") or html_to_text(raw.get("description")) or "\n".join(
        raw.get(part) or "" for part in ("openingPlain", "descriptionBodyPlain"))
    text = [about, *lists, raw.get("additionalPlain") or html_to_text(raw.get("additional"))]
    created = raw.get("createdAt")  # milliseconds, not seconds
    return Job(
        source="lever", board=board, external_id=raw["id"], title=raw["text"].strip(),
        location="; ".join(place for place in places if place),
        workplace=workplace(raw.get("workplaceType")), url=raw["hostedUrl"],
        description="\n".join(part.strip() for part in text if part.strip()),
        published_at=datetime.fromtimestamp(created / 1000, tz=UTC) if created else None,
    )


def parse_greenhouse(raw: dict[str, Any], board: str) -> Job:
    return Job(
        source="greenhouse", board=board, external_id=str(raw["id"]), title=raw["title"].strip(),
        location=(raw.get("location") or {}).get("name") or "",
        workplace=Workplace.UNKNOWN,  # Greenhouse has no such field; the location text may only hint at it
        url=raw["absolute_url"], description=html_to_text(raw.get("content"), escaped=True),
        published_at=when(raw.get("first_published")),  # not updated_at: an edit does not make an ad new
    )


def parse_ashby(raw: dict[str, Any], board: str) -> Job:
    places = [raw.get("location"), *(place.get("location") for place in raw.get("secondaryLocations") or [])]
    return Job(
        source="ashby", board=board, external_id=raw["id"], title=raw["title"].strip(),
        location="; ".join(place for place in places if place),
        workplace=workplace(raw.get("workplaceType")),  # not isRemote: that one is also true for hybrid jobs
        url=raw["jobUrl"], description=raw.get("descriptionPlain") or html_to_text(raw.get("descriptionHtml")),
        published_at=when(raw.get("publishedAt")),
    )


@dataclass(frozen=True, slots=True)
class Source:
    url: str
    rows: Callable[[Any], list[dict[str, Any]]]
    parse: Callable[[dict[str, Any], str], Job]


SOURCES = {
    "lever": Source("https://api.lever.co/v0/postings/{board}?mode=json", lambda body: body, parse_lever),
    "greenhouse": Source("https://boards-api.greenhouse.io/v1/boards/{board}/jobs?content=true",
                         lambda body: body["jobs"], parse_greenhouse),
    "ashby": Source("https://api.ashbyhq.com/posting-api/job-board/{board}",
                    lambda body: [row for row in body["jobs"] if row.get("isListed", True)], parse_ashby),
}
