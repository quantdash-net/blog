# QuantDash 博客

<!-- profile-summary: 阅读行情接口选型、数据质量与回测案例 -->
<!-- 项目功能变更时，同步核对并更新上方的主页简介。 -->

Astro 静态站点。`npm ci && npm run dev` 本地预览；`npm run build` 输出到 `dist/`。

发布前运行 `npm run build && npm test`，核对已发布文章的静态路径、站点地图和量研台体验入口。新增已发布文章后，将路径名追加到 `scripts/published-posts.txt`。

用 Python 3.10 以上版本运行 `python3 -IB scripts/check-examples.py`。脚本解析全部 Python 代码块，在本地执行选定的离线示例和数值断言，SQLite 只用内存库。新增或调整代码块时同步核对 `SAMPLES` 中的序号。真实取数和权限需要另外验证。
