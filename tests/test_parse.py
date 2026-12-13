import pytest

from gus.parse import Cell, LayoutError, parse_html


def test_fixture(fixture_html):
    cells = parse_html(fixture_html)
    assert len(cells) == 44
    assert Cell("26/10, 19:00 MIC+CH", 0, 44) in cells
    assert Cell("7/11 GÆSTEDAG", 5, 45) in cells
    assert Cell("20/12, 15:00 Børnegus HB", 6, 51) in cells
    assert Cell("1/1, 17:00 MIC+CH", 4, 53) in cells


def test_empty_cells_and_header_rows_skipped():
    html = """<div class="stom-kalender"><table>
      <tr><td>Ugedag</td><td>Uge 44</td><td>Uge 45</td></tr>
      <tr><td>Mandag</td><td><p>26/10, 19:00</p><p>MIC+CH</p></td><td>&nbsp;</td></tr>
      <tr><td>Tirsdag</td><td>Aflyst pga. storm</td><td></td></tr>
    </table></div>"""
    assert parse_html(html) == [Cell("26/10, 19:00 MIC+CH", 0, 44), Cell("Aflyst pga. storm", 1, 44)]


def test_cell_without_week_is_layout_error():
    html = '<div class="stom-kalender"><table><tr><td>Mandag</td><td>26/10, 19:00 X</td></tr></table></div>'
    with pytest.raises(LayoutError):
        parse_html(html)


def test_empty_html():
    assert parse_html("<html></html>") == []


def test_stray_rows_do_not_reset_weeks():
    html = """<div class="stom-kalender"><table>
      <tr><td>Ugedag</td><td>Uge 44</td></tr>
      <tr><td></td><td></td></tr>
      <tr><td>November</td></tr>
      <tr><td>Mandag</td><td>26/10, 19:00 MIC+CH</td></tr>
    </table></div>"""
    assert parse_html(html) == [Cell("26/10, 19:00 MIC+CH", 0, 44)]


@pytest.mark.parametrize("row", [
    '<tr><td>Ugedag</td><td colspan="2">Uge 44</td><td>Uge 45</td></tr><tr><td>Mandag</td><td>x</td></tr>',
    '<tr><td>Ugedag</td><td>Uge 44</td></tr><tr><td>Mandag</td><td rowspan="2">x</td></tr>',
])
def test_merged_cells_are_layout_error(row):
    with pytest.raises(LayoutError):
        parse_html(f'<div class="stom-kalender"><table>{row}</table></div>')


def test_fixture_has_no_spans_issue(fixture_html):
    # WP Table Builder skriver colspan="1" rowspan="1" på alle celler; det må ikke udløse LayoutError.
    assert len(parse_html(fixture_html)) == 44


def test_control_chars_stripped_and_length_capped():
    long = "x" * 500
    html = f"""<div class="stom-kalender"><table>
      <tr><td>Ugedag</td><td>Uge 44</td><td>Uge 45</td></tr>
      <tr><td>Mandag</td><td>26/10, 19:00 MI\x00C\x07+CH\u200b</td><td>{long}</td></tr>
    </table></div>"""
    cells = parse_html(html)
    assert cells[0].text == "26/10, 19:00 MIC+CH"
    assert len(cells[1].text) == 200
