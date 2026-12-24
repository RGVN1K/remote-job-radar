"""Get JSON politely: a timeout, a few retries, and a wait that grows."""
import json
import time
from http.client import HTTPException
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

HEADERS = {"User-Agent": "remote-job-radar (personal learning project)", "Accept": "application/json"}
TRY_AGAIN = {429, 500, 502, 503, 504}


class FetchError(Exception):
    """The site did not give a usable answer. Not the same thing as 'this company has no open jobs'."""


def get_json(url: str, *, tries: int = 3, wait: float = 2.0) -> Any:
    for attempt in range(1, tries + 1):
        try:
            with urlopen(Request(url, headers=HEADERS), timeout=30) as answer:
                return json.load(answer)
        except HTTPError as error:  # must come before URLError, its parent
            problem = f"HTTP {error.code}"
            if error.code not in TRY_AGAIN:
                break  # a 404 stays a 404, asking again is only noise
        except (URLError, TimeoutError, ConnectionError, HTTPException) as error:
            problem = f"no connection ({error})"
        except ValueError:
            problem = "the answer is not JSON"
            break
        if attempt < tries:
            time.sleep(wait * 2 ** (attempt - 1))
    raise FetchError(problem)


def get_status(url: str) -> int | None:
    """Only the status code. None: no answer, so we know nothing."""
    try:
        with urlopen(Request(url, headers=HEADERS), timeout=30) as answer:
            return answer.status
    except HTTPError as error:
        return error.code
    except (URLError, TimeoutError, ConnectionError, HTTPException):
        return None
