"""Events (fra store) -> ics-tekst. Output er deterministisk: samme store giver samme bytes."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from icalendar import Calendar, Event as VEvent, Timezone, TimezoneDaylight, TimezoneStandard

from .parse import WEEKDAYS
from .model import WARNING
from .store import Store, record_date, record_start

TZID = "Europe/Copenhagen"
TZ = ZoneInfo(TZID)
SOURCE_URL = "https://svanevinterbad.dk/Gus"
LOCATION = "Svane Vinterbad, Svaneknoppen 7, 2100 København Ø"
DURATION = timedelta(hours=1)
CALNAME = "Svane Gus"


def _vtimezone() -> Timezone:
    """Kompakt VTIMEZONE for Europe/Copenhagen (EU-regler, gældende siden 1996)."""
    tz = Timezone()
    tz.add("tzid", TZID)

    dst = TimezoneDaylight()
    dst.add("tzname", "CEST")
    dst.add("tzoffsetfrom", timedelta(hours=1))
    dst.add("tzoffsetto", timedelta(hours=2))
    dst.add("dtstart", datetime(1970, 3, 29, 2, 0, 0))
    dst.add("rrule", {"freq": "yearly", "bymonth": 3, "byday": "-1su"})
    tz.add_component(dst)

    std = TimezoneStandard()
    std.add("tzname", "CET")
    std.add("tzoffsetfrom", timedelta(hours=2))
    std.add("tzoffsetto", timedelta(hours=1))
    std.add("dtstart", datetime(1970, 10, 25, 3, 0, 0))
    std.add("rrule", {"freq": "yearly", "bymonth": 10, "byday": "-1su"})
    tz.add_component(std)
    return tz


def _utc(ts: str) -> datetime:
    return datetime.fromisoformat(ts).astimezone(timezone.utc)


def _place(d: date) -> str:
    return f"uge {d.isocalendar().week}, {WEEKDAYS[d.weekday()]}"


def _misplaced(rec: dict) -> bool:
    """Datoen i teksten passer ikke med cellens placering i tabellen."""
    return rec["cell"] != rec["date"]


def summary(rec: dict) -> str:
    kind, gusmester = rec["kind"], rec["gusmester"]
    if kind == WARNING:
        return f'⚠ Ulæselig gus: "{gusmester}"'
    if kind == "gaestedag":
        title = "Gæstedag (Svane)"
    elif kind == "boernegus":
        title = f"Børnegus ({gusmester})" if gusmester else "Børnegus"
    else:
        title = f"Gus – {gusmester}" if gusmester else "Gus"
    if _misplaced(rec):
        title += f" ⚠ står under {_place(record_date(rec, 'cell'))}"
    return title


def description(rec: dict) -> str:
    kind, gusmester, d = rec["kind"], rec["gusmester"], record_date(rec)
    if kind == WARNING:
        return f'Kunne ikke læse gusplanen under {_place(d)}: "{gusmester}"\nTjek {SOURCE_URL}'
    lines = []
    if _misplaced(rec):
        lines.append(
            f"⚠ Usikker dato: Gusplanen har dette under {_place(record_date(rec, 'cell'))}, men teksten "
            f"siger {d.day}/{d.month} ({_place(d)}). Datoen fra teksten er brugt."
        )
    if kind == "gaestedag":
        lines.append("Gæstedag i Svane Vinterbad.")
    elif gusmester:
        lines.append(f"Gusmester: {gusmester}")
    lines.append(f"Kilde: {SOURCE_URL}")
    return "\n".join(lines)


def build_calendar(store: Store) -> bytes:
    cal = Calendar()
    cal.add("prodid", "-//svane-gus//Svane Vinterbad gus-kalender//DA")
    cal.add("version", "2.0")
    cal.add("calscale", "GREGORIAN")
    cal.add("method", "PUBLISH")
    cal.add("x-wr-calname", CALNAME)
    cal.add("x-wr-caldesc", f"Gusplan for Svane Vinterbad. Kilde: {SOURCE_URL}")
    cal.add("x-wr-timezone", TZID)
    cal.add("refresh-interval", timedelta(hours=6), parameters={"VALUE": "DURATION"})
    cal.add("x-published-ttl", "PT6H")
    cal.add_component(_vtimezone())

    # UID = gus-<cellens dato>, så sorteringen følger gusplanen.
    for uid, rec in sorted(store.items()):
        d, start = record_date(rec), record_start(rec)
        ev = VEvent()
        ev.add("uid", uid)
        ev.add("dtstamp", _utc(rec["updated"]))
        ev.add("last-modified", _utc(rec["updated"]))
        ev.add("sequence", rec["sequence"])
        if start is None:
            ev.add("dtstart", d)
            ev.add("dtend", d + timedelta(days=1))
            ev.add("transp", "TRANSPARENT")
        else:
            dt = datetime.combine(d, start, tzinfo=TZ)
            ev.add("dtstart", dt)
            ev.add("dtend", dt + DURATION)
        ev.add("summary", summary(rec))
        ev.add("location", LOCATION)
        ev.add("description", description(rec))
        ev.add("url", SOURCE_URL)
        cal.add_component(ev)

    return cal.to_ical()
