"""Pipeline orchestration.

    python -m yangmao_radar.pipeline patrol   # ingest + merge + publish
    python -m yangmao_radar.pipeline daily    # write today's 羊毛日报
    python -m yangmao_radar.pipeline report   # print selection/heat stats

State lives in intel.json (published, flat schema) plus
data/state.json (seen fingerprints, last run). The operator's agent
merges its own verified finds into intel.json between runs; the
pipeline never deletes existing items, it only adds and re-scores.
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .cluster import cluster
from .daily import CST, generate_daily
from .heat import heat_ranking
from .ingest import fetch_all
from .models import IntelItem
from .scoring import score_all

ROOT = Path(__file__).resolve().parents[2]
INTEL_JSON = ROOT / "intel.json"
STATE_JSON = ROOT / "data" / "state.json"
DAILY_DIR = ROOT / "data" / "daily"


def load_items() -> list[IntelItem]:
    if not INTEL_JSON.exists():
        return []
    rows = json.loads(INTEL_JSON.read_text(encoding="utf-8"))
    return [IntelItem.from_public(r) for r in rows]


def save_items(items: list[IntelItem]) -> None:
    items.sort(key=lambda i: i.discovered_at, reverse=True)
    INTEL_JSON.write_text(
        json.dumps([i.to_public() for i in items], ensure_ascii=False),
        encoding="utf-8")


def load_state() -> dict:
    if STATE_JSON.exists():
        return json.loads(STATE_JSON.read_text(encoding="utf-8"))
    return {"seen": [], "last_patrol_at": ""}


def save_state(state: dict) -> None:
    STATE_JSON.parent.mkdir(parents=True, exist_ok=True)
    STATE_JSON.write_text(json.dumps(state, ensure_ascii=False, indent=1),
                          encoding="utf-8")


def dedupe(existing: list[IntelItem], incoming: list[IntelItem]) -> list[IntelItem]:
    known = {i.fingerprint for i in existing}
    fresh = []
    for item in incoming:
        if item.fingerprint not in known and item.title:
            known.add(item.fingerprint)
            fresh.append(item)
    return fresh


def run_patrol(fetch: bool = True) -> dict:
    items = load_items()
    incoming = fetch_all() if fetch else []
    fresh = dedupe(items, incoming)
    items.extend(fresh)
    score_all(items)
    events = cluster(items)
    ranking = heat_ranking(events)
    save_items(items)
    state = load_state()
    state["seen"] = sorted({i.fingerprint for i in items})
    state["last_patrol_at"] = datetime.now(CST).strftime("%Y-%m-%d %H:%M")
    save_state(state)
    return {
        "total": len(items),
        "new": len(fresh),
        "selected": sum(1 for i in items if i.selected),
        "events": len(events),
        "top_heat": ranking[:5],
    }


def run_daily() -> Path:
    items = score_all(load_items())
    text = generate_daily(items)
    DAILY_DIR.mkdir(parents=True, exist_ok=True)
    path = DAILY_DIR / f"{datetime.now(CST).strftime('%Y-%m-%d')}.md"
    path.write_text(text, encoding="utf-8")
    return path


def main(argv: list[str] | None = None) -> int:
    argv = argv or sys.argv[1:]
    command = argv[0] if argv else "patrol"
    if command == "patrol":
        result = run_patrol()
        print(f"patrol: total={result['total']} new={result['new']} "
              f"selected={result['selected']} events={result['events']}")
        for row in result["top_heat"]:
            print(f"  heat {row['heat']:.0f} x{row['source_count']} {row['title']}")
    elif command == "daily":
        print(f"daily written: {run_daily()}")
    elif command == "report":
        items = score_all(load_items())
        events = cluster(items)
        by_cat: dict[str, int] = {}
        for i in items:
            by_cat[i.category] = by_cat.get(i.category, 0) + 1
        print(json.dumps({
            "total": len(items),
            "by_category": by_cat,
            "selected": sum(1 for i in items if i.selected),
            "events": len(events),
            "heat_top10": heat_ranking(events, limit=10),
        }, ensure_ascii=False, indent=1))
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
