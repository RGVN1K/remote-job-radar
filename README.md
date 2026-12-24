# Remote job radar

Finds remote and hybrid jobs that can really be done from Turkey.

"Remote" on a job board often means "remote inside one country", and some sites also mark hybrid jobs as remote. This project collects ads from the public job boards of companies, stores them, and works out who can really apply.

**Status:** in progress.

| Step | |
|---|---|
| 1. Collect ads from Lever, Greenhouse and Ashby into one shape | done |
| 2. PostgreSQL: history, new and closed ads | next |
| 3. REST API | |
| 4. Docker and automatic tests | |
| 5. Rules for "can I apply from Turkey?", measured on ads labelled by hand | |
| 6. The same question for a language model, on the same ads | |
| 7. Similar jobs with embeddings | |
| 8. A small web page | |

## Run

Python 3.12 or newer. Collecting needs nothing outside the standard library.

```
pip install -r requirements.txt
python -m pytest
python -m radar.collect
```

Companies are listed in `companies.csv`. Ad texts belong to the companies, so they stay in `data/` on your computer and are not published here.
