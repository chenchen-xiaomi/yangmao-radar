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
