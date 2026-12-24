"""Ask missing ads at their own address whether they still exist:  python -m radar.check

An ad can leave the list and still accept applications. Only "not found" at its own address counts as closed.
"""
import sys
import time
from collections import Counter
from collections.abc import Callable

import psycopg

from .db import connect
from .fetch import get_status


def address(source: str, board: str, external_id: str, url: str) -> str | None:
    if source == "lever":
        return url
    if source == "greenhouse":  # the page of a closed ad leads to the company page, so ask the API
        return f"https://boards-api.greenhouse.io/v1/boards/{board}/jobs/{external_id}"
    return None  # no address known that answers clearly; the ad stays "missing"


def check_missing(conn: psycopg.Connection, status: Callable[[str], int | None] = get_status, pause: float = 1) -> Counter:
    rows = conn.execute("""SELECT id, source, board, external_id, url, title FROM job_list
                           WHERE status = 'missing' ORDER BY id""").fetchall()
    result = Counter()
    for job_id, source, board, external_id, url, title in rows:
        where = address(source, board, external_id, url)
        code = status(where) if where else None
        verdict = {404: "closed", 410: "closed", 200: "still there"}.get(code, "not clear")
        if verdict == "closed":
            conn.execute("UPDATE jobs SET closed_at = now() WHERE id = %s", (job_id,))
            conn.commit()  # keep what is known, even if the next one fails
        result[verdict] += 1
        print(f"{verdict:12}{title}  {url}")
        if where:
            time.sleep(pause)
    return result


def main() -> None:
    if len(sys.argv) > 1:  # python -m radar.check <address>: just look
        for url in sys.argv[1:]:
            print(get_status(url), url)
        return
    with connect() as conn:
        result = check_missing(conn)
        print(dict(result) if result else "No missing ads.")


if __name__ == "__main__":
    main()
