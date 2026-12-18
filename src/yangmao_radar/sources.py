"""Source registry: every feed the patrol watches, with its tier.

Tiers drive the selection thresholds in scoring.py. Official pages are
T1, key bloggers and curated indexes are T1.5, aggregators and community
posts are T2. A lead from a lower tier must score higher to be selected,
and every selected item is expected to be re-checked at its official
page before it is pushed to readers.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Source:
    name: str
    url: str
    tier: str
    kind: str  # api | rss | web | x | community
    note: str = ""


SOURCES: tuple[Source, ...] = (
    # --- curated indexes (T1.5) ---
    Source("OffMedian Perks", "https://offmedian.com/perks", "T1.5", "web",
           "313+ deals with Confirmed/Expired status, mostly sourced from X"),
    Source("Perq", "https://perq.sh/", "T1.5", "web",
           "curated AI perks index"),
    # --- aggregators (T2) ---
    Source("赛博鸡蛋", "https://saibodan.com/", "T2", "web"),
    Source("AI羊毛站", "https://aiyangmaozhan.com/", "T2", "web"),
    Source("羊毛铺", "https://deals.wooltools.tech", "T2", "web"),
    Source("that.promo", "https://that.promo/for-ai?sort=added", "T2", "web"),
    # --- key-free lead interfaces (T2, leads only) ---
    Source("V2EX free 节点", "https://www.v2ex.com/api/topics/show.json?node_name=free",
           "T2", "api", "official V2EX JSON"),
    Source("线报酷", "http://new.xianbao.fun/agent.html", "T2", "api"),
    Source("羊毛雷达线报", "http://icb.qd.je/subscribe.php", "T2", "rss"),
    Source("TG 白嫖频道", "https://t.me/s/baipiaotg", "T2", "web"),
    # --- community / open source (T2) ---
    Source("LINUX DO 福利羊毛", "https://linux.do/c/welfare/36?order=created", "T2", "community"),
    Source("HelloGitHub", "https://hellogithub.com", "T2", "web"),
    Source("agents-radar", "https://github.com/duanyytop/agents-radar", "T2", "web"),
    Source("GitHub Trending", "https://github.com/trending", "T2", "web"),
)

# X bloggers watched read-only. S tier is checked every patrol round,
# A/B tiers rotate. Nobody is followed without the owner's say-so.
X_BLOGGERS = {
    "S": ("thsottiaux", "fanfankp", "jackluos3lpo", "YuweiYu279"),
    "A": ("yedabinbinah", "wuyi_ai", "jun_song", "xiedadasz", "Su6689",
          "ymtuanlive", "vago2027", "BeartwoHome", "fgnb_666"),
    "B": ("HeLi8866", "Lyelac_", "Huang1ZZ", "oran_ge", "AIDealsDaily"),
}

OFFICIAL_HINTS = (
    "openai.com", "anthropic.com", "google.com", "microsoft.com",
    "github.com", "huggingface.co", "vercel.com", "cloudflare.com",
    "nvidia.com", "meta.com", "amazon.com", "apple.com",
)
CURATED_HINTS = ("offmedian.com", "perq.sh")
KEY_BLOGGERS = tuple(h.lower() for tier in ("S", "A") for h in X_BLOGGERS[tier])


def tier_for(link: str, source: str = "") -> str:
    """Classify an item's tier from its link/source text."""
    text = f"{link} {source}".lower()
    if any(h in text for h in CURATED_HINTS):
        return "T1.5"
    if any(f"@{h}" in text or f"x.com/{h}" in text for h in KEY_BLOGGERS):
        return "T1.5"
    if any(h in text for h in OFFICIAL_HINTS):
        return "T1"
    return "T2"

# AIHOT 开源版示范信源（18 个海外 AI 资讯 RSS），作为全网热点层接入。
# AIHOT 线上真实信源名单未开源；此处为其仓库 industry/sources.json 的示范清单。
RSS_FEEDS = (
    ("OpenAI News", "https://openai.com/news/rss.xml", "T1"),
    ("Google DeepMind", "https://deepmind.google/blog/rss.xml", "T1"),
    ("Google Research", "https://research.google/blog/rss/", "T1"),
    ("Hugging Face Blog", "https://huggingface.co/blog/feed.xml", "T1"),
    ("Microsoft Research", "https://www.microsoft.com/en-us/research/feed/", "T1"),
    ("NVIDIA Blog", "https://blogs.nvidia.com/feed/", "T1"),
    ("AWS Machine Learning Blog", "https://aws.amazon.com/blogs/machine-learning/feed/", "T1"),
    ("GitHub Blog AI & ML", "https://github.blog/ai-and-ml/feed/", "T1"),
    ("Mistral AI", "https://mistral.ai/news/rss", "T1"),
    ("Berkeley AI Research", "https://bair.berkeley.edu/blog/feed.xml", "T1"),
    ("The Verge AI", "https://www.theverge.com/rss/ai-artificial-intelligence/index.xml", "T2"),
    ("TechCrunch AI", "https://techcrunch.com/category/artificial-intelligence/feed/", "T2"),
    ("Ars Technica AI", "https://arstechnica.com/ai/feed/", "T2"),
    ("MIT Technology Review AI", "https://www.technologyreview.com/topic/artificial-intelligence/feed", "T2"),
    ("The Decoder", "https://the-decoder.com/feed/", "T2"),
    ("Simon Willison", "https://simonwillison.net/atom/everything/", "T2"),
    ("Import AI", "https://importai.substack.com/feed", "T2"),
    ("Latent Space", "https://www.latent.space/feed", "T2"),
)
