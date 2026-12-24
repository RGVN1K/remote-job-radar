"""The labelling page. It never shows the group, the split or a guess of a program: that would steer the answer."""
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, model_validator

from .database import Database

router = APIRouter()
PAGE = Path(__file__).with_name("label.html")


class Label(BaseModel):
    place: Literal["yes", "no", "unclear"]
    field: Literal["data_ai", "backend", "game", "qa", "other"]
    level: Literal["yes", "no", "unclear"] | None = None

    @model_validator(mode="after")
    def level_is_needed(self):
        if self.field != "other" and self.level is None:
            raise ValueError("level is missing")
        return self


@router.get("/label", include_in_schema=False)
def page() -> FileResponse:
    return FileResponse(PAGE)


@router.get("/label/ads")
def ads_to_label(db: Database, turn: int | None = None) -> dict:
    """The first ad without a label, or the ad of a given turn."""
    count = db.execute("SELECT (SELECT count(*) FROM sample) AS total, (SELECT count(*) FROM labels) AS done").fetchone()
    ad = db.execute("""
        SELECT s.job_id, s.turn, s.title, s.location, s.workplace, s.description, b.board, j.url,
               l.place, l.field, l.level
        FROM sample s JOIN jobs j ON j.id = s.job_id JOIN boards b ON b.id = j.board_id LEFT JOIN labels l USING (job_id)
        WHERE CASE WHEN %(turn)s::int IS NULL THEN l.job_id IS NULL ELSE s.turn = %(turn)s END
        ORDER BY s.turn LIMIT 1""", {"turn": turn}).fetchone()
    return {**count, "ad": ad}


@router.put("/label/{job_id}", status_code=204)
def save_label(job_id: int, label: Label, db: Database) -> None:
    if not db.execute("SELECT 1 FROM sample WHERE job_id = %s", (job_id,)).fetchone():
        raise HTTPException(404, "not in the sample")
    level = None if label.field == "other" else label.level
    db.execute("""INSERT INTO labels (job_id, place, field, level) VALUES (%s, %s, %s, %s)
                  ON CONFLICT (job_id) DO UPDATE SET place = EXCLUDED.place, field = EXCLUDED.field,
                      level = EXCLUDED.level, labelled_at = now()""", (job_id, label.place, label.field, level))
