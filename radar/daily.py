"""The whole round of a day:  docker compose run --rm api python -m radar.daily"""
from . import check, collect, store


def main() -> None:
    for title, step in {"Collect": collect.main, "Store": store.main, "Check missing ads": check.main}.items():
        print(f"\n== {title}", flush=True)
        step()  # an error stops the round here: storing makes no sense when collecting failed


if __name__ == "__main__":
    main()
