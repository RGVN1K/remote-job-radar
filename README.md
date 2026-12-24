# Remote job radar

Finds remote and hybrid jobs that can really be done from Turkey.

"Remote" on a job board often means "remote inside one country", and some sites also mark hybrid jobs as remote. This project collects ads from the public job boards of companies, stores them, and works out who can really apply.

**Status:** in progress.

| Step | |
|---|---|
| 1. Collect ads from Lever, Greenhouse and Ashby into one shape | done |
| 2. PostgreSQL: history, new, missing and closed ads | done |
| 3. REST API | done |
| 4. Docker and automatic tests | next |
| 5. Rules for "can I apply from Turkey?", measured on ads labelled by hand | |
| 6. The same question for a language model, on the same ads | |
| 7. Similar jobs with embeddings | |
| 8. A small web page | |

## Run

Python 3.12 or newer, and Docker for the database.

```
pip install -r requirements.txt
docker compose up -d --wait
python -m pytest

python -m radar.collect    # today's ads -> data/
python -m radar.store      # data/ -> PostgreSQL
python -m radar.check      # is a missing ad really closed?
python -m radar.report
uvicorn radar.api:app       # then open http://127.0.0.1:8000/docs
```

Example: open, unviewed junior ads in Turkey: `/jobs?title=junior&title=graduate&place=turkiye&place=istanbul`

Companies are listed in `companies.csv`. Ad texts belong to the companies, so they stay on your computer and are not published here.

## Decisions worth explaining

- **Missing is not closed.** An ad that leaves the list is only marked missing. One real ad was absent from the list while its own page still took applications. It counts as closed when its own address says "not found".
- **No answer is not an empty list.** When a site fails, or one of its ads can't be read, nobody on that board is marked missing.
- **A run is stored completely or not at all.** Loading the same file twice changes nothing.
- **Unknown stays unknown.** Greenhouse has no field for remote or hybrid, so nothing is guessed at this stage.
