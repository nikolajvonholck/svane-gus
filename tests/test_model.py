from datetime import date, time

import pytest

from gus.model import Event, cell_to_event, classify, infer_week_date, nearest_date, unique_uids
from gus.parse import Cell, LayoutError, parse_html

TODAY = date(2026, 12, 13)


def ev(text, weekday, week):
    return cell_to_event(Cell(text, weekday, week), TODAY)


def test_nearest_date_to_cell():
    assert nearest_date(1, 1, date(2026, 12, 28)) == date(2027, 1, 1)  # celle i uge 53 -> nytår
    assert nearest_date(31, 12, date(2027, 1, 1)) == date(2026, 12, 31)
    assert nearest_date(26, 10, date(2026, 11, 15)) == date(2026, 10, 26)  # copy-paste fra tidligere uge
    assert nearest_date(29, 2, date(2028, 3, 1)) == date(2028, 2, 29)  # skudår
    assert nearest_date(31, 2, TODAY) is None  # ugyldig dato


def test_infer_week_date_stale_spring_table_over_summer():
    # Forårets tabel ligger stadig på siden i oktober: ugerne er fortid, ikke næste forår.
    oct_2027 = date(2027, 10, 20)
    assert infer_week_date(15, 3, oct_2027) == date(2027, 4, 15)
    assert infer_week_date(9, 0, oct_2027) == date(2027, 3, 1)


def test_infer_week_date_horizon():
    assert infer_week_date(14, 5, TODAY) == date(2027, 4, 10)  # lørdag uge 14: 118 dage frem
    assert infer_week_date(15, 2, TODAY) == date(2026, 4, 8)  # onsdag uge 15 2027 er 122 dage frem -> 2026


def test_text_year_follows_cell_at_horizon_edge():
    # Celle mandag uge 15 = 2027-04-12 (inden for 120 dage); teksten "13/4" skal blive 2027, ikke 2026.
    e = ev("13/4, 19:00 X", 0, 15)
    assert e.cell == date(2027, 4, 12) and e.date == date(2027, 4, 13)


def test_infer_week_date():
    assert infer_week_date(51, 2, TODAY) == date(2026, 12, 16)  # onsdag uge 51
    assert infer_week_date(53, 4, TODAY) == date(2027, 1, 1)  # fredag uge 53 (2026 har 53 uger)
    assert infer_week_date(2, 0, TODAY) == date(2027, 1, 11)  # uge 2 set fra december
    assert infer_week_date(44, 0, TODAY) == date(2026, 10, 26)


def test_classify():
    assert classify("MIC+CH") == ("gus", "MIC+CH")
    assert classify("GÆSTEDAG") == ("gaestedag", "")
    assert classify("Børnegus HB") == ("boernegus", "HB")
    assert classify("Børnegus (HB)") == ("boernegus", "HB")
    assert classify("Børnegus") == ("boernegus", "")


def test_readable_cells():
    d = date(2026, 10, 26)
    assert ev("26/10, 19:00 MIC+CH", 0, 44) == Event(d, time(19, 0), "gus", "MIC+CH", d)
    assert ev("26/10 19.00 MIC+CH", 0, 44).start == time(19, 0)
    assert ev("7/11 GÆSTEDAG", 5, 45) == Event(date(2026, 11, 7), None, "gaestedag", "", date(2026, 11, 7))
    assert ev("20/12, 15:00 Børnegus (HB)", 6, 51).kind == "boernegus"
    jan = ev("1/1, 17:00 MIC+CH", 4, 53)
    assert jan.date == date(2027, 1, 1) and jan.uid == "gus-20270101@svanevinterbad"


def test_fixture_cells_are_all_readable_and_well_placed(fixture_html):
    for cell in parse_html(fixture_html):
        e = cell_to_event(cell, TODAY)
        assert e.kind != "warning" and e.date == e.cell, cell


def test_text_is_authoritative_uid_from_cell():
    wrong_day = ev("27/10, 19:00 X", 0, 44)  # 27/10 er tirsdag, men står i mandagsrækken
    assert wrong_day.date == date(2026, 10, 27) and wrong_day.cell == date(2026, 10, 26)
    assert wrong_day.uid == "gus-20261026@svanevinterbad"
    wrong_week = ev("27/10, 19:00 X", 1, 45)  # rigtig ugedag, forkert uge
    assert wrong_week.date == date(2026, 10, 27) and wrong_week.cell == date(2026, 11, 3)


@pytest.mark.parametrize("text", [
    "noget helt andet",
    "31/2, 19:00 X",  # ugyldig dato
    "16/12 MIC+CH",  # gus uden tid
    "16/12, 25:00 MIC+CH",  # ugyldigt tidspunkt
    "16/12, 11:00 HB 19:00 JB",  # to gus i én celle
    "16/12 kl elleve? HB",
])
def test_unreadable_cell_is_warning_on_cell_date(text):
    d = date(2026, 12, 16)
    assert ev(text, 2, 51) == Event(d, None, "warning", text, d)


def test_warning_and_fixed_cell_share_uid():
    assert ev("16/12 kl elleve? HB", 2, 51).uid == ev("16/12, 11:00 HB", 2, 51).uid == "gus-20261216@svanevinterbad"


def test_copy_paste_gives_two_events():
    a = ev("8/11, 18:00 PJN", 6, 45)
    b = ev("8/11, 18:00 MS", 6, 46)  # copy-paste: står under uge 46
    assert (a.date, a.start) == (b.date, b.start)
    assert a.uid == "gus-20261108@svanevinterbad" and b.uid == "gus-20261115@svanevinterbad"


def test_invalid_week_is_layout_error():
    with pytest.raises(LayoutError):
        ev("1/1, 17:00 X", 0, 60)


def test_unique_uids():
    d = date(2026, 12, 16)
    a, b = Event(d, time(11, 0), "gus", "HB", d), Event(d, time(11, 0), "gus", "BL", d)  # samme celle
    c = Event(d, time(11, 0), "gus", "BL", date(2026, 12, 17))
    assert [e.uid for e in unique_uids([a, b, c])] == [
        "gus-20261216@svanevinterbad",
        "gus-20261216-2@svanevinterbad",
        "gus-20261217@svanevinterbad",
    ]
