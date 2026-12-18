"""Same-event clustering.

The same deal often arrives from several sources (a blogger, an
aggregator, the official page). Clustering groups those reports into
one event so the feed shows it once, with every source link attached,
and the heat algorithm can count independent sources instead of raw
mentions.
"""
from __future__ import annotations

import hashlib
import re
from collections import defaultdict

from .models import IntelItem, normalize_title

STOPWORDS = {
    "免费", "限免", "活动", "领取", "新用户", "注册", "送", "的", "了",
    "free", "the", "a", "for", "and", "to", "of", "new", "users",
}
TOKEN_RE = re.compile(r"[a-z0-9][a-z0-9._-]{1,}|[\u4e00-\u9fff]{2,}")


def keywords(title: str) -> set[str]:
    words = {w.lower() for w in TOKEN_RE.findall(title or "")}
    return {w for w in words if w not in STOPWORDS and len(w) >= 2}


def _similar(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def cluster(items: list[IntelItem], threshold: float = 0.45) -> dict[str, list[IntelItem]]:
    """Group items into events. Returns {event_id: [items]} and stamps
    item.event_id. Greedy single-link over title keywords; exact
    normalized-title matches always cluster together."""
    events: dict[str, list[IntelItem]] = {}
    reps: list[tuple[str, set[str], str]] = []  # event_id, keywords, norm title
    for item in items:
        kw = keywords(item.title)
        norm = normalize_title(item.title)
        placed = None
        for event_id, rep_kw, rep_norm in reps:
            if norm and norm == rep_norm or _similar(kw, rep_kw) >= threshold:
                placed = event_id
                break
        if placed is None:
            placed = "ev-" + hashlib.sha1(
                (norm or item.fingerprint).encode()).hexdigest()[:10]
            reps.append((placed, kw, norm))
            events[placed] = []
        item.event_id = placed
        events[placed].append(item)
    return events


def event_sources(event_items: list[IntelItem]) -> list[str]:
    """Independent sources reporting one event (deduplicated)."""
    seen, out = set(), []
    for i in event_items:
        key = (i.source or i.link).strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(i.source or i.link)
    return out


def representative(event_items: list[IntelItem]) -> IntelItem:
    """The item shown for an event: highest tier, then best score."""
    tier_rank = {"T1": 0, "T1.5": 1, "T2": 2}
    return sorted(event_items,
                  key=lambda i: (tier_rank.get(i.tier, 3),
                                 -(0.6 * i.value_score + 0.4 * i.source_score)))[0]
