# 人类图公开页面与搜索配置

## 公开入口

| 地址 | 用户要做什么 | 页面内容 |
| --- | --- | --- |
| [首页](https://humandesign.guichu.chat/) | 在线排盘，生成中文解读 | 出生信息表单、入门指南链接、WebApplication 结构化数据 |
| [第一次看人类图](https://humandesign.guichu.chat/guide/) | 核对出生时刻，看懂图上的颜色、数字和连线 | 静态文章、一次具体邀约中的策略和决策方式、Article 结构化数据 |

两页使用不同的标题和描述，互相提供普通链接。关闭 JavaScript 后仍可从首页读到排盘说明并打开完整文章。分享预览使用通用的九中心图案，避免任何真实排盘、姓名、问答或账号信息出现在图片和元数据里。

GitHub 仓库名为 `human-design-llm`。仓库简介建议同时写清“人类图排盘与中文解读”和 “Human Design chart calculator”，并说明自部署、Python API、React 和 Agent Skills。可按用途选择 `human-design`、`bodygraph`、`chart-calculator`、`python`、`self-hosted` 等主题。README 的首屏提供在线版、安装说明和验证范围，让读者能直接选择入口。

## 自部署

在仓库根目录执行以下命令。把示例域名换成该部署的公开地址，使用根域或子域，不要附带路径、查询参数、账号或令牌。

```sh
cd web
npm ci
node --test scripts/seo.test.mjs
VITE_SITE_URL=https://charts.example.org npm run build
```

在 `web/.env.production.local` 中设置同名变量也可以。每次更改公开域名后需重新构建，发布整个 `web/dist/`。如果不设置该值，网页继续可用，构建会省略绝对规范地址、分享链接与站点地图，避免将自部署站的流量指向别人的域名。

- 将 `/` 和 `/guide/` 分别映射到各自目录的 `index.html`。保留 `/api/` 代理和本地静态文件。两个页面以外的未知路径应返回 404，避免把错误网址识别为首页副本。
- 配置域名后，构建会生成仅含这两条完整网址的 `sitemap.xml`，并在 `robots.txt` 中指明地图位置。站点地图使用绝对地址，符合 [Google 站点地图说明](https://developers.google.com/search/docs/crawling-indexing/sitemaps/build-sitemap)。
- 首页和文章的规范网址、[Open Graph 分享预览](https://ogp.me/)及结构化数据都来自同一次构建。预览图为 `/share.png`，尺寸 1200 × 630。不要用浏览器当前地址生成分享参数。
- 个人报告、咨询、账号、图表文件与 API 不进入公开页面清单。个人数据由服务端验证访问权限。应用的 `/api/` 响应使用 `Cache-Control: private, no-store` 与 `X-Robots-Tag: noindex, nofollow, noarchive`，独立代理的账号服务也应设置这些响应头。搜索引擎需能读取响应头才能处理索引指令，详见 [Google 的 noindex 说明](https://developers.google.com/search/docs/crawling-indexing/block-indexing)。

发布后检查两个页面各自的标题、规范网址和 JSON-LD，核对 `/robots.txt`、`/sitemap.xml`、`/share.png` 的响应正文和内容类型。只看 HTTP 200 可能漏掉误返回首页的代理错误。站点地图可供搜索引擎发现页面，实际收录、排名和点击率需另行观察。

## 同类产品观察

本轮对照的是官方公开表单、产品说明和帮助页。没有提交真实用户资料，也没有据此推算心理特征的预测准确率。

| 参考产品 | 公开页面可验证的体验 | 本版采用的做法 |
| --- | --- | --- |
| [Jovian Archive](https://jovianarchive.com/pages/get-your-human-design-chart) | 同页说明为什么要准确出生时间，并建议从类型、策略和内在权威入手。 | 指南用一次活动邀约，区分对提议的兴趣和对具体工作量的承诺。 |
| [myBodyGraph 的城市说明](https://help.mybodygraph.com/en/articles/12301992-i-can-t-find-a-city-in-your-drop-down-list)与[出生时间可靠性说明](https://help.mybodygraph.com/en/articles/12674305-what-personalized-insights-does-mybodygraph-offer) | 说明城市用于确定时区，并提供出生时刻前后的变化检查。 | 指南先解释当地时间、时区、夏令时，再讲如何核对两个网站的差异，提醒读者保留时间不确定性。 |
| [Genetic Matrix](https://www.geneticmatrix.com/free-foundation-chart/) | 表单列出 UTC 出生时刻，产品说明介绍出生时间范围视图。 | 提醒读者先核对两个网站是否在计算同一时刻，避免以某一项相同推断整张图都稳定。 |

图中术语对照 [Jovian Archive 词典](https://jovianarchive.com/pages/human-design-dictionary) 和[人生角色说明](https://jovianarchive.com/blogs/chart-interpretations-components/understanding-your-human-design-profile)。排盘计算的可复核性和一段解读是否贴近个人经历需要分开评估。
