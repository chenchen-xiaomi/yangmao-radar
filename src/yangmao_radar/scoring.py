"""Dual scoring and tiered selection (AIHOT-style).

Every item gets two independent scores:

- value_score: how much it is worth to a reader (quota size, free
  duration, urgency of the deadline, no-card friendliness).
- source_score: how much we trust it (tier, verification status,
  official link present).

Selection requires the combined score to clear the threshold of the
item's tier: T1 official 60, T1.5 curated/key bloggers 65,
T2 aggregators/community 76. Lower-trust leads must be worth more.
"""
from __future__ import annotations

import re
from datetime import datetime, timezone

from .models import IntelItem, TIER_THRESHOLDS
from .sources import tier_for

MONEY_RE = re.compile(r"\$\s?([\d,]+(?:\.\d+)?)")
TOKEN_RE = re.compile(r"([\d.]+)\s*(亿|千万|百万|万|b|m|k)?\s*(token|tokens|额度|积分|credits?)", re.I)
FREE_MONTHS_RE = re.compile(r"免费\s*(\d+)\s*(个月|月|年)")
NO_CARD_HINTS = ("免绑卡", "无需绑卡", "no card", "免卡")
CARD_HINTS = ("需绑卡", "绑卡", "信用卡", "card required")
RISK_HINTS = ("未核实", "到账未", "社区口径", "官方未公布", "反代", "共享池")


def _money_value(text: str) -> float:
    best = 0.0
    for m in MONEY_RE.finditer(text):
        try:
            best = max(best, float(m.group(1).replace(",", "")))
        except ValueError:
            pass
    return best


def _token_value(text: str) -> float:
    mult = {"亿": 1e8, "千万": 1e7, "百万": 1e6, "万": 1e4,
            "b": 1e9, "m": 1e6, "k": 1e3, None: 1}
    best = 0.0
    for m in TOKEN_RE.finditer(text):
        try:
            best = max(best, float(m.group(1)) * mult.get(
                (m.group(2) or "").lower() or None, 1))
        except ValueError:
            pass
    return best


def value_score(item: IntelItem, now: datetime | None = None) -> float:
    text = f"{item.title} {item.value} {item.conditions}"
    score = 30.0
    money = _money_value(text)
    if money >= 500:
        score += 30
    elif money >= 100:
        score += 24
    elif money >= 20:
        score += 16
    elif money > 0:
        score += 8
    tokens = _token_value(text)
    if tokens >= 1e8:
        score += 24
    elif tokens >= 1e7:
        score += 18
    elif tokens >= 1e6:
        score += 12
    elif tokens > 0:
        score += 6
    m = FREE_MONTHS_RE.search(text)
    if m:
        months = int(m.group(1)) * (12 if m.group(2) == "年" else 1)
        score += min(20, months * 3)
    if any(h in text for h in NO_CARD_HINTS):
        score += 8
    if any(h in text for h in CARD_HINTS):
        score -= 6
    # urgency: a deadline inside 24h is worth surfacing now
    deadline = _parse_deadline(item.deadline)
    if deadline and now:
        hours = (deadline - now).total_seconds() / 3600
        if 0 <= hours <= 24:
            score += 12
        elif 24 < hours <= 72:
            score += 6
        elif hours < 0:
            score -= 40  # expired
    return max(0.0, min(100.0, score))


def source_score(item: IntelItem) -> float:
    base = {"T1": 85.0, "T1.5": 72.0, "T2": 55.0}[item.tier]
    verify = item.verify or ""
    if "官方" in verify and "未" not in verify:
        base += 10
    if any(h in f"{verify} {item.conditions}" for h in RISK_HINTS):
        base -= 12
    if item.link.startswith("https://"):
        base += 5
    return max(0.0, min(100.0, base))


def _parse_deadline(text: str) -> datetime | None:
    if not text:
        return None
    for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.strptime(text.strip()[:16], fmt).replace(
                tzinfo=timezone.utc)
        except ValueError:
            continue
    m = re.search(r"(\d{4}-\d{2}-\d{2})", text)
    if m:
        try:
            return datetime.strptime(m.group(1), "%Y-%m-%d").replace(
                tzinfo=timezone.utc)
        except ValueError:
            return None
    return None


def score_item(item: IntelItem, now: datetime | None = None) -> IntelItem:
    now = now or datetime.now(timezone.utc)
    item.tier = tier_for(item.link, item.source)
    item.value_score = round(value_score(item, now), 1)
    item.source_score = round(source_score(item), 1)
    combined = 0.6 * item.value_score + 0.4 * item.source_score
    threshold = TIER_THRESHOLDS[item.tier]
    item.selected = combined >= threshold
    item.selection_reason = (
        f"{item.tier} 门槛 {threshold}，综合 {combined:.0f}"
        f"（价值 {item.value_score:.0f} / 信源 {item.source_score:.0f}）"
        + ("，入选" if item.selected else "，未入选"))
    return item


def score_all(items: list[IntelItem], now: datetime | None = None) -> list[IntelItem]:
    return [score_item(i, now) for i in items]
