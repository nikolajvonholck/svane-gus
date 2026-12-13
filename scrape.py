#!/usr/bin/env python3
"""Hent Svane Vinterbads gusplan, flet med events.json og skriv docs/gus.ics.

    python scrape.py [--html fil] [--today YYYY-MM-DD] [--out docs/gus.ics] [--store events.json]

Exit-koder: 0 = ok, 1 = netværks-/uventet fejl, 2 = sanity check fejlede (ingen filer ændret).
"""

from __future__ import annotations

import argparse
import logging
import os
import sys
from datetime import date, datetime, timezone
from pathlib import Path

import requests

from gus import ics, store
from gus.model import WARNING, cell_to_event, unique_uids
from gus.parse import LayoutError, parse_html

URL = "https://svanevinterbad.dk/Gus"
USER_AGENT = "svane-gus-ical (+https://github.com/nikolajvonholck/svane-gus)"
MAX_WARNING_RATIO = 0.20
MIN_UPCOMING_RATIO = 0.50
MIN_UPCOMING_FOR_RATIO_CHECK = 4

log = logging.getLogger("scrape")


class SanityError(Exception):
    pass


def fetch() -> bytes:
    resp = requests.get(URL, headers={"User-Agent": USER_AGENT}, timeout=30)
    resp.raise_for_status()
    return resp.content


def run(html: bytes | str, today: date, store_path: Path, out_path: Path, now: str) -> store.MergeStats:
    cells = parse_html(html)
    if not cells:
        raise SanityError("Ingen celler fundet på siden – er markuppen ændret?")

    # Én celle = ét event. Ulæselige celler bliver til ⚠-advarsler på cellens dato.
    events = unique_uids([cell_to_event(c, today) for c in cells])
    warnings = [ev for ev in events if ev.kind == WARNING]
    for ev in events:
        if ev.kind == WARNING:
            log.warning("Ulæselig celle %s: %r", ev.uid, ev.gusmester)
        elif ev.cell != ev.date:
            log.warning("%s: teksten siger %s; bruger datoen fra teksten", ev.uid, ev.date)
    if len(warnings) > MAX_WARNING_RATIO * len(cells):
        raise SanityError(f"{len(warnings)}/{len(cells)} celler kunne ikke læses")

    old = store.load(store_path)
    prev_upcoming = len(store.upcoming(old, today))
    page_upcoming = sum(1 for ev in events if ev.date >= today)
    if prev_upcoming >= MIN_UPCOMING_FOR_RATIO_CHECK and page_upcoming < MIN_UPCOMING_RATIO * prev_upcoming:
        raise SanityError(f"Siden har kun {page_upcoming} kommende events mod {prev_upcoming} ved sidste kørsel")

    new, stats = store.merge(old, events, today, now)
    store_bytes = store.dumps(new).encode("utf-8")
    ics_bytes = ics.build_calendar(new)

    # Alt er beregnet og valideret: skriv først nu.
    store_path.write_bytes(store_bytes)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(ics_bytes)

    log.info("%d events på siden. Ændringer: %s. I alt %d i kalenderen.", len(events), stats.summary, len(new))
    for label, uids in (("Tilføjet", stats.added), ("Ændret", stats.changed), ("Fjernet", stats.removed)):
        for uid in sorted(uids):
            log.info("  %s: %s", label, uid)
    return stats


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--html", type=Path, help="Læs HTML fra fil i stedet for at hente siden")
    p.add_argument("--today", type=date.fromisoformat, help="Dato for 'i dag' (YYYY-MM-DD)")
    p.add_argument("--out", type=Path, default=Path("docs/gus.ics"))
    p.add_argument("--store", type=Path, default=Path("events.json"))
    args = p.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    today = args.today or datetime.now(ics.TZ).date()
    now = datetime.now(timezone.utc).replace(microsecond=0).isoformat()

    try:
        html = args.html.read_bytes() if args.html else fetch()
        stats = run(html, today, args.store, args.out, now)
    except (SanityError, LayoutError) as e:
        log.error("Sanity check fejlede, ingen filer ændret: %s", e)
        return 2
    except Exception:
        log.exception("Fejl, ingen filer ændret")
        return 1

    print(f"SUMMARY {stats.summary}")
    if gh_out := os.environ.get("GITHUB_OUTPUT"):
        with open(gh_out, "a", encoding="utf-8") as f:
            f.write(f"summary={stats.summary}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
