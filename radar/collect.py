"""Collect today's ads:  python -m radar.collect"""
import csv
import json
import time
from collections import Counter
from collections.abc import Callable, Iterable
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .fetch import FetchError, get_json
from .models import Job
from .sources import SOURCES

ROOT = Path(__file__).parent.parent


@dataclass(slots=True)
class BoardResult:
    source: str
    board: str
    jobs: list[Job] = field(default_factory=list)
    unreadable: int = 0
    error: str | None = None


def read_companies(path: Path) -> list[tuple[str, str]]:
    with path.open(encoding="utf-8", newline="") as file:
        companies = [(row["source"].strip(), row["board"].strip()) for row in csv.DictReader(file)]
    unknown = {source for source, _ in companies} - SOURCES.keys()
    if unknown:
        raise ValueError(f"unknown source in {path.name}: {', '.join(sorted(unknown))}")
    return list(dict.fromkeys(companies))  # drops repeats, keeps the order


def collect_board(source: str, board: str, get: Callable[[str], Any] = get_json) -> BoardResult:
    """Never raises for one bad company: the others must still be collected. The problem is kept in the result."""
    result = BoardResult(source, board)
    site = SOURCES[source]
    try:
        rows = site.rows(get(site.url.format(board=board)))
    except FetchError as error:
        result.error = str(error)
        return result
    except (KeyError, TypeError):
        result.error = "the answer has a new shape"
        return result
    for row in rows:
        try:
            result.jobs.append(site.parse(row, board))
        except (KeyError, TypeError, ValueError, AttributeError):
            result.unreadable += 1
    return result


def save(results: Iterable[BoardResult], folder: Path, now: datetime) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    results = list(results)
    path = folder / f"jobs-{now:%Y-%m-%d}.jsonl"
    with path.open("w", encoding="utf-8") as file:
        for job in (job for result in results for job in result.jobs):
            file.write(json.dumps(job.to_dict(), ensure_ascii=False) + "\n")
    report = [{**{k: v for k, v in asdict(r).items() if k != "jobs"}, "jobs": len(r.jobs)} for r in results]
    (folder / f"run-{now:%Y-%m-%d}.json").write_text(
        json.dumps({"collected_at": now.isoformat(), "boards": report}, indent=2), encoding="utf-8")
    return path


def main() -> None:
    results = []
    for source, board in read_companies(ROOT / "companies.csv"):
        result = collect_board(source, board)
        results.append(result)
        note = f"FAILED: {result.error}" if result.error else f"{len(result.jobs):4} ads"
        print(f"{source:11}{board:20}{note}" + (f", {result.unreadable} unreadable" if result.unreadable else ""), flush=True)
        time.sleep(1)  # one request per second is plenty for a list this short

    jobs = [job for result in results for job in result.jobs]
    if not jobs:
        raise SystemExit("\nNothing collected, so nothing saved: an empty file must not replace a good one.")
    path = save(results, ROOT / "data", datetime.now(UTC))
    print(f"\n{len(jobs)} ads from {sum(not r.error for r in results)} of {len(results)} companies")
    for kind, count in Counter(job.workplace for job in jobs).most_common():
        print(f"  {kind:8}{count:5}  ({count / len(jobs):.0%})")
    for job in jobs:
        if not job.description:
            print(f"  no text: {job.title}  {job.url}")
    print(f"Saved: {path}")


if __name__ == "__main__":
    main()
