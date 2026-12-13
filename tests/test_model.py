from datetime import date, time

from gus.model import (
    Event,
    classify,
    combine_duplicates,
    infer_date,
    infer_week_date,
    to_event,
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
    assert to_event(RawEvent(1, 27, 10, None, "MIC+CH", 44), TODAY) is None  # gus uden tid


def test_classify():
    assert classify("MIC+CH") == ("gus", "MIC+CH")
    assert classify("GÆSTEDAG") == ("gaestedag", "")
    assert classify("Børnegus HB") == ("boernegus", "HB")
    assert classify("Børnegus (HB)") == ("boernegus", "HB")
    assert classify("Børnegus") == ("boernegus", "")


def test_uid():
    assert Event(date(2026, 10, 26), time(19, 0), "gus", "X").uid == "gus-20261026-1900@svanevinterbad"
    assert Event(date(2026, 11, 7), None, "gaestedag", "").uid == "gus-20261107-allday@svanevinterbad"


def test_infer_week_date():
    assert infer_week_date(51, 2, TODAY) == date(2026, 12, 16)  # onsdag uge 51
    assert infer_week_date(53, 4, TODAY) == date(2027, 1, 1)  # fredag uge 53 (2026 har 53 uger)
    assert infer_week_date(2, 0, TODAY) == date(2027, 1, 11)  # uge 2 set fra december
    assert infer_week_date(44, 0, TODAY) == date(2026, 10, 26)


def test_warning_events_grouped_per_day():
    cells = [Unparsed("???", 2, 51), Unparsed("!!!", 2, 51), Unparsed("x", 3, 51), Unparsed("ingen uge", 0, None)]
    assert warning_events(cells, TODAY) == [
        Event(date(2026, 12, 16), None, "warning", "??? / !!!"),
        Event(date(2026, 12, 17), None, "warning", "x"),
    ]
    assert warning_events(cells, TODAY)[0].uid == "gus-20261216-warn@svanevinterbad"


def test_second_time_in_label_is_warning():
    assert to_event(RawEvent(2, 16, 12, (11, 0), "HB 19:00 JB", 51), TODAY) is None
    assert to_event(RawEvent(2, 16, 12, (11, 0), "HB / 19.00 JB", 51), TODAY) is None


def test_combine_duplicates():
    a = RawEvent(6, 8, 11, (18, 0), "PJN", 45)  # rigtig placering
    b = RawEvent(6, 8, 11, (18, 0), "MS", 46)  # copy-paste: står under uge 46
    c = RawEvent(6, 22, 11, (17, 0), "TL", 47)
    pairs = [(r, to_event(r, TODAY)) for r in (a, b, c)]
    out = combine_duplicates(pairs)
    assert len(out) == 2
    dup = out[0]
    assert dup.uid == "gus-20261108-1800@svanevinterbad"
    assert dup.gusmester == "PJN / MS"
    assert dup.mismatch == ""
    assert dup.duplicate == 'uge 45, søndag: "8/11 18:00 PJN" / uge 46, søndag: "8/11 18:00 MS"'
    assert out[1] == pairs[2][1]


def test_combine_identical_text_is_still_flagged():
    a = RawEvent(6, 8, 11, (18, 0), "PJN", 45)
    b = RawEvent(6, 8, 11, (18, 0), "PJN", 46)
    (dup,) = combine_duplicates([(r, to_event(r, TODAY)) for r in (a, b)])
    assert dup.gusmester == "PJN" and dup.duplicate
