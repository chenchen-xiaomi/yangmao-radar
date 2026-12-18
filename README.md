# 羊毛雷达 · 特特情报站

24 小时全网情报巡查：AI 羊毛、限免软件、热门开源项目与全网热点，限量或即将截止的活动第一时间推送，其余汇总为每晚羊毛日报。

**在线站点：[aitetenews.bbroot.com](https://aitetenews.bbroot.com)**（备用：[chenchen-xiaomi.github.io/yangmao-radar](https://chenchen-xiaomi.github.io/yangmao-radar/)）

## 功能

- **精选流**：双评分（价值/时效 + 信源/核实），按信源等级设入选门槛，官方一手源优先
- **48 小时热度榜**：同一事件多源聚簇，独立信源计数、24 小时后热度减半
- **羊毛日报**：每晚 22:00（Asia/Shanghai）编号条目，价值 + 领取条件 + 风险提醒 + 官方链接
- **信源墙**：X 重点博主、聚合站、社区与开源渠道分级展示
- **大屏可视化**：总量/今日新增/临期倒计时/分类分布一屏看完
- 已领取 / 收藏 / 忽略标记（浏览器本地保存）

## 架构

参考 AIHOT 的情报站设计，做成零服务器版本：纯 Python 标准库管线跑在
GitHub Actions 上，产物为静态站点。详见 [docs/architecture.md](docs/architecture.md)。

```
src/yangmao_radar/
  sources.py    信源注册表与分级（T1 官方 / T1.5 重点博主·精选索引 / T2 聚合·社区）
  ingest.py     免 Key 接口采集（V2EX、GitHub、TG 白嫖频道、HelloGitHub、Hacker News）
  scoring.py    双评分 + 分级入选门槛（60 / 65 / 76）
  cluster.py    同事件聚簇（标题关键词相似度）
  heat.py       48 小时热度（独立信源计数、24h 减半）
  daily.py      羊毛日报生成
  pipeline.py   编排：巡查 / 日报 / 统计
.github/workflows/
  patrol.yml    每 30 分钟巡查并提交数据
  daily.yml     每晚 22:00 CST 生成日报存档
  ci.yml        单元测试
index.html      静态前端（精选/热度榜/日报/信源墙/大屏）
intel.json      情报数据（管线与人工核实通道共同维护）
```

## 本地运行

```bash
PYTHONPATH=src python -m yangmao_radar patrol   # 巡查一轮
PYTHONPATH=src python -m yangmao_radar daily    # 生成今日羊毛日报
PYTHONPATH=src python -m yangmao_radar report   # 精选/热度统计
python -m pytest tests -q
```

## 数据与核实

- 每 30 分钟巡查一轮，线报只是线索，入选条目回官方页核实
- 未核实、需绑卡、地区限制均在条目中标注，不把社区口径写成官方承诺
- 不收录过期、钓鱼、破解、共享号池、漏洞利用类内容

## 部署

纯静态站点，零构建。GitHub Pages / Vercel / Cloudflare Pages 均可直接
导入本仓库部署（Framework 选 Other，无构建命令，根目录输出）。

## 说明

情报仅供参考，领取前请以官方页面为准；限量活动先到先得，过期不候。
