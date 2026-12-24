"""Choose the ads to label by hand:  python -m radar.sample        (once)
Save the labels to a file for Git:   python -m radar.sample --export

Fitting ads are rare, so a plain random choice would hold only a few of them. The ads are therefore cut into three
groups with a rough filter, and more are taken from the group where fitting ads are likely. The unlikely groups are
sampled too: only there can we see what a filter misses.
"""
import csv
import random
import sys
from collections import defaultdict

import psycopg

from .collect import ROOT
from .db import connect, create_tables

SIZES = {"likely": 75, "possible": 45, "unlikely": 30}
DEV = 1 / 3  # the rest is the locked test part

GROUPS = r"""
SELECT id, board, plain(title) AS title,
       CASE WHEN tech AND place AND NOT senior THEN 'likely' WHEN tech AND place THEN 'possible'
            WHEN (tech OR place) AND NOT senior THEN 'possible' ELSE 'unlikely' END AS stratum
FROM (SELECT *,
        plain(title) ~ '(data|analy|machine|learning|\m(ml|ai|qa|llm|test|go)\M|scien|software|engineer|developer|python|backend|back-end|full.?stack|game|unity|sdet|program|research|automation|quant|veri|yazilim|muhendis)' AS tech,
        plain(location) ~ '(turk|istanbul|ankara|izmir|worldwide|global|emea|anywhere|europe|middle east)|^remote$' AS place,
        plain(title) ~ '\m(senior|sr|staff|lead|principal|manager|director|head|vp|architect|chief)\M' AS senior
      FROM job_list WHERE status = 'open') ads
ORDER BY id
"""


def choose(ads: list[tuple], sizes: dict[str, int], seed: int = 24) -> list[tuple[int, str, str]]:
    """(id, stratum, split). Ads with the same title at one company always share a split, at most two are taken."""
    chance = random.Random(seed)
    families = defaultdict(list)
    for ad_id, board, title, stratum in ads:
        families[board, title].append((ad_id, stratum))
    order = list(families)
    chance.shuffle(order)
    left, chosen = dict(sizes), []
    dev_left = {stratum: round(size * DEV) for stratum, size in sizes.items()}
    for family in order:
        members = families[family]
        chance.shuffle(members)
        stratum = members[0][1]
        taken = [ad for ad in members if ad[1] == stratum][:min(2, left[stratum])]
        if not taken:
            continue
        split = "dev" if dev_left[stratum] > 0 else "test"
        if split == "dev":
            dev_left[stratum] -= len(taken)
        left[stratum] -= len(taken)
        chosen += [(ad_id, stratum, split) for ad_id, _ in taken]
    chance.shuffle(chosen)  # so the order does not tell the group or the split
    return chosen


def draw(conn: psycopg.Connection, sizes: dict[str, int] = SIZES) -> int:
    with conn.transaction():
        if conn.execute("SELECT EXISTS (SELECT 1 FROM sample)").fetchone()[0]:
            raise SystemExit("The sample exists already. A new one would let us pick until the result looks good.")
        ads = conn.execute(GROUPS).fetchall()
        for stratum in sizes:
            conn.execute("INSERT INTO strata VALUES (%s, %s)", (stratum, sum(ad[3] == stratum for ad in ads)))
        chosen = choose(ads, sizes)
        for turn, (job_id, stratum, split) in enumerate(chosen, 1):
            conn.execute("""INSERT INTO sample SELECT id, %s, %s, %s, title, location, workplace, description
                            FROM jobs WHERE id = %s""", (stratum, split, turn, job_id))
    return len(chosen)


def export(conn: psycopg.Connection) -> int:
    """Without titles and texts: those belong to the companies."""
    rows = conn.execute("""
        SELECT b.source, b.board, j.external_id, s.stratum, s.split, l.place, l.field, l.level
        FROM labels l JOIN sample s USING (job_id) JOIN jobs j ON j.id = l.job_id JOIN boards b ON b.id = j.board_id
        ORDER BY s.turn""").fetchall()
    with (ROOT / "labels.csv").open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(["source", "board", "external_id", "stratum", "split", "place", "field", "level"])
        writer.writerows(rows)
    return len(rows)


def main() -> None:
    with connect() as conn:
        create_tables(conn)
        if "--export" in sys.argv:
            print(f"{export(conn)} labels -> labels.csv")
        else:
            print(f"{draw(conn)} ads chosen. Label them at http://127.0.0.1:8000/label")


if __name__ == "__main__":
    main()
