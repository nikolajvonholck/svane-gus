"""Event-model, årstalsudledning og UID."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, time, timedelta

from .parse import WEEKDAYS, RawEvent


@dataclass(frozen=True)
class Event:
    date: date
    start: time | None  # None = heldagsevent
    kind: str  # gus | boernegus | gaestedag
    gusmester: str
    mismatch: str = ""  # tabelplacering der ikke passer med datoen, fx "uge 45, lørdag"

    @property
    def uid(self) -> str:
        suffix = self.start.strftime("%H%M") if self.start else "allday"
        return f"gus-{self.date:%Y%m%d}-{suffix}@svanevinterbad"


# Planer lægges op 1-2 uger før måneden, så en dato ligger aldrig langt ude i fremtiden.
MAX_AHEAD = timedelta(days=120)


def infer_date(day: int, month: int, today: date) -> date | None:
    """Seneste forekomst af ``day/month``, der højst ligger ``MAX_AHEAD`` ude i fremtiden.

    Holder så længe en gammel tabel ligger på siden i under ca. 8 måneder (fx hen over sommeren).
    None ved ugyldig dato (fx 31/2).
    """
    for year in (today.year + 1, today.year, today.year - 1):
        try:
            d = date(year, month, day)
        except ValueError:
            continue
        if d <= today + MAX_AHEAD:
            return d
    return None


_BOERNEGUS_RE = re.compile(r"^børnegus\s*\(?([^)]*?)\)?$", re.IGNORECASE)


def classify(label: str) -> tuple[str, str]:
    """Returnér ``(kind, gusmester)`` for en celle-label."""
    if label.casefold() == "gæstedag":
        return "gaestedag", ""
    if m := _BOERNEGUS_RE.match(label):
        return "boernegus", m[1].strip()
    return "gus", label


def to_event(raw: RawEvent, today: date) -> Event | None:
    """Teksten (dato) er autoritativ. Passer den ikke med cellens placering (ugedag/uge),
    laves eventet alligevel, men placeringen gemmes i ``mismatch``. None kun ved ugyldig dato."""
    d = infer_date(raw.day, raw.month, today)
    if d is None:
        return None
    mismatch = ""
    if d.weekday() != raw.weekday or (raw.week and d.isocalendar().week != raw.week):
        weekday = WEEKDAYS[raw.weekday]
        mismatch = f"uge {raw.week}, {weekday}" if raw.week else weekday
    kind, gusmester = classify(raw.label)
    start = time(*raw.time) if raw.time else None
    return Event(d, start, kind, gusmester, mismatch)
