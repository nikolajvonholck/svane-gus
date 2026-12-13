from datetime import date, time

from gus.model import Event, classify, infer_date, to_event
from gus.parse import RawEvent

TODAY = date(2026, 12, 13)


def test_infer_date_crosses_new_year():
    assert infer_date(1, 1, TODAY) == date(2027, 1, 1)  # Fre 1/1
    assert infer_date(26, 10, TODAY) == date(2026, 10, 26)  # Man 26/10
    assert infer_date(31, 2, TODAY) is None  # ugyldig dato


def test_to_event_ok():
    ev = to_event(RawEvent(4, 1, 1, (17, 0), "MIC+CH", 53), TODAY)
    assert ev == Event(date(2027, 1, 1), time(17, 0), "gus", "MIC+CH")


def test_to_event_text_is_authoritative_mismatch_flagged():
    # 27/10/2026 er tirsdag i uge 44
    def ev(weekday, week=None):
        return to_event(RawEvent(weekday, 27, 10, (19, 0), "X", week), TODAY)

    assert ev(1, 44).mismatch == "" and ev(1).mismatch == ""
    assert ev(0, 44) == Event(date(2026, 10, 27), time(19, 0), "gus", "X", "uge 44, mandag")  # forkert ugedag
    assert ev(1, 45).mismatch == "uge 45, tirsdag"  # rigtig ugedag, forkert uge
    assert ev(5).mismatch == "lørdag"  # uge ukendt
    assert to_event(RawEvent(0, 31, 2, None, "X"), TODAY) is None  # ugyldig dato


def test_classify():
    assert classify("MIC+CH") == ("gus", "MIC+CH")
    assert classify("GÆSTEDAG") == ("gaestedag", "")
    assert classify("Børnegus HB") == ("boernegus", "HB")
    assert classify("Børnegus (HB)") == ("boernegus", "HB")
    assert classify("Børnegus") == ("boernegus", "")


def test_uid():
    assert Event(date(2026, 10, 26), time(19, 0), "gus", "X").uid == "gus-20261026-1900@svanevinterbad"
    assert Event(date(2026, 11, 7), None, "gaestedag", "").uid == "gus-20261107-allday@svanevinterbad"
