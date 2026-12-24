"""Which job boards does a company use?  python -m radar.find supabase gitlab [--add]

Tries the name on every source. With --add the boards that answer go into companies.csv.
Look at the sample title: another company may own the same name.
"""
import sys
import time

from .collect import ROOT, collect_board, read_companies
from .sources import SOURCES


def main(arguments: list[str], pause: float = 1) -> None:
    path = ROOT / "companies.csv"
    known, found = set(read_companies(path)), []
    for name in (a.lower() for a in arguments if a != "--add"):
        hits = 0
        for source in SOURCES:
            if (source, name) in known:
                hits += 1
                continue
            result = collect_board(source, name)
            time.sleep(pause)
            if result.jobs:
                hits += 1
                found.append((source, name))
                print(f"{name:18}{source:11}{len(result.jobs):4} ads   e.g. {result.jobs[0].title} ({result.jobs[0].location})", flush=True)
        if not hits:
            print(f"{name:18}not found", flush=True)
    if "--add" in arguments and found:
        old = path.read_text(encoding="utf-8")
        path.write_text(old.rstrip("\n") + "\n" + "".join(f"{s},{b}\n" for s, b in found), encoding="utf-8")
        print(f"\nAdded {len(found)} boards to {path.name}")


if __name__ == "__main__":
    main(sys.argv[1:])
