"""HTML -> rå events. Ren funktion, intet netværk.

Siden (https://svanevinterbad.dk/Gus) har WP Table Builder-tabeller inde i
``<div class="stom-kalender">``. Tabellerne er *transponerede*:

    | Ugedag  | Uge 44               | Uge 45         | ...
    | Mandag  | 26/10, 19:00 MIC+CH  |                | ...
    | Lørdag  |                      | 7/11 GÆSTEDAG  | ...

Ugedagen står i rækkeoverskriften, ugenummeret i kolonneoverskriften ("Ugedag | Uge 44 ...").
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import NamedTuple

from bs4 import BeautifulSoup

WEEKDAYS = ["mandag", "tirsdag", "onsdag", "torsdag", "fredag", "lørdag", "søndag"]

_WEEK_RE = re.compile(r"uge\s*(\d{1,2})", re.IGNORECASE)
_CELL_RE = re.compile(r"^(\d{1,2})/(\d{1,2})(?:,?\s*(\d{1,2})[:.](\d{2}))?\s+(\S.*)$")


class RawEvent(NamedTuple):
    weekday: int  # 0 = mandag
    day: int
    month: int
    time: tuple[int, int] | None
    label: str
    week: int | None = None  # ugenummer fra kolonneoverskriften


class Unparsed(NamedTuple):
    text: str
    weekday: int
    week: int | None


@dataclass
class ParseResult:
    events: list[RawEvent] = field(default_factory=list)
    unparsed: list[Unparsed] = field(default_factory=list)
    cells: int = 0  # ikke-tomme dataceller


def _text(el) -> str:
    return " ".join(el.get_text(" ").split())  # samler <p>'er og fjerner nbsp/whitespace


def parse_cell(text: str, weekday: int, week: int | None = None) -> RawEvent | None:
    m = _CELL_RE.match(text)
    if not m:
        return None
    day, month, hh, mm, label = m.groups()
    time = (int(hh), int(mm)) if hh else None
    if time and not (time[0] < 24 and time[1] < 60):
        return None
    return RawEvent(weekday, int(day), int(month), time, label, week)


def parse_html(html: str | bytes) -> ParseResult:
    result = ParseResult()
    weeks: dict[int, int] = {}  # kolonne -> ugenummer, fra seneste overskriftsrække
    for tr in BeautifulSoup(html, "html.parser").select(".stom-kalender tr"):
        texts = [_text(td) for td in tr.find_all(["td", "th"])]
        if not texts:
            continue
        if texts[0].lower() not in WEEKDAYS:
            weeks = {i: int(m[1]) for i, t in enumerate(texts) if (m := _WEEK_RE.search(t))}
            continue
        weekday = WEEKDAYS.index(texts[0].lower())
        for col, text in enumerate(texts[1:], start=1):
            if not text:
                continue
            result.cells += 1
            ev = parse_cell(text, weekday, weeks.get(col))
            if ev:
                result.events.append(ev)
            else:
                result.unparsed.append(Unparsed(text, weekday, weeks.get(col)))
    return result
