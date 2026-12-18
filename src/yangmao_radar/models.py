"""Core data model for 羊毛雷达 (Yangmao Radar).

An IntelItem is one collected lead: a deal, a limited-time free offer,
an open-source project, or a hotspot. Items flow through the pipeline:

    ingest -> normalize -> dedupe -> score -> cluster -> heat -> publish

The published intel.json keeps the flat schema the static frontend reads,
while the pipeline keeps richer fields internally.
"""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone

CATEGORIES = ("AI羊毛", "限免软件", "热门开源", "全网热点", "泛羊毛")

# Source tiers, mirroring the AIHOT-style selection design:
#   T1   official / first-hand pages
#   T1.5 key bloggers and curated deal indexes (OffMedian, Perq)
#   T2   aggregators and community posts
TIER_THRESHOLDS = {"T1": 60, "T1.5": 65, "T2": 76}


@dataclass
class IntelItem:
    title: str
    link: str
    category: str = "AI羊毛"
    value: str = ""
    deadline: str = ""
    conditions: str = ""
    source: str = ""
    verify: str = "未核实"
    discovered_at: str = ""
    tier: str = "T2"
    # scoring (filled by scoring.py)
    value_score: float = 0.0
    source_score: float = 0.0
    selected: bool = False
    selection_reason: str = ""
    # clustering / heat (filled by cluster.py / heat.py)
    event_id: str = ""
    heat: float = 0.0
    tags: list = field(default_factory=list)

    @property
    def fingerprint(self) -> str:
        """Stable identity for dedupe: normalized link, else title hash."""
        link = normalize_url(self.link)
        if link:
            return hashlib.sha1(link.encode()).hexdigest()[:16]
        return hashlib.sha1(normalize_title(self.title).encode()).hexdigest()[:16]

    def discovered_dt(self) -> datetime | None:
        for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
            try:
                return datetime.strptime(self.discovered_at.strip(), fmt).replace(
                    tzinfo=timezone.utc)
            except (ValueError, AttributeError):
                continue
        return None

    def to_public(self) -> dict:
        """Flat schema consumed by index.html / intel.json."""
        return {
            "time": self.discovered_at,
            "cat": self.category,
            "title": self.title,
            "value": self.value,
            "deadline": self.deadline,
            "cond": self.conditions,
            "source": self.source,
            "link": self.link,
            "verify": self.verify,
        }

    @classmethod
    def from_public(cls, row: dict) -> "IntelItem":
        return cls(
            title=row.get("title", ""),
            link=row.get("link", ""),
            category=row.get("cat", "AI羊毛"),
            value=row.get("value", ""),
            deadline=row.get("deadline", ""),
            conditions=row.get("cond", ""),
            source=row.get("source", ""),
            verify=row.get("verify", "未核实"),
            discovered_at=row.get("time", ""),
        )

    def to_dict(self) -> dict:
        return asdict(self)


def normalize_url(url: str) -> str:
    url = (url or "").strip()
    if not url:
        return ""
    url = re.sub(r"[?#](utm_[^&]*|ref=[^&]*|invite=[^&]*)(&|$)", "", url)
    return url.rstrip("/").lower()


def normalize_title(title: str) -> str:
    return re.sub(r"[\s\W_]+", "", (title or "").lower())
