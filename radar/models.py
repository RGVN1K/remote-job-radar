"""One shape for every job ad, whatever site it came from."""
from dataclasses import asdict, dataclass
from datetime import datetime
from enum import StrEnum


class Workplace(StrEnum):
    REMOTE = "remote"
    HYBRID = "hybrid"
    ONSITE = "onsite"
    UNKNOWN = "unknown"  # the site does not say; never guess it here


@dataclass(frozen=True, slots=True)
class Job:
    source: str
    board: str
    external_id: str
    title: str
    location: str
    workplace: Workplace
    url: str
    description: str
    published_at: datetime | None

    @property
    def key(self) -> tuple[str, str, str]:
        """Ids are only unique inside one board, so all three parts are needed."""
        return self.source, self.board, self.external_id

    def to_dict(self) -> dict:
        row = asdict(self)
        row["published_at"] = self.published_at.isoformat() if self.published_at else None
        return row
