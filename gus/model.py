"""Celle -> event. Én celle giver altid ét event: gus, børnegus, gæstedag eller ⚠-advarsel."""

from __future__ import annotations

import re
from dataclasses import dataclass, replace
from datetime import date, time, timedelta

from .parse import Cell, LayoutError

WARNING = "warning"

# Planer lægges op 1-2 uger før måneden, så en dato ligger aldrig langt ude i fremtiden.
MAX_AHEAD = timedelta(days=120)

_CELL_RE = re.compile(r"^(\d{1,2})/(\d{1,2})(?:,?\s*(\d{1,2})[:.](\d{2}))?\s+(\S.*)$")
_TIME_RE = re.compile(r"\d{1,2}[:.]\d{2}")
_BOERNEGUS_RE = re.compile(r"^børnegus\s*\(?([^)]*?)\)?$", re.IGNORECASE)


@dataclass(frozen=True)
class Event:
    date: date  # fra teksten (autoritativ); for advarsler = cellens dato
    start: time | None  # None = heldag
    kind: str  # gus | boernegus | gaestedag | warning
    gusmester: str  # for advarsler: cellens rå tekst
    cell: date  # cellens dato ud fra uge + ugedag; bestemmer UID'et
    n: int = 1  # løbenummer hvis to celler har samme placering (fx samme uge i to tabeller)

    @property
    def uid(self) -> str:
        """Fra cellens placering, så en rettet celle opdaterer samme event."""
        suffix = f"-{self.n}" if self.n > 1 else ""
        return f"gus-{self.cell:%Y%m%d}{suffix}@svanevinterbad"


def infer_week_date(week: int, weekday: int, today: date) -> date | None:
    """Cellens dato: seneste forekomst af (uge, ugedag), der højst ligger ``MAX_AHEAD`` frem.

    Holder så længe en gammel tabel ligger på siden i under ca. 8 måneder (fx hen over sommeren).
    """
    for year in (today.year + 1, today.year, today.year - 1):
        try:
            d = date.fromisocalendar(year, week, weekday + 1)
        except ValueError:  # uge 53 i et år med 52 uger
            continue
        if d <= today + MAX_AHEAD:
            return d
    return None


def nearest_date(day: int, month: int, near: date) -> date | None:
    """Tekstens dato (dag/måned) i det år, der ligger nærmest cellens dato. None ved fx 31/2."""
    candidates = []
    for year in (near.year - 1, near.year, near.year + 1):
        try:
            candidates.append(date(year, month, day))
        except ValueError:
            pass
    return min(candidates, key=lambda d: abs(d - near), default=None)


def classify(label: str) -> tuple[str, str]:
    """Returnér ``(kind, gusmester)`` for en celle-label."""
    if label.casefold() == "gæstedag":
        return "gaestedag", ""
    if m := _BOERNEGUS_RE.match(label):
        return "boernegus", m[1].strip()
    return "gus", label


def cell_to_event(cell: Cell, today: date) -> Event:
    """Teksten er autoritativ for dato og tid. Kan teksten ikke læses (ugyldig dato, gus uden tid,
    to klokkeslæt i én celle, ...), bliver cellen til en heldags-advarsel på cellens dato."""
    cell_day = infer_week_date(cell.week, cell.weekday, today)
    if cell_day is None:
        raise LayoutError(f"Ugyldigt ugenummer {cell.week}: {cell.text!r}")
    warning = Event(cell_day, None, WARNING, cell.text, cell_day)

    m = _CELL_RE.match(cell.text)
    if not m:
        return warning
    day, month, hh, mm, label = m.groups()
    d = nearest_date(int(day), int(month), cell_day)
    start = time(int(hh), int(mm)) if hh and int(hh) < 24 and int(mm) < 60 else None
    kind, gusmester = classify(label)
    if d is None or _TIME_RE.search(label) or (start is None and kind != "gaestedag"):
        return warning
    return Event(d, start, kind, gusmester, cell_day)


def unique_uids(events: list[Event]) -> list[Event]:
    """Giv celler med samme placering hver sit UID (``-2``, ``-3``), så ingen forsvinder."""
    seen: dict[str, int] = {}
    out = []
    for ev in events:
        n = seen[ev.uid] = seen.get(ev.uid, 0) + 1
        out.append(replace(ev, n=n) if n > 1 else ev)
    return out
