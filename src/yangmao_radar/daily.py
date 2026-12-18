"""羊毛日报 generation.

Format fixed by the owner: numbered entries, 2-3 lines each, every
entry carries value + claim conditions + risk reminder + official
link. Urgent deadlines first, then selected deals, open source, and
hotspots. Unverified items say so in the entry, never silently.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from .models import IntelItem

CST = timezone(timedelta(hours=8))


def _entry(n: int, item: IntelItem) -> str:
    lines = [f"{n}. **{item.title}**"]
    detail = "；".join(x for x in (item.value, item.conditions) if x)
    if detail:
        lines.append(f"   {detail}")
    risk_bits = []
    if item.deadline:
        risk_bits.append(f"截止 {item.deadline}")
    if item.verify and "未" in item.verify:
        risk_bits.append(item.verify)
    if "绑卡" in item.conditions:
        risk_bits.append("需绑卡，记得关自动续费")
    if risk_bits:
        lines.append("   ⚠️ " + "；".join(risk_bits))
    if item.link:
        lines.append(f"   {item.link}")
    return "\n".join(lines)


def _section(title: str, items: list[IntelItem], start: int) -> tuple[str, int]:
    if not items:
        return "", start
    out = [f"\n## {title}\n"]
    for item in items:
        out.append(_entry(start, item))
        start += 1
    return "\n".join(out), start


def generate_daily(items: list[IntelItem], date: datetime | None = None) -> str:
    date = date or datetime.now(CST)
    today = date.strftime("%Y-%m-%d")
    todays = [i for i in items if i.discovered_at.startswith(today)]
    selected = [i for i in todays if i.selected] or todays

    urgent = [i for i in selected if i.deadline and i.deadline[:10] <= today]
    deals = [i for i in selected if i.category in ("AI羊毛", "泛羊毛")
             and i not in urgent]
    software = [i for i in selected if i.category == "限免软件"]
    opensource = [i for i in selected if i.category == "热门开源"]
    hotspots = [i for i in selected if i.category == "全网热点"]

    parts = [f"# 羊毛日报 {date.month}月{date.day}日",
             f"\n今日收录 {len(todays)} 条，精选 {len(selected)} 条。"
             "领取前以官方页面为准，限量先到先得。"]
    n = 1
    for title, group in (("⏰ 今日截止，先抢这些", urgent),
                         ("🐑 AI 羊毛与泛羊毛", deals[:12]),
                         ("🎁 限免软件", software[:6]),
                         ("⭐ 热门开源", opensource[:6]),
                         ("🔥 全网热点", hotspots[:5])):
        text, n = _section(title, group, n)
        if text:
            parts.append(text)
    parts.append("\n---\n羊毛雷达 · 特特情报站 https://aitetenews.bbroot.com")
    return "\n".join(parts) + "\n"
