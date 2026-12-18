"""Ingest: pull leads from public, key-free interfaces.

Only interfaces that need no login and no API key live here, so the
GitHub Actions patrol can run unattended. Login-walled sources (X
timelines, aggregator pages that need rendering) are collected by the
operator's agent and merged into the same intel.json; this module is
the always-on floor, not the whole patrol.

Every fetcher fails soft: a dead source returns [] and the run
continues. Leads are unverified by construction and marked as such.
"""
from __future__ import annotations

import json
import urllib.request
from datetime import datetime, timezone

from .models import IntelItem

UA = {"User-Agent": "yangmao-radar/1.0 (+https://aitetenews.bbroot.com)"}


def _get_json(url: str, timeout: int = 20):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", "replace"))


def fetch_v2ex_free() -> list[IntelItem]:
    """V2EX official JSON, free node."""
    try:
        topics = _get_json(
            "https://www.v2ex.com/api/topics/show.json?node_name=free")
    except Exception:
        return []
    items = []
    for t in topics or []:
        created = t.get("created")
        when = (datetime.fromtimestamp(created, timezone.utc)
                .strftime("%Y-%m-%d %H:%M") if created else "")
        items.append(IntelItem(
            title=t.get("title", ""),
            link=t.get("url", ""),
            category="泛羊毛",
            value=(t.get("content") or "")[:200],
            source="V2EX free",
            verify="社区帖，未核实",
            discovered_at=when,
            tier="T2",
        ))
    return items


def fetch_github_trending_repos(language: str = "", since: str = "daily") -> list[IntelItem]:
    """GitHub search API as a trending proxy: most-starred repos created
    in the last 7 days. No token needed at patrol volume."""
    from datetime import timedelta
    since_date = (datetime.now(timezone.utc) - timedelta(days=7)).strftime("%Y-%m-%d")
    q = f"created:>{since_date}" + (f" language:{language}" if language else "")
    url = ("https://api.github.com/search/repositories?q="
           + urllib.parse.quote(q) + "&sort=stars&order=desc&per_page=20")
    try:
        data = _get_json(url)
    except Exception:
        return []
    items = []
    for repo in data.get("items", []):
        items.append(IntelItem(
            title=f"{repo['full_name']}（{repo.get('stargazers_count', 0)} Star）",
            link=repo.get("html_url", ""),
            category="热门开源",
            value=repo.get("description") or "",
            conditions=f"{repo.get('language') or ''} / {repo.get('license', {}).get('spdx_id') if repo.get('license') else 'license 未标注'}",
            source="GitHub",
            verify="GitHub 官方数据",
            discovered_at=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M"),
            tier="T1",
        ))
    return items


FETCHERS = (fetch_v2ex_free, fetch_github_trending_repos)


def fetch_all() -> list[IntelItem]:
    items: list[IntelItem] = []
    for fetch in FETCHERS:
        try:
            items.extend(fetch())
        except Exception:
            continue
    return items


# --- additional public sources (no login, no key) ---

import html as _html
import re as _re
import urllib.parse
import xml.etree.ElementTree as _ET

_DEAL_KEYWORDS = ("免费", "限免", "额度", "白嫖", "送", "优惠码", "esim",
                  "free", "credits", "学生", "试用", "终身")
_SKIP_KEYWORDS = ("代充", "共享账号", "合租", "破解", "盗版", "低价出",
                  "接码", "刷量", "多开", "刷token", "注册机", "代改", "送号", "谷歌号")


