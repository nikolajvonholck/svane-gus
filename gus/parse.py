"""HTML -> celler. Ren funktion, intet netværk.

Siden (https://svanevinterbad.dk/Gus) har WP Table Builder-tabeller inde i
``<div class="stom-kalender">``. Tabellerne er *transponerede*:

    | Ugedag  | Uge 44               | Uge 45         | ...
    | Mandag  | 26/10, 19:00 MIC+CH  |                | ...
    | Lørdag  |                      | 7/11 GÆSTEDAG  | ...

Ugedagen står i rækkeoverskriften, ugenummeret i kolonneoverskriften.
"""

from __future__ import annotations

import re
import unicodedata
from typing import NamedTuple

from bs4 import BeautifulSoup

WEEKDAYS = ["mandag", "tirsdag", "onsdag", "torsdag", "fredag", "lørdag", "søndag"]

_WEEK_RE = re.compile(r"uge\s*(\d{1,2})", re.IGNORECASE)
MAX_CELL_LEN = 200


class LayoutError(Exception):
    """Siden har ikke den forventede opbygning."""


class Cell(NamedTuple):
    text: str  # fx "26/10, 19:00 MIC+CH"
    weekday: int  # 0 = mandag, fra rækkeoverskriften
    week: int  # fra kolonneoverskriften


def _text(td) -> str:
    """Cellens tekst: <p>'er samlet, whitespace normaliseret, kontroltegn fjernet, længde begrænset."""
    text = " ".join(td.get_text(" ").split())
    return "".join(c for c in text if unicodedata.category(c)[0] != "C")[:MAX_CELL_LEN]


def _has_span(tds) -> bool:
    return any(str(td.get(a, "1")).strip() != "1" for td in tds for a in ("colspan", "rowspan"))


def parse_html(html: str | bytes) -> list[Cell]:
    """Alle ikke-tomme celler i gusplanen.

    Rækker der hverken er en ugedag eller en "Uge N"-overskrift (tomme rækker, titler) ignoreres.
    Flettede celler (colspan/rowspan) i de relevante rækker giver LayoutError, da kolonnerne så
    ikke længere passer med ugenumrene.
    """
    cells = []
    weeks: dict[int, int] = {}  # kolonne -> ugenummer, fra seneste overskriftsrække
    for tr in BeautifulSoup(html, "html.parser").select(".stom-kalender tr"):
        tds = tr.find_all(["td", "th"])
        texts = [_text(td) for td in tds]
        if not texts:
            continue
        if texts[0].lower() not in WEEKDAYS:
            if found := {i: int(m[1]) for i, t in enumerate(texts) if (m := _WEEK_RE.search(t))}:
                if _has_span(tds):
                    raise LayoutError(f"Flettede celler i ugeoverskriften: {texts}")
                weeks = found
            continue
        if _has_span(tds):
            raise LayoutError(f"Flettede celler i rækken {texts[0]!r}")
        weekday = WEEKDAYS.index(texts[0].lower())
        for col, text in enumerate(texts[1:], start=1):
            if not text:
                continue
            if col not in weeks:
                raise LayoutError(f"Celle uden ugenummer i kolonneoverskriften: {text!r}")
            cells.append(Cell(text, weekday, weeks[col]))
    return cells
