# HotBoard Builder v1.0 归档

本目录存放由「全网热点榜单每日采集」定时任务产出的 v1.0 版本榜单，按 `v1/YYYY-MM-DD/` 归档，每个日期包含两份文件：

- `hotboard-YYYY-MM-DD.html` —— 单文件自包含榜单页（零外部依赖，五段式布局，支持分类筛选、实时搜索、主题切换、导出 JSON）
- `hotboard-YYYY-MM-DD.json` —— 契约数据（meta / summary / cross_platform_highlights / platform_boards / methodology_notes）

## 与仓库根目录的关系

仓库根目录的 `hotboard-*.json|html`、`index.html` 与月度榜单由 v2.4 流水线生成，受 `.github/workflows/validate.yml` + `ci-validate.py` 门禁约束（9 平台、七段契约、历史索引等）。v1.0 产物结构与 v2.4 不同，因此独立归档在 `v1/` 下，不参与根目录门禁校验，也不覆盖任何 v2.4 文件。

## 数据口径

- 平台：微博、抖音、知乎、B站、百度、今日头条、X
- 来源：优先 L1 官方公开热榜，不可用时降级到 L2 第三方聚合源（resou.vip、chabang.com、tunbang.com、NoobClaw、momoyu.cc、hot.sapi.run、巨量算数、Twittrend），全部不可用则标记 `unavailable`
- 保留各平台原始热度字段，禁止跨平台热度相加；缺失热度标注「热度未公开」
- 各卡片的 `snapshot_time` 为真实抓取/存档时刻，跨日快照会在卡片说明与 `methodology_notes` 中显式标注

## 归档清单

- 2026-12-01 —— 7 平台可用（全 partial），13 条跨平台聚类；抖音/百度/B站为 11-30 16:18 跨日存档，X 页面未刷新
