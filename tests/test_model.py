from datetime import date, time

from gus.model import (
    Event,
    classify,
    infer_date,
    infer_week_date,
    to_event,
    unique_uids,
    warning_events,
)
from gus.parse import RawEvent, Unparsed

TODAY = date(2026, 12, 13)


def test_infer_date_crosses_new_year():
    assert infer_date(1, 1, TODAY) == date(2027, 1, 1)  # Fre 1/1
    assert infer_date(26, 10, TODAY) == date(2026, 10, 26)  # Man 26/10
    assert infer_date(31, 2, TODAY) is None  # ugyldig dato


def test_infer_date_stale_spring_table_over_summer():
    # Forårets tabel ligger stadig på siden i oktober: datoerne er fortid, ikke næste forår.
    oct_2027 = date(2027, 10, 20)
    assert infer_date(15, 4, oct_2027) == date(2027, 4, 15)
    assert infer_date(1, 3, oct_2027) == date(2027, 3, 1)


def test_infer_date_horizon():
    assert infer_date(10, 4, date(2026, 12, 13)) == date(2027, 4, 10)  # 118 dage frem
    assert infer_date(15, 4, date(2026, 12, 13)) == date(2026, 4, 15)  # 123 dage frem: for langt -> fortid
    assert infer_date(29, 2, date(2027, 12, 1)) == date(2028, 2, 29)  # skudår


def test_infer_week_date():
    assert infer_week_date(51, 2, TODAY) == date(2026, 12, 16)  # onsdag uge 51
    assert infer_week_date(53, 4, TODAY) == date(2027, 1, 1)  # fredag uge 53 (2026 har 53 uger)
    assert infer_week_date(2, 0, TODAY) == date(2027, 1, 11)  # uge 2 set fra december
    assert infer_week_date(44, 0, TODAY) == date(2026, 10, 26)


def test_to_event_ok():
    ev = to_event(RawEvent(4, 1, 1, (17, 0), "MIC+CH", 53), TODAY)
    assert ev == Event(date(2027, 1, 1), time(17, 0), "gus", "MIC+CH", cell=date(2027, 1, 1))
    assert ev.uid == "gus-20270101@svanevinterbad"


def test_to_event_text_is_authoritative_mismatch_flagged():
    # 27/10/2026 er tirsdag i uge 44
    def ev(weekday, week=None):
        return to_event(RawEvent(weekday, 27, 10, (19, 0), "X", week), TODAY)

    assert ev(1, 44).mismatch == "" and ev(1).mismatch == ""
    wrong_day = ev(0, 44)  # står i mandagsrækken
    assert wrong_day.date == date(2026, 10, 27) and wrong_day.mismatch == "uge 44, mandag"
    assert wrong_day.uid == "gus-20261026@svanevinterbad"  # UID fra cellen (mandag 26/10)
    assert ev(1, 45).mismatch == "uge 45, tirsdag"  # rigtig ugedag, forkert uge
    assert ev(5).mismatch == "lørdag"  # uge ukendt
    assert ev(5).uid == "gus-20261027@svanevinterbad"  # uden uge: UID fra tekstens dato


def test_to_event_unreadable():
    assert to_event(RawEvent(0, 31, 2, None, "X"), TODAY) is None  # ugyldig dato
    assert to_event(RawEvent(1, 27, 10, None, "MIC+CH", 44), TODAY) is None  # gus uden tid
    assert to_event(RawEvent(2, 16, 12, (11, 0), "HB 19:00 JB", 51), TODAY) is None  # to klokkeslæt
    assert to_event(RawEvent(2, 16, 12, (11, 0), "HB / 19.00 JB", 51), TODAY) is None


def test_warning_and_fixed_cell_share_uid():
    (warning,) = warning_events([Unparsed("16/12 kl elleve? HB", 2, 51), Unparsed("ingen uge", 0, None)], TODAY)
    assert warning == Event(date(2026, 12, 16), None, "warning", "16/12 kl elleve? HB", cell=date(2026, 12, 16))
    fixed = to_event(RawEvent(2, 16, 12, (11, 0), "HB", 51), TODAY)
    assert warning.uid == fixed.uid == "gus-20261216@svanevinterbad"


def test_copy_paste_gives_two_events():
    a = to_event(RawEvent(6, 8, 11, (18, 0), "PJN", 45), TODAY)  # rigtig placering
    b = to_event(RawEvent(6, 8, 11, (18, 0), "MS", 46), TODAY)  # copy-paste: står under uge 46
    assert a.uid == "gus-20261108@svanevinterbad" and a.mismatch == ""
    assert b.uid == "gus-20261115@svanevinterbad" and b.mismatch == "uge 46, søndag"
    assert a.date == b.date and a.start == b.start


def test_unique_uids():
    a = Event(date(2026, 12, 16), time(11, 0), "gus", "HB")
    b = Event(date(2026, 12, 16), time(11, 0), "gus", "BL")  # samme celle-placering (fx dobbelt tabel)
    c = Event(date(2026, 12, 17), time(11, 0), "gus", "BL")
    assert [e.uid for e in unique_uids([a, b, c])] == [
        "gus-20261216@svanevinterbad",
        "gus-20261216-2@svanevinterbad",
        "gus-20261217@svanevinterbad",
    ]


def test_classify():
    assert classify("MIC+CH") == ("gus", "MIC+CH")
    assert classify("GÆSTEDAG") == ("gaestedag", "")
    assert classify("Børnegus HB") == ("boernegus", "HB")
    assert classify("Børnegus (HB)") == ("boernegus", "HB")
    assert classify("Børnegus") == ("boernegus", "")
