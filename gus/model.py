"""Event-model, årstalsudledning og UID."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, time, timedelta

from .parse import WEEKDAYS, RawEvent, Unparsed


@dataclass(frozen=True)
class Event:
    date: date
    start: time | None  # None = heldagsevent
    kind: str  # gus | boernegus | gaestedag | warning
    gusmester: str  # for warning: cellens rå tekst
    mismatch: str = ""  # tabelplacering der ikke passer med datoen, fx "uge 45, lørdag"

    @property
    def uid(self) -> str:
        if self.kind == "warning":
            suffix = "warn"
        else:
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


def infer_week_date(week: int, weekday: int, today: date) -> date | None:
    """Dato for ugedag i ISO-uge, med samme år-regel som ``infer_date``."""
    for year in (today.year + 1, today.year, today.year - 1):
        try:
            d = date.fromisocalendar(year, week, weekday + 1)
        except ValueError:  # fx uge 53 i et år med 52 uger
            continue
        if d <= today + MAX_AHEAD:
            return d
    return None


def warning_events(cells: list[Unparsed], today: date) -> list[Event]:
    """Heldags-advarsler på datoen ud fra cellens placering (uge + ugedag); én pr. dag."""
    by_date: dict[date, list[str]] = {}
    for c in cells:
        d = infer_week_date(c.week, c.weekday, today) if c.week else None
        if d:
            by_date.setdefault(d, []).append(c.text)
    return [Event(d, None, "warning", " / ".join(texts)) for d, texts in by_date.items()]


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
    laves eventet alligevel, men placeringen gemmes i ``mismatch``.
    None (-> advarsel) ved ugyldig dato, eller hvis en gus mangler tidspunkt (kun gæstedage er heldag)."""
    d = infer_date(raw.day, raw.month, today)
    kind, gusmester = classify(raw.label)
    if d is None or (raw.time is None and kind != "gaestedag"):
        return None
    mismatch = ""
    if d.weekday() != raw.weekday or (raw.week and d.isocalendar().week != raw.week):
        weekday = WEEKDAYS[raw.weekday]
        mismatch = f"uge {raw.week}, {weekday}" if raw.week else weekday
    start = time(*raw.time) if raw.time else None
    return Event(d, start, kind, gusmester, mismatch)
