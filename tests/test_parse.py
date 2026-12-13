from datetime import date

from gus.model import to_event
from gus.parse import RawEvent, Unparsed, parse_cell, parse_html

TODAY = date(2026, 12, 13)


def test_fixture_known_cases(fixture_html):
    res = parse_html(fixture_html)
    assert res.unparsed == []
    assert len(res.events) == res.cells == 44
    assert RawEvent(0, 26, 10, (19, 0), "MIC+CH", 44) in res.events
    assert RawEvent(5, 7, 11, None, "GÆSTEDAG", 45) in res.events
    assert RawEvent(6, 20, 12, (15, 0), "Børnegus HB", 51) in res.events
    assert RawEvent(4, 1, 1, (17, 0), "MIC+CH", 53) in res.events


def test_fixture_dates_match_weekday_and_week(fixture_html):
    for ev in parse_html(fixture_html).events:
        assert to_event(ev, TODAY) is not None, ev


def test_cell_variants():
    assert parse_cell("26/10, 19:00 MIC+CH", 0) == RawEvent(0, 26, 10, (19, 0), "MIC+CH")
    assert parse_cell("7/11 GÆSTEDAG", 5) == RawEvent(5, 7, 11, None, "GÆSTEDAG")
    assert parse_cell("20/12, 15.00 Børnegus (HB)", 6) == RawEvent(6, 20, 12, (15, 0), "Børnegus (HB)")
    assert parse_cell("noget helt andet", 0) is None
    assert parse_cell("26/10, 25:00 X", 0) is None


def test_unparseable_cells_are_counted_not_fatal():
    html = """<div class="stom-kalender"><table>
      <tr><td>Ugedag</td><td>Uge 44</td></tr>
      <tr><td>Mandag</td><td>26/10, 19:00 MIC+CH</td></tr>
      <tr><td>Tirsdag</td><td>Aflyst pga. storm</td></tr>
      <tr><td>Onsdag</td><td>&nbsp;</td></tr>
    </table></div>"""
    res = parse_html(html)
    assert res.events == [RawEvent(0, 26, 10, (19, 0), "MIC+CH", 44)]
    assert res.unparsed == [Unparsed("Aflyst pga. storm", 1, 44)]
    assert res.cells == 2


def test_empty_html():
    res = parse_html("<html></html>")
    assert res.events == [] and res.cells == 0
