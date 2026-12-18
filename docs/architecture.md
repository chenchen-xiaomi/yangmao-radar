# 架构说明

羊毛雷达参考 AIHOT 的情报站设计（多源采集 → 预筛评分 → 分级入选 →
同事件聚簇 → 48 小时热度 → 日报生成），但做成零服务器版本：
管线是纯 Python 标准库，跑在 GitHub Actions 上，产物是静态站点，
GitHub Pages / Vercel / Cloudflare Pages 直接托管。

## 管线

```
ingest ──► dedupe ──► scoring ──► cluster ──► heat ──► publish
免Key接口    指纹去重    双评分+分级门槛  同事件聚簇   48h热度   intel.json
                                                          │
daily ◄── 精选条目                              index.html 静态前端
羊毛日报                                           精选/热度榜/日报/信源墙/大屏
```

| 模块 | 职责 |
|---|---|
| `sources.py` | 信源注册表与分级：T1 官方 / T1.5 重点博主与精选索引 / T2 聚合站与社区 |
| `ingest.py` | 免 Key 接口采集（V2EX 官方 JSON、GitHub 搜索、TG 白嫖频道、HelloGitHub RSS、HN Algolia），单源失败不影响整轮 |
| `scoring.py` | 双评分：价值分（额度/时长/临期/免绑卡）+ 信源分（等级/核实状态），分级门槛 T1=60、T1.5=65、T2=76 |
| `cluster.py` | 同事件聚簇：标题关键词 Jaccard 相似度，同一羊毛多源报道合并为一个事件 |
| `heat.py` | 48 小时热度：独立信源计数，24 小时后权重减半，48 小时外退出榜单 |
| `daily.py` | 羊毛日报：编号条目，价值 + 领取条件 + 风险提醒 + 官方链接 |
| `pipeline.py` | 编排与状态：intel.json 发布、data/state.json 去重状态、日报存档 |

## 两条数据通道

1. **自动通道**：GitHub Actions 每 30 分钟跑 `patrol`，每晚 22:00（CST）
   跑 `daily`。只用免登录、免 Key 的公开接口。
2. **人工核实通道**：需要登录的信源（X 博主时间线、聚合站页面）由
   运营者的情报特工巡查核实后合并进 `intel.json`。管线只增不删，
   两条通道的数据用同一套评分/聚簇/热度处理。

## 核实原则

- 线报只是线索，入选条目回官方页核实；未核实、需绑卡、地区限制
  必须在条目中标注，不把社区口径写成官方承诺。
- 不收录过期、钓鱼、破解、共享号池、漏洞利用类内容。

## 本地运行

```bash
PYTHONPATH=src python -m yangmao_radar patrol   # 巡查一轮
PYTHONPATH=src python -m yangmao_radar daily    # 生成今日日报
PYTHONPATH=src python -m yangmao_radar report   # 精选/热度统计
python -m pytest tests -q
```
