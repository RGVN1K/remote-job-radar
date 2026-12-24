"""What is in the database:  python -m radar.report"""
from .db import connect

QUERIES = {
    "Ads by status": """
        SELECT status, count(*) FROM job_list GROUP BY status ORDER BY 2 DESC""",
    "Companies with the most open ads, and the share whose way of working is not given": """
        SELECT board, count(*) AS open,
               round(100.0 * count(*) FILTER (WHERE workplace = 'unknown') / count(*)) || '%' AS unknown
        FROM job_list WHERE status = 'open' GROUP BY board ORDER BY open DESC LIMIT 5""",
    "Same title at the same company, one ad per place": """
        SELECT board, title, count(*) AS ads FROM job_list
        WHERE status = 'open' GROUP BY board, title HAVING count(*) > 1 ORDER BY ads DESC, title LIMIT 5""",
    "Newest three ads of each company that mention Turkey in the place": """
        WITH ranked AS (
            SELECT board, title, location, (published_at AT TIME ZONE 'Europe/Istanbul')::date AS published,
                   row_number() OVER (PARTITION BY board ORDER BY published_at DESC NULLS LAST) AS place
            FROM job_list
            WHERE status = 'open' AND plain(location) ~ 'turk|istanbul|ankara')
        SELECT board, published, title, location FROM ranked WHERE place <= 3 ORDER BY board, place""",
}


def main() -> None:
    with connect() as conn:
        for title, query in QUERIES.items():
            print(f"\n{title}")
            for row in conn.execute(query):
                print("  " + " | ".join(str(value) for value in row))


if __name__ == "__main__":
    main()