def _get_text(url: str, timeout: int = 20) -> str:
    req = urllib.request.Request(url, headers={**UA, "User-Agent": "Mozilla/5.0 yangmao-radar/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", "replace")


def _looks_like_deal(text: str) -> bool:
    low = text.lower()
    if any(k in low for k in _SKIP_KEYWORDS):
        return False
    return any(k in low for k in _DEAL_KEYWORDS)


def fetch_tg_baipiao(limit: int = 20) -> list[IntelItem]:
    """TG 白嫖频道网页版：免登录抓取，关键词过滤后作线索。"""
    try:
        page = _get_text("https://t.me/s/baipiaotg")
    except Exception:
        return []
    blocks = _re.findall(
        r'tgme_widget_message_text[^>]*>(.*?)</div>', page, _re.S)
    items = []
    for block in blocks[-limit:]:
        text = _html.unescape(_re.sub(r"<[^>]+>", " ", block)).strip()
        text = _re.sub(r"\s+", " ", text)
        links0 = _re.findall(r'href="(https?://[^"]+)"', block)
        if len(text) < 30 or not links0 or not _looks_like_deal(text):
            continue
        links = _re.findall(r'href="(https?://[^"]+)"', block)
        items.append(IntelItem(
            title=_re.sub(r"\s*https?://\S+$", "", text)[:80],
            link=links[0] if links else "https://t.me/s/baipiaotg",
            category="泛羊毛",
            value=text[:200],
            source="TG 白嫖频道",
            verify="社区线索，未核实",
            discovered_at=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M"),
            tier="T2",
        ))
    return items


def fetch_hellogithub() -> list[IntelItem]:
    """HelloGitHub 月刊 RSS。"""
    try:
        root = _ET.fromstring(_get_text("https://hellogithub.com/rss"))
    except Exception:
        return []
    items = []
    for node in root.iter("item"):
        title = (node.findtext("title") or "").strip()
        link = (node.findtext("link") or "").strip()
        if not title or not link:
            continue
        items.append(IntelItem(
            title=f"HelloGitHub {title}",
            link=link,
            category="热门开源",
            value=(node.findtext("description") or "")[:200],
            source="HelloGitHub",
            verify="HelloGitHub 官方 RSS",
            discovered_at=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M"),
            tier="T2",
        ))
    return items[:3]


def fetch_hackernews(keywords=("free credits", "free tier AI", "free API")) -> list[IntelItem]:
    """HN Algolia 免 Key 搜索：AI 免费额度与开源热点。"""
    items = []
    for kw in keywords:
        url = ("https://hn.algolia.com/api/v1/search_by_date?query="
               + urllib.parse.quote(kw) + "&tags=story&hitsPerPage=10")
        try:
            data = _get_json(url)
        except Exception:
            continue
        for hit in data.get("hits", []):
            title = hit.get("title") or ""
            link = hit.get("url") or f"https://news.ycombinator.com/item?id={hit.get('objectID')}"
            if not title or (hit.get("points") or 0) < 30:
                continue
            created = hit.get("created_at", "")[:16].replace("T", " ")
            items.append(IntelItem(
                title=title,
                link=link,
                category="全网热点",
                value=f"HN {hit.get('points')} points / {hit.get('num_comments')} comments",
                source="Hacker News",
                verify="HN 公开数据，未核实",
                discovered_at=created,
                tier="T2",
            ))
    return items


FETCHERS = FETCHERS + (fetch_tg_baipiao, fetch_hellogithub, fetch_hackernews)


def _parse_feed_date(text: str):
    from email.utils import parsedate_to_datetime
    text = (text or "").strip()
    if not text:
        return None
    try:
        return parsedate_to_datetime(text)
    except Exception:
        pass
    for fmt in ("%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%dT%H:%M:%SZ", "%Y-%m-%d"):
        try:
            return datetime.strptime(text[:25], fmt).replace(tzinfo=timezone.utc)
        except ValueError:
            continue
    return None


def fetch_rss_feeds(per_feed: int = 3, max_age_hours: int = 72) -> list[IntelItem]:
    """AIHOT 示范的 18 个 RSS 信源：官方 T1 / 媒体个人 T2，全网热点层。
    只取每源最新几条且 72 小时内的，避免历史文章灌爆数据。"""
    from .sources import RSS_FEEDS
    now = datetime.now(timezone.utc)
    items = []
    for name, url, tier in RSS_FEEDS:
        try:
            root = _ET.fromstring(_get_text(url))
        except Exception:
            continue
        entries = list(root.iter("item")) or list(
            root.iter("{http://www.w3.org/2005/Atom}entry"))
        count = 0
        for node in entries:
            if count >= per_feed:
                break
            def text_of(*tags):
                for tag in tags:
                    el = node.find(tag)
                    if el is not None and (el.text or "").strip():
                        return el.text.strip()
                return ""
            title = text_of("title", "{http://www.w3.org/2005/Atom}title")
            link = text_of("link")
            if not link:
                el = node.find("{http://www.w3.org/2005/Atom}link")
                link = el.get("href", "") if el is not None else ""
            when = _parse_feed_date(text_of(
                "pubDate", "{http://www.w3.org/2005/Atom}published",
                "{http://www.w3.org/2005/Atom}updated"))
            if when is not None:
                if when.tzinfo is None:
                    when = when.replace(tzinfo=timezone.utc)
                if (now - when).total_seconds() > max_age_hours * 3600:
                    continue
            if not title or not link:
                continue
            items.append(IntelItem(
                title=title,
                link=link,
                category="全网热点",
                value=text_of("description",
                              "{http://www.w3.org/2005/Atom}summary")[:200],
                source=name,
                verify="官方 RSS" if tier == "T1" else "媒体 RSS，未核实",
                discovered_at=(when.strftime("%Y-%m-%d %H:%M") if when
                               else now.strftime("%Y-%m-%d %H:%M")),
                tier=tier,
            ))
            count += 1
    return items


FETCHERS = FETCHERS + (fetch_rss_feeds,)
