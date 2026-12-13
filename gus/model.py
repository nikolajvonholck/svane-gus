"""Event-model, årstalsudledning og UID."""

from __future__ import annotations

import re
from dataclasses import dataclass, replace
from datetime import date, time, timedelta

from .parse import WEEKDAYS, RawEvent, Unparsed


@dataclass(frozen=True)
class Event:
    """Én celle i gusplanen = ét event. UID'et kommer fra cellens placering (uge + ugedag),
    så en celle beholder sit UID, når teksten rettes (fx advarsel -> gus, eller nyt tidspunkt)."""

    date: date  # fra teksten (autoritativ); for advarsler = cellens dato
    start: time | None  # None = heldagsevent
    kind: str  # gus | boernegus | gaestedag | warning
    gusmester: str  # for warning: cellens rå tekst
    mismatch: str = ""  # tabelplacering der ikke passer med datoen, fx "uge 45, lørdag"
    cell: date | None = None  # cellens dato ud fra uge + ugedag; None = brug ``date``
    n: int = 1  # løbenummer hvis to celler har samme placering (fx samme uge i to tabeller)

    @property
    def uid(self) -> str:
        suffix = f"-{self.n}" if self.n > 1 else ""
        return f"gus-{(self.cell or self.date):%Y%m%d}{suffix}@svanevinterbad"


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


def cell_date(week: int | None, weekday: int, today: date) -> date | None:
    return infer_week_date(week, weekday, today) if week else None


def warning_events(cells: list[Unparsed], today: date) -> list[Event]:
    """Heldags-advarsel for hver ulæselig celle, på cellens dato (uge + ugedag)."""
    out = []
    for c in cells:
        if d := cell_date(c.week, c.weekday, today):
            out.append(Event(d, None, "warning", c.text, cell=d))
    return out


def unique_uids(events: list[Event]) -> list[Event]:
    """Giv celler med samme placering hver sit UID (``-2``, ``-3``), så ingen forsvinder."""
    seen: dict[str, int] = {}
    out = []
    for ev in events:
        n = seen[ev.uid] = seen.get(ev.uid, 0) + 1
        out.append(replace(ev, n=n) if n > 1 else ev)
    return out


def place(raw: RawEvent) -> str:
    weekday = WEEKDAYS[raw.weekday]
    return f"uge {raw.week}, {weekday}" if raw.week else weekday


def cell_text(raw: RawEvent) -> str:
    t = f" {raw.time[0]:02d}:{raw.time[1]:02d}" if raw.time else ""
    return f"{raw.day}/{raw.month}{t} {raw.label}"


_TIME_RE = re.compile(r"\d{1,2}[:.]\d{2}")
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
    None (-> advarsel) ved ugyldig dato, hvis en gus mangler tidspunkt (kun gæstedage er heldag),
    eller hvis teksten indeholder endnu et klokkeslæt (fx to gus i én celle)."""
    d = infer_date(raw.day, raw.month, today)
    kind, gusmester = classify(raw.label)
    if d is None or (raw.time is None and kind != "gaestedag") or _TIME_RE.search(raw.label):
        return None
    mismatch = ""
    if d.weekday() != raw.weekday or (raw.week and d.isocalendar().week != raw.week):
        mismatch = place(raw)
    start = time(*raw.time) if raw.time else None
    return Event(d, start, kind, gusmester, mismatch, cell_date(raw.week, raw.weekday, today))
