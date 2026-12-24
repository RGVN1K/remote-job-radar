# Remote job radar

[![tests](https://github.com/RGVN1K/remote-job-radar/actions/workflows/tests.yml/badge.svg)](https://github.com/RGVN1K/remote-job-radar/actions/workflows/tests.yml)

Finds remote and hybrid jobs that can really be done from Turkey.

"Remote" on a job board often means "remote inside one country", and some sites also mark hybrid jobs as remote. This project collects ads from the public job boards of companies, stores them, and works out who can really apply.

**Status:** in progress.

| Step | |
|---|---|
| 1. Collect ads from Lever, Greenhouse and Ashby into one shape | done |
| 2. PostgreSQL: history, new, missing and closed ads | done |
| 3. REST API | done |
| 4. Docker and automatic tests | done |
| 5. Rules for "can I apply from Turkey?", measured on ads labelled by hand | next |
| 6. The same question for a language model, on the same ads | |
| 7. Similar jobs with embeddings | |
| 8. A small web page | |

## Run

You need Docker.

```
docker compose up -d --build --wait
docker compose run --rm api python -m radar.daily
```

The second command collects today's ads, stores them and checks the missing ones. Then open http://127.0.0.1:8000/docs, or ask directly. Unviewed junior ads for Turkey:

`http://127.0.0.1:8000/jobs?title=junior&title=graduate&place=turkiye&place=istanbul`

| Request | |
|---|---|
| `GET /jobs` | filter by title, place, way of working, status and first day seen |
| `GET /jobs/{id}` | one ad with its full text |
| `PUT` / `DELETE /jobs/{id}/viewed` | step back from the list, or return to it |
| `GET /health` | does it work, and how old are the ads |

### Development

Python 3.12 or newer. The tests use a real PostgreSQL, each in a schema of its own.

```
pip install -r requirements-dev.txt
docker compose up -d --wait db
python -m pytest
```

Companies are listed in `companies.csv`. Ad texts belong to the companies, so they stay on your computer and are not published here.

## Decisions worth explaining

- **Missing is not closed.** An ad that leaves the list is only marked missing. One real ad was absent from the list while its own page still took applications. It counts as closed when its own address says "not found".
- **No answer is not an empty list.** When a site fails, or one of its ads can't be read, nobody on that board is marked missing.
- **A run is stored completely or not at all.** Loading the same file twice changes nothing.
- **Unknown stays unknown.** Greenhouse has no field for remote or hybrid, so nothing is guessed at this stage.
- **On GitHub, tests may not be skipped.** Without a database the SQL tests are skipped on a laptop, but fail there. Otherwise a broken setup would look green.

## Limits

There is no login, so the ports are only open to your own computer. Every request opens its own database connection, which is fine for one user.
