from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from icalendar import Calendar

from gus.ics import build_calendar
from gus.model import Event
from gus.store import merge

TODAY = date(2026, 12, 13)
NOW = "2026-12-13T12:00:00+00:00"
CPH = ZoneInfo("Europe/Copenhagen")


def _store():
    events = [
        Event(date(2027, 1, 1), time(17, 0), "gus", "MIC+CH"),
        Event(date(2026, 12, 20), time(15, 0), "boernegus", "HB"),
        Event(date(2026, 11, 7), None, "gaestedag", ""),
        Event(date(2026, 11, 7), time(19, 0), "gus", "JB"),  # samme dag: tid før heldag
        Event(date(2026, 10, 26), time(19, 0), "gus", "MIC+CH"),  # sommertid -> vintertid-grænse
    ]
    return merge({}, events, TODAY, NOW)[0]


def test_calendar_properties():
    raw = build_calendar(_store()).decode()
    assert "X-WR-CALNAME:Svane Gus" in raw
    assert "X-WR-TIMEZONE:Europe/Copenhagen" in raw
    assert "REFRESH-INTERVAL;VALUE=DURATION:PT6H" in raw
    assert "X-PUBLISHED-TTL:PT6H" in raw
    assert "BEGIN:VTIMEZONE" in raw and "TZID:Europe/Copenhagen" in raw
    assert "DTSTART;TZID=Europe/Copenhagen:20270101T170000" in raw
    assert "DTSTART;VALUE=DATE:20261107" in raw


def test_events_roundtrip():
    cal = Calendar.from_ical(build_calendar(_store()))
    events = cal.walk("VEVENT")
    assert [str(e["summary"]) for e in events] == [
        "Gus – MIC+CH", "Gus – JB", "Gæstedag (Svane)", "Børnegus (HB)", "Gus – MIC+CH",
    ]  # sorteret efter start
    gus = events[0]
    start = gus.decoded("dtstart")
    assert start == datetime(2026, 10, 26, 19, 0, tzinfo=CPH)
    assert start.astimezone(timezone.utc).hour == 18  # CET = UTC+1
    assert gus.decoded("dtend") - start == timedelta(hours=1)
    assert "Svaneknoppen 7" in str(gus["location"])
    assert gus.decoded("dtstamp") == datetime(2026, 12, 13, 12, 0, tzinfo=timezone.utc)


def test_deterministic():
    assert build_calendar(_store()) == build_calendar(_store())
