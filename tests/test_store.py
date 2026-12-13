from datetime import date, time

from gus.model import Event
from gus.store import merge

TODAY = date(2026, 12, 13)
T0, T1 = "2026-12-01T00:00:00+00:00", "2026-12-13T12:00:00+00:00"

def ev(d, t, kind, gusmester):
    return Event(d, t, kind, gusmester, d)


PAST = ev(date(2026, 11, 1), time(17, 0), "gus", "MS")
FUTURE = ev(date(2026, 12, 20), time(15, 0), "boernegus", "HB")
FUTURE2 = ev(date(2026, 12, 21), time(17, 0), "gus", "TL")


def _initial():
    store, stats = merge({}, [PAST, FUTURE, FUTURE2], TODAY, T0)
    assert len(stats.added) == 3
    return store


def test_future_event_removed_past_event_kept():
    store, stats = merge(_initial(), [FUTURE2], TODAY, T1)
    assert stats.removed == [FUTURE.uid]
    assert PAST.uid in store  # arkiv
    assert FUTURE.uid not in store
    assert set(store) == {PAST.uid, FUTURE2.uid}


def test_changed_gusmester_keeps_uid_and_bumps_sequence():
    changed = ev(FUTURE2.date, FUTURE2.start, "gus", "JB")
    store, stats = merge(_initial(), [PAST, FUTURE, changed], TODAY, T1)
    assert stats.changed == [FUTURE2.uid]
    rec = store[FUTURE2.uid]
    assert rec["gusmester"] == "JB"
    assert rec["sequence"] == 1
    assert rec["updated"] == T1


def test_unchanged_does_not_touch_updated():
    initial = _initial()
    store, stats = merge(initial, [PAST, FUTURE, FUTURE2], TODAY, T1)
    assert stats.summary == "+0 ~0 -0"
    assert store == initial


def test_merge_does_not_mutate_input():
    initial = _initial()
    snapshot = {k: dict(v) for k, v in initial.items()}
    merge(initial, [ev(FUTURE2.date, FUTURE2.start, "gus", "JB")], TODAY, T1)
    assert initial == snapshot


def test_warning_not_archived():
    past_warning = ev(date(2026, 11, 2), None, "warning", "???")
    store, _ = merge({}, [past_warning, PAST], TODAY, T0)
    store, stats = merge(store, [PAST], TODAY, T1)
    assert stats.removed == [past_warning.uid]
    assert set(store) == {PAST.uid}

