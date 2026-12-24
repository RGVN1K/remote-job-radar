-- Safe to run again and again: nothing that exists is touched.

CREATE TABLE IF NOT EXISTS boards (
    id     integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source text NOT NULL,
    board  text NOT NULL,
    UNIQUE (source, board)
);

-- One row for every time a board was asked, also when it failed.
CREATE TABLE IF NOT EXISTS board_runs (
    board_id     integer NOT NULL REFERENCES boards,
    collected_at timestamptz NOT NULL,
    ads          integer NOT NULL,
    unreadable   integer NOT NULL,
    error        text,
    PRIMARY KEY (board_id, collected_at)
);

CREATE TABLE IF NOT EXISTS jobs (
    id            bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    board_id      integer NOT NULL REFERENCES boards,
    external_id   text NOT NULL,
    title         text NOT NULL,
    location      text NOT NULL,
    workplace     text NOT NULL CHECK (workplace IN ('remote', 'hybrid', 'onsite', 'unknown')),
    url           text NOT NULL,
    description   text NOT NULL,
    published_at  timestamptz,
    first_seen    timestamptz NOT NULL,
    last_seen     timestamptz NOT NULL,
    missing_since timestamptz,          -- not in the list any more, which does not prove it is closed
    closed_at     timestamptz,          -- its own address says it is gone
    UNIQUE (board_id, external_id),     -- the database itself refuses doubles
    CHECK (closed_at IS NULL OR missing_since IS NOT NULL)
);

-- What the reader did, kept apart from what the company did.
CREATE TABLE IF NOT EXISTS viewed (
    job_id    bigint PRIMARY KEY REFERENCES jobs ON DELETE CASCADE,
    viewed_at timestamptz NOT NULL DEFAULT now()
);

CREATE OR REPLACE VIEW job_list AS
SELECT j.id, b.source, b.board, j.external_id, j.title, j.location, j.workplace, j.url, j.description,
       j.published_at, j.first_seen, j.last_seen,
       CASE WHEN j.closed_at IS NOT NULL THEN 'closed'
            WHEN j.missing_since IS NOT NULL THEN 'missing'
            ELSE 'open' END AS status,
       v.job_id IS NOT NULL AS viewed
FROM jobs j
JOIN boards b ON b.id = j.board_id
LEFT JOIN viewed v ON v.job_id = j.id;

-- One spelling for searching: 'İstanbul', 'Istanbul' and 'istanbul' become the same.
CREATE OR REPLACE FUNCTION plain(value text) RETURNS text LANGUAGE sql IMMUTABLE AS
$$ SELECT lower(translate(value, 'İIıÜüÖöÇçŞşĞğ', 'iiiuuooccssgg')) $$;
