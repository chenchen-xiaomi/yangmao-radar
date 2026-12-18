"""48-hour heat ranking.

Heat counts independent sources, not mentions: each source reporting
the same event adds once. Reports older than 24h count half, and
anything older than 48h drops out of the ranking. This keeps a deal
that five bloggers picked up today above a stale one-post wonder.
"""
from __future__ import annotations

from datetime import datetime, timezone

from .cluster import event_sources, representative
from .models import IntelItem

WINDOW_HOURS = 48
HALF_LIFE_HOURS = 24


def _age_hours(item: IntelItem, now: datetime) -> float | None:
    dt = item.discovered_dt()
    if dt is None:
        return None
    return (now - dt).total_seconds() / 3600


def event_heat(event_items: list[IntelItem], now: datetime | None = None) -> float:
    now = now or datetime.now(timezone.utc)
    # one contribution per independent source, using its freshest report
    freshest: dict[str, float] = {}
    for item in event_items:
        age = _age_hours(item, now)
        if age is None or age > WINDOW_HOURS:
            continue
        key = (item.source or item.link).strip().lower()
        weight = 1.0 if age <= HALF_LIFE_HOURS else 0.5
        freshest[key] = max(freshest.get(key, 0.0), weight)
    if not freshest:
        return 0.0
    rep = representative(event_items)
    quality = 0.6 * rep.value_score + 0.4 * rep.source_score
    return round(sum(freshest.values()) * 30 + quality * 0.5, 1)


def heat_ranking(events: dict[str, list[IntelItem]],
                 now: datetime | None = None, limit: int = 20) -> list[dict]:
    now = now or datetime.now(timezone.utc)
    rows = []
    for event_id, items in events.items():
        heat = event_heat(items, now)
        if heat <= 0:
            continue
        rep = representative(items)
        for i in items:
            i.heat = heat
        rows.append({
            "event_id": event_id,
            "title": rep.title,
            "link": rep.link,
            "category": rep.category,
            "heat": heat,
            "sources": event_sources(items),
            "source_count": len(event_sources(items)),
            "deadline": rep.deadline,
        })
    rows.sort(key=lambda r: -r["heat"])
    return rows[:limit]
