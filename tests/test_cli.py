import json

import scrape
from tests.conftest import FIXTURE

ARGS = ["--html", str(FIXTURE), "--today", "2026-12-13"]


def _paths(tmp_path):
    return tmp_path / "events.json", tmp_path / "docs" / "gus.ics"


def test_idempotent(tmp_path):
    store, out = _paths(tmp_path)
    args = ARGS + ["--store", str(store), "--out", str(out)]
    assert scrape.main(args) == 0
    first = (store.read_bytes(), out.read_bytes())
    assert len(json.loads(first[0])) == 44
    assert first[1].count(b"BEGIN:VEVENT") == 44

    assert scrape.main(args) == 0
    assert (store.read_bytes(), out.read_bytes()) == first


def test_empty_html_fails_and_leaves_files(tmp_path):
    store, out = _paths(tmp_path)
    assert scrape.main(ARGS + ["--store", str(store), "--out", str(out)]) == 0
    before = (store.read_bytes(), out.read_bytes())

    empty = tmp_path / "empty.html"
    empty.write_text("<html><body></body></html>")
    rc = scrape.main(["--html", str(empty), "--today", "2026-12-13", "--store", str(store), "--out", str(out)])
    assert rc != 0
    assert (store.read_bytes(), out.read_bytes()) == before


def test_empty_html_first_run_writes_nothing(tmp_path):
    store, out = _paths(tmp_path)
    empty = tmp_path / "empty.html"
    empty.write_text("")
    assert scrape.main(["--html", str(empty), "--store", str(store), "--out", str(out)]) != 0
    assert not store.exists() and not out.exists()


def test_page_shrinks_too_much_fails(tmp_path):
    store, out = _paths(tmp_path)
    assert scrape.main(ARGS + ["--store", str(store), "--out", str(out)]) == 0
    before = store.read_bytes()

    tiny = tmp_path / "tiny.html"
    tiny.write_text(
        '<div class="stom-kalender"><table><tr><td>Ugedag</td><td>Uge 51</td></tr>'
        "<tr><td>Mandag</td><td>14/12, 19:00 MIC+CH</td></tr></table></div>"
    )
    rc = scrape.main(["--html", str(tiny), "--today", "2026-12-13", "--store", str(store), "--out", str(out)])
    assert rc == 2
    assert store.read_bytes() == before


def test_too_many_unparsed_fails(tmp_path):
    store, out = _paths(tmp_path)
    bad = tmp_path / "bad.html"
    bad.write_text(
        '<div class="stom-kalender"><table><tr><td>Ugedag</td><td>Uge 51</td><td>Uge 52</td></tr>'
        "<tr><td>Mandag</td><td>14/12, 19:00 MIC+CH</td><td>???</td></tr></table></div>"
    )
    rc = scrape.main(["--html", str(bad), "--today", "2026-12-13", "--store", str(store), "--out", str(out)])
    assert rc == 2
    assert not store.exists()


def test_date_not_matching_cell_uses_text_and_flags(tmp_path, fixture_html):
    store, out = _paths(tmp_path)
    html = tmp_path / "typo.html"
    # Mandag uge 44 siger "27/10" (tirsdag), søndag uge 46 siger "8/11" (søndag, men uge 45).
    html.write_bytes(
        fixture_html.replace(b">26/10, 19:00<", b">27/10, 19:00<").replace(b">15/11, 17:00<", b">8/11, 17:00<")
    )
    args = ["--html", str(html), "--today", "2026-12-13", "--store", str(store), "--out", str(out)]
    assert scrape.main(args) == 0
    events = json.loads(store.read_text())
    assert len(events) == 44
    assert events["gus-20261027-1900@svanevinterbad"]["mismatch"] == "uge 44, mandag"
    assert events["gus-20261108-1700@svanevinterbad"]["mismatch"] == "uge 46, søndag"
    ics = out.read_text()
    assert "SUMMARY:Gus – MIC+CH ⚠ står under uge 44\\, mandag" in ics
    assert "Datoen fra teksten er brugt" in ics


def test_unreadable_cell_becomes_warning_then_fixed(tmp_path, fixture_html):
    store, out = _paths(tmp_path)
    html = tmp_path / "bad.html"
    # Onsdag uge 51 (16/12): "16/12, 11:00 HB" -> ulæselig
    html.write_bytes(fixture_html.replace(b">16/12, 11:00<", b">16/12 kl elleve?<"))
    args = ["--html", str(html), "--today", "2026-12-13", "--store", str(store), "--out", str(out)]
    assert scrape.main(args) == 0
    events = json.loads(store.read_text())
    assert len(events) == 44
    assert events["gus-20261216-warn@svanevinterbad"]["kind"] == "warning"
    assert "gus-20261216-1100@svanevinterbad" not in events
    ics = out.read_text()
    assert 'SUMMARY:⚠ Ulæselig gus: "16/12 kl elleve? HB"' in ics
    assert "uge 51\\, onsdag" in ics

    # Klubben retter cellen: advarslen forsvinder, det rigtige event kommer.
    html.write_bytes(fixture_html)
    assert scrape.main(args) == 0
    events = json.loads(store.read_text())
    assert "gus-20261216-warn@svanevinterbad" not in events
    assert "gus-20261216-1100@svanevinterbad" in events


def test_copy_paste_duplicate_is_flagged_not_lost(tmp_path, fixture_html):
    store, out = _paths(tmp_path)
    html = tmp_path / "dup.html"
    # Søndag uge 46 ("15/11, 17:00 MS") får copy-pastet datoen fra søndag uge 45 ("8/11, 18:00 PJN").
    html.write_bytes(fixture_html.replace(b">15/11, 17:00<", b">8/11, 18:00<"))
    args = ["--html", str(html), "--today", "2026-12-13", "--store", str(store), "--out", str(out)]
    assert scrape.main(args) == 0
    events = json.loads(store.read_text())
    assert len(events) == 43
    dup = events["gus-20261108-1800@svanevinterbad"]
    assert dup["gusmester"] == "PJN / MS"
    ics = out.read_text()
    assert "SUMMARY:Gus – PJN / MS ⚠ dobbelt" in ics
    assert "Dobbelt: Flere celler" in ics
