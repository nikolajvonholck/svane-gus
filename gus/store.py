"""Tilstand (events.json) og flette-logik."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import date, time
from pathlib import Path

from .model import WARNING, Event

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
        "cell": ev.cell.isoformat(),
    }


def record_date(rec: dict, key: str = "date") -> date:
    return date.fromisoformat(rec[key])


def record_start(rec: dict) -> time | None:
    return time.fromisoformat(rec["start"]) if rec["start"] else None


def load(path: Path) -> Store:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def dumps(store: Store) -> str:
    return json.dumps(store, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def upcoming(store: Store, today: date) -> list[str]:
    return [uid for uid, rec in store.items() if record_date(rec) >= today]


def merge(store: Store, events: list[Event], today: date, now: str) -> tuple[Store, MergeStats]:
    """Flet events fra siden ind i ``store``. Returnerer en ny store; input ændres ikke.

    - Events fra siden indsættes/opdateres; ``updated``/``sequence`` ændres kun ved reel ændring.
    - Kommende events, som ikke længere er på siden, fjernes.
    - Fortidige events bevares som arkiv (undtagen advarsler).
    """
    stats = MergeStats()
    new: Store = {}
    for ev in events:
        content, old = event_content(ev), store.get(ev.uid)
        if old is None:
            new[ev.uid] = {**content, "updated": now, "sequence": 0}
            stats.added.append(ev.uid)
        elif any(old.get(k) != v for k, v in content.items()):
            new[ev.uid] = {**content, "updated": now, "sequence": old["sequence"] + 1}
            stats.changed.append(ev.uid)
        else:
            new[ev.uid] = dict(old)

    for uid, rec in store.items():
        if uid in new:
            continue
        if record_date(rec) >= today or rec["kind"] == WARNING:
            stats.removed.append(uid)
        else:
            new[uid] = dict(rec)

    return new, stats
