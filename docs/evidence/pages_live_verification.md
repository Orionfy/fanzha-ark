# GitHub Pages 线上站点验收（B1 前端接入公网后端）

- 执行时间：2026-12-06T12:30:06+08:00
- 线上站点：https://orionfy.github.io/fanzha-ark
- 默认后端：https://searches-alleged-stay-zshops.trycloudflare.com（来自线上 api-config.js，未使用 ?api= 覆盖）
- 检查项：25 项，通过 25 项，失败 0 项

| 检查项 | 结果 | 证据 |
| --- | --- | --- |
| 线上 api-config.js 可访问且声明公网后端 | ✅ 通过 | DEPLOYED_API_BASE=https://searches-alleged-stay-zshops.trycloudflare.com |
| 闯关剧场：页面加载后 API base 为公网默认地址 | ✅ 通过 | config={'baseUrl': 'https://searches-alleged-stay-zshops.trycloudflare.com', 'source': 'deployed'} |
| 闯关剧场：列表数据来自公网后端（9 条） | ✅ 通过 | 选择器 .scenario-card 命中 9 条 |
| 闯关剧场：/api/ 请求全部发往公网后端且无失败 | ✅ 通过 | api请求=1 失败=0 错误域名=0 回环=0 示例=[{'url': 'https://searches-alleged-stay-zshops.trycloudflare.com/api/scenarios', 'status': 200}] |
| 闯关剧场：无未捕获 JS 报错 | ✅ 通过 | console.error=[] |
| 闯关剧场：无非 favicon 静态资源 4xx | ✅ 通过 | favicon 404 属已知轻微问题；其它静态 4xx=[] |
| 闯关剧场：线上截图已保存 | ✅ 通过 | docs\screenshots\pages_live_theater.png (402846 bytes) |
| 话术实战营：页面加载后 API base 为公网默认地址 | ✅ 通过 | config={'baseUrl': 'https://searches-alleged-stay-zshops.trycloudflare.com', 'source': 'deployed'} |
| 话术实战营：列表数据来自公网后端（5 条） | ✅ 通过 | 选择器 .script-card 命中 5 条 |
| 话术实战营：/api/ 请求全部发往公网后端且无失败 | ✅ 通过 | api请求=1 失败=0 错误域名=0 回环=0 示例=[{'url': 'https://searches-alleged-stay-zshops.trycloudflare.com/api/battle/scenarios', 'status': 200}] |
| 话术实战营：无未捕获 JS 报错 | ✅ 通过 | console.error=[] |
| 话术实战营：无非 favicon 静态资源 4xx | ✅ 通过 | favicon 404 属已知轻微问题；其它静态 4xx=[] |
| 话术实战营：线上截图已保存 | ✅ 通过 | docs\screenshots\pages_live_battle.png (787315 bytes) |
| 反诈海龟汤：页面加载后 API base 为公网默认地址 | ✅ 通过 | config={'baseUrl': 'https://searches-alleged-stay-zshops.trycloudflare.com', 'source': 'deployed'} |
| 反诈海龟汤：列表数据来自公网后端（6 条） | ✅ 通过 | 选择器 .puzzle-card, .soup-puzzle-card 命中 6 条 |
| 反诈海龟汤：/api/ 请求全部发往公网后端且无失败 | ✅ 通过 | api请求=1 失败=0 错误域名=0 回环=0 示例=[{'url': 'https://searches-alleged-stay-zshops.trycloudflare.com/api/soup/puzzles', 'status': 200}] |
| 反诈海龟汤：无未捕获 JS 报错 | ✅ 通过 | console.error=[] |
| 反诈海龟汤：无非 favicon 静态资源 4xx | ✅ 通过 | favicon 404 属已知轻微问题；其它静态 4xx=[] |
| 反诈海龟汤：线上截图已保存 | ✅ 通过 | docs\screenshots\pages_live_soup.png (272505 bytes) |
| 反诈知识库：页面加载后 API base 为公网默认地址 | ✅ 通过 | config={'baseUrl': 'https://searches-alleged-stay-zshops.trycloudflare.com', 'source': 'deployed'} |
| 反诈知识库：列表数据来自公网后端（10 条） | ✅ 通过 | 选择器 [class*='topic-card'] 命中 10 条 |
| 反诈知识库：/api/ 请求全部发往公网后端且无失败 | ✅ 通过 | api请求=1 失败=0 错误域名=0 回环=0 示例=[{'url': 'https://searches-alleged-stay-zshops.trycloudflare.com/api/knowledge/topics', 'status': 200}] |
| 反诈知识库：无未捕获 JS 报错 | ✅ 通过 | console.error=[] |
| 反诈知识库：无非 favicon 静态资源 4xx | ✅ 通过 | favicon 404 属已知轻微问题；其它静态 4xx=[] |
| 反诈知识库：线上截图已保存 | ✅ 通过 | docs\screenshots\pages_live_knowledge.png (488971 bytes) |

## 截图

![闯关剧场](../screenshots/pages_live_theater.png)

![话术实战营](../screenshots/pages_live_battle.png)

![反诈海龟汤](../screenshots/pages_live_soup.png)

![反诈知识库](../screenshots/pages_live_knowledge.png)
