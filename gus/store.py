"""Tilstand (events.json) og flette-logik."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from datetime import date, time
from pathlib import Path

from .model import Event

log = logging.getLogger(__name__)

# Felter der definerer et events indhold. Ændres et af dem, er eventet "ændret".
CONTENT_FIELDS = ("date", "start", "kind", "gusmester", "mismatch", "duplicate")

Store = dict[str, dict]


@dataclass
class MergeStats:
    added: list[str] = field(default_factory=list)
    changed: list[str] = field(default_factory=list)
    removed: list[str] = field(default_factory=list)

    @property
    def summary(self) -> str:
        return f"+{len(self.added)} ~{len(self.changed)} -{len(self.removed)}"


def event_content(ev: Event) -> dict:
    return {
        "date": ev.date.isoformat(),
        "start": ev.start.strftime("%H:%M") if ev.start else None,
        "kind": ev.kind,
        "gusmester": ev.gusmester,
        "mismatch": ev.mismatch,
        **({"duplicate": ev.duplicate} if ev.duplicate else {}),  # kun når sat: ældre records forbliver uændrede
    }


def record_date(rec: dict) -> date:
    return date.fromisoformat(rec["date"])


def record_start(rec: dict) -> time | None:
    return time.fromisoformat(rec["start"]) if rec["start"] else None


def load(path: Path) -> Store:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def dumps(store: Store) -> str:
    return json.dumps(store, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def upcoming(store: Store, today: date) -> list[str]:
    return [uid for uid, rec in store.items() if record_date(rec) >= today]


def merge(store: Store, events: list[Event], today: date, now: str) -> tuple[Store, MergeStats]:
    """Flet events fra siden ind i ``store``. Returnerer en ny store; input ændres ikke.

    - Events fra siden indsættes/overskrives; ``updated``/``sequence`` ændres kun ved reel ændring.
    - Kommende events (dato >= today), som ikke længere er på siden, fjernes.
    - Fortidige events bevares som arkiv (undtagen advarsler).
    """
    stats = MergeStats()
    new: Store = {}
    page: dict[str, Event] = {}
    for ev in events:
        if ev.uid in page and page[ev.uid] != ev:
            log.warning("To forskellige events med samme UID %s; bruger det sidste", ev.uid)
        page[ev.uid] = ev

    for uid, ev in page.items():
        content = event_content(ev)
        old = store.get(uid)
        if old is None:
            new[uid] = {**content, "first_seen": now, "updated": now, "sequence": 0}
            stats.added.append(uid)
        elif any(old.get(k) != content.get(k) for k in CONTENT_FIELDS):
            new[uid] = {**old, **content, "updated": now, "sequence": old.get("sequence", 0) + 1}
            stats.changed.append(uid)
        else:
            new[uid] = dict(old)

    for uid, rec in store.items():
        if uid in page:
            continue
        if record_date(rec) >= today or rec["kind"] == "warning":  # advarsler arkiveres ikke
            stats.removed.append(uid)
        else:
            new[uid] = dict(rec)

    return new, stats
