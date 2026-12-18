import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from yangmao_radar.cluster import cluster, event_sources
from yangmao_radar.daily import generate_daily
from yangmao_radar.heat import event_heat
from yangmao_radar.models import IntelItem
from yangmao_radar.pipeline import dedupe
from yangmao_radar.scoring import score_item
from yangmao_radar.sources import tier_for

NOW = datetime(2026, 12, 18, 12, 0, tzinfo=timezone.utc)


def item(**kw):
    base = dict(title="某服务送 $100 额度", link="https://example.com/deal",
                discovered_at="2026-12-18 10:00", verify="官方页核实")
    base.update(kw)
    return IntelItem(**base)


def test_tier_classification():
    assert tier_for("https://openai.com/blog/x") == "T1"
    assert tier_for("https://offmedian.com/perks") == "T1.5"
    assert tier_for("https://x.com/fanfankp/status/1") == "T1.5"
    assert tier_for("https://some-aggregator.example/post") == "T2"


def test_official_big_deal_selected():
    i = score_item(item(link="https://openai.com/promo",
                        value="$500 额度，免绑卡"), NOW)
    assert i.tier == "T1" and i.selected


def test_expired_item_penalized():
    i = score_item(item(deadline="2026-12-10"), NOW)
    assert not i.selected


def test_clustering_same_event():
    a = item(title="Sakana Code 上线送 $10 额度", source="X @fanfankp")
    b = item(title="Sakana Code 送 $10 额度，前5000名",
             link="https://sakana.ai/release", source="官方")
    c = item(title="完全无关的另一条", link="https://other.example/x")
    events = cluster([a, b, c])
    assert a.event_id == b.event_id != c.event_id
    assert len(event_sources(events[a.event_id])) == 2


def test_heat_counts_sources_and_decays():
    fresh = [item(source="A"), item(source="B", link="https://e.com/2")]
    old = [item(source="A", discovered_at="2026-12-17 06:00"),
           item(source="B", link="https://e.com/2",
                discovered_at="2026-12-17 06:00")]
    assert event_heat(fresh, NOW) > event_heat(old, NOW) > 0
    stale = [item(discovered_at="2026-12-10 10:00")]
    assert event_heat(stale, NOW) == 0


def test_dedupe_by_link():
    existing = [item()]
    incoming = [item(title="换了个标题的同一条"),
                item(title="新条目", link="https://example.com/new")]
    fresh = dedupe(existing, incoming)
    assert len(fresh) == 1 and fresh[0].title == "新条目"


def test_daily_format():
    i = score_item(item(link="https://openai.com/promo",
                        value="$100 额度", conditions="注册领取，免绑卡",
                        deadline="2026-12-18 23:59"), NOW)
    text = generate_daily([i], datetime(2026, 12, 18, tzinfo=timezone.utc))
    assert "羊毛日报 12月18日" in text
    assert "https://openai.com/promo" in text
