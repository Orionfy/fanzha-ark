# 《反诈方舟》A/B/C 三组统一 API 配置与接口协议（第二轮联合验收；第三轮复验更新）

- 文档版本：v1.1，2026-12-06（v1.0 第二轮联合验收；v1.1 第三轮：公网地址更新与 36/36、78/78、14/14、28/28 复验结果）
- 适用对象：A 组前端、C 组数据模块、D 组验收、答辩材料；B 组维护 API 地址配置与训练接口
- 代码基线：集成分支 `integration/midterm-abc`，第三轮 HEAD `7988d8b`（含第二轮统一接线 `ff12be7`、A 组兼容层修复 `9cedbac`、第三轮 `40c2422`/`7988d8b`；最新以 `git log` 为准）
- 公网 API：<https://decide-representative-sussex-finding.trycloudflare.com>（Cloudflare 快速隧道，临时地址，2026-12-06 约 21:50 重建）；**旧地址 <https://searches-alleged-stay-zshops.trycloudflare.com> 已于 2026-12-06 约 21:50 失效**，历史记录见 [evidence/round3/tunnel_failure_recovery.md](evidence/round3/tunnel_failure_recovery.md)
- 相关文档：[B_GROUP_REPORT.md](B_GROUP_REPORT.md) 第二部分（跨组接口协议原文）、[API_REFERENCE.md](API_REFERENCE.md)（B 组接口字段级参考）、[C_GROUP_DATA.md](../C_GROUP_DATA.md)（C 组协议原文与合规边界）、[DEPLOYMENT.md](DEPLOYMENT.md)（运维）、[B_GROUP_DEPLOYMENT.md](B_GROUP_DEPLOYMENT.md)（部署与恢复）、[JOINT_ACCEPTANCE.md](JOINT_ACCEPTANCE.md)（第三轮跨组联合验收）、[MIDTERM_HANDOVER.md](MIDTERM_HANDOVER.md)（中期技术交接）

> 一句话结论：三组前端/后端地址来源已统一为**仓库根目录 `api-config.js` 一处**，同时暴露 `ARK_API_CONFIG.baseUrl`、`ArkApiBase`、`ARK_API_BASE_URL` 三个别名；四个训练模块与 C 组研究数据客户端均从该来源取地址。第三轮在重建后的新公网地址上复验：`pytest 80/80`、前端单测 `4/4`、知识库数据链路 `28/28`、联合 UI 本地 `36/36`、公网 HTTPS `14/14`、公网 E2E `78/78`、公网联合 UI `36/36`（第二轮对应为 80/80、知识库 28/28、联合 UI 31/31、公网重连 31/31）。

---

## 1. 统一前差异清单

统一前 A/B/C 三组各有一套"后端地址从哪来"的实现，且**互相不兼容**；把三组页面放进同一仓库/同一公网后，出现"同一页面里一半请求走公网、一半走访问者本机"的风险。

| # | 文件（组） | 统一前行为 | 问题 |
| --- | --- | --- | --- |
| 1 | `shared/ark-api-config.js`（A 组） | 内部 `productionOrigin = ''`；仅当本机 `http:` 访问时 `ArkApiBase = http://127.0.0.1:8000`，否则 `ArkApiBase = ''` | **公网/HTTPS 打开时 `ArkApiBase` 为空**，A 组模块无法请求后端；该文件与 B 组根目录 `api-config.js` 各自保存地址来源 |
| 2 | A 组四个模块 `*/js/api.js` | `const BASE_URL = window.ArkApiBase;`（硬读 A 组全局变量） | 只认 `ArkApiBase` 一个别名，不认 B 组 `ARK_API_CONFIG`、C 组 `ARK_API_BASE_URL` |
| 3 | `api-config.js`（B 组，根目录） | 唯一地址来源 + 解析优先级 `?api=` > `localStorage.ARK_API_BASE` > 本机回退 > `DEPLOYED_API_BASE`；暴露 `window.ARK_API_CONFIG.baseUrl` 及 `ArkApiBase`/`ARK_API_BASE_URL` 别名 | B 组页面自身可用，但 A 组页面不加载该文件；A 组兼容层会覆盖别名 |
| 4 | `research-client.js`（C 组） | `base = window.ArkApiBase \|\| window.ARK_API_BASE_URL \|\| (本机 ? http://127.0.0.1:8000 : null)`；请求带 `X-Anonymous-ID` | 公网 C 组页面若不先加载 A/B 配置则回退为空或本机地址；A 组 C 分支页面只加载 `research-client.js`，未加载统一配置 |
| 5 | C 组四个模块 `*/js/api.js` | `BASE_URL = window.ArkApiBase \|\| window.ARK_API_BASE_URL \|\| 'http://127.0.0.1:8000'`；请求头合并 `ArkResearch.headers()` | 公网下 `127.0.0.1` 兜底会把研究接口指向访问者本机 |
| 6 | 页面脚本加载顺序（三组各不同） | A 组页面：`shared/ark-api-config.js → shared/ark-progress.js → 模块 api.js…`；B 组页面：`api-config.js → 模块 api.js…`；C 组页面：`research-client.js → 模块 api.js…` | 同一份静态站点里，页面之间可用的全局变量集合不一致 |

> 审计背景：第一轮前端协议审计（`docs/audit/frontend_protocol.md` P2-2）已指出"四个 `api.js` 硬编码 `127.0.0.1:8000`"；B 组第一轮用根目录 `api-config.js` 解决 B 组页面，第二轮集成分支（`ff12be7`）把 A/C 两组页面也接到同一来源，形成本文的统一方案。

---

## 2. 统一方案

### 2.1 唯一地址来源 = 根目录 `api-config.js`

全站（A/B/C 全部页面）只允许根目录 `api-config.js` 保存后端地址；它按以下优先级解析出最终 `baseUrl`：

| 优先级 | 来源 | 用途 |
| --- | --- | --- |
| 1 | URL 查询参数 `?api=https://...`（兼容 `?api_base=`） | 临时联调/演示切换，不落盘、不改代码 |
| 2 | `localStorage` 键 `ARK_API_BASE` | 在单台机器上临时固定地址 |
| 3 | 本机访问（`localhost`/`127.0.0.1`/`0.0.0.0`/`::1`）→ `http://127.0.0.1:8000` | 本地开发 |
| 4 | 其它（GitHub Pages / 公网）→ `DEPLOYED_API_BASE` | 公网 HTTPS 后端（当前为隧道地址） |

`api-config.js` 结束处把同一地址同步暴露为**三个跨组别名**（C 组《跨组统一接口协议》约定的变量名）：

```javascript
window.ARK_API_CONFIG = { baseUrl: baseUrl, deployedApiBase: ..., localApiBase: ..., isLocalDev: ..., source: ..., setBaseUrl: ... };
window.ArkApiBase = baseUrl;        // A 组原约定
window.ARK_API_BASE_URL = baseUrl;  // C 组协议别名
```

`source` 字段会标记本次地址来源（`query` / `localStorage` / `local-dev` / `deployed`），便于验收脚本断言"公网页面用的是 `deployed` 而不是 `?api=` 覆盖"。

### 2.2 A 组兼容层（不再保存地址，保留页面未加载统一配置时的本机回退）

`shared/ark-api-config.js` 已改为**纯别名同步层**，不再保存 `productionOrigin` 或密钥；同时为 A 组既有单测/独立片段保留"未加载根目录 `api-config.js`"时的原有本机回退行为（集成分支 `9cedbac` 修复）：

```javascript
(function (root) {
    'use strict';
    var config = root.ARK_API_CONFIG;
    if (config && config.baseUrl) {                 // 正常页面：统一来源生效
        root.ArkApiBase = config.baseUrl;
        root.ARK_API_BASE_URL = config.baseUrl;
        return;
    }
    // 兼容：页面未加载 api-config.js（如 A 组既有单测/独立片段）
    // 仅本机 http 回退 127.0.0.1:8000，公网为空字符串（模块 api.js 提示"服务未配置"）
    var location = root.location || {};
    var host = String(location.hostname || '');
    var isLocal = ['127.0.0.1', 'localhost', '[::1]'].indexOf(host) !== -1;
    var base = isLocal && location.protocol === 'http:' ? 'http://127.0.0.1:8000' : '';
    root.ArkApiBase = base;
    root.ARK_API_BASE_URL = base;
})(window);
```

> 集成分支 `9cedbac` 同时补充前端单测证据 [`docs/evidence/frontend_unit_tests.txt`](evidence/frontend_unit_tests.txt)：`tests/ark-progress.test.cjs` 3 项 + `tests/research-client.test.cjs` 1 项，共 **4 项全部通过**（提交信息记录"前端单测全部通过"）。

### 2.3 模块 `api.js` 统一解析链

四个模块（theater/battle/soup/knowledge）与 C 组数据客户端的解析链统一为"`ARK_API_CONFIG.baseUrl` 优先，其次兼容两个别名"：

```javascript
// theater-module/js/api.js、battle-module/js/api.js、soup-module/js/api.js、knowledge-module/js/api.js
const BASE_URL = (window.ARK_API_CONFIG && window.ARK_API_CONFIG.baseUrl)
    || window.ArkApiBase
    || window.ARK_API_BASE_URL
    || '';

// research-client.js（C 组，统一后）
const base = (window.ARK_API_CONFIG && window.ARK_API_CONFIG.baseUrl)
    || window.ArkApiBase
    || window.ARK_API_BASE_URL
    || (['localhost', '127.0.0.1'].includes(location.hostname) ? 'http://127.0.0.1:8000' : null);
```

统一后行为：

- 所有页面无论 A/B/C 哪组提供，取到的 `baseUrl` 完全相同（浏览器联合验收逐页断言三别名一致，见 §8）；
- 模块 `api.js` 不再硬编码后端地址（业务代码中的 `127.0.0.1:8000` 仅为不存在时的空串兜底，不再产生请求）；
- 仅三处配置/兼容文件保留本机回退字符串，且都只在"本机访问"时生效：`api-config.js`（唯一来源的本机开发回退）、`shared/ark-api-config.js`（页面未加载统一配置时的 A 组兼容回退）、`research-client.js`（本机兜底）；四个模块 `api.js` 已无回环字符串；
- C 组 `research-client.js` 在统一后只做"取地址 + 匿名标识 + 同意状态"，**训练事件不从前端上报**（由服务端在真实业务接口内记录，见 §2.6 与 [KNOWLEDGE_DATA_INTEGRATION.md](KNOWLEDGE_DATA_INTEGRATION.md)）。

### 2.4 页面脚本加载顺序（统一后，按实际行号）

| 页面 | 加载顺序 | 关键行 |
| --- | --- | --- |
| `theater.html` | bootstrap CDN → `api-config.js` → `shared/ark-api-config.js` → `shared/ark-progress.js` → `research-client.js` → `theater-module/js/api.js` → 其余 | 238–245 |
| `battle.html` | bootstrap CDN → `api-config.js` → `shared/ark-api-config.js` → `shared/ark-progress.js` → `research-client.js` → `battle-module/js/api.js` → 其余 | 162–167 |
| `soup.html` | bootstrap CDN → `api-config.js` → `shared/ark-api-config.js` → `shared/ark-progress.js` → `research-client.js` → `soup-module/js/api.js` → 其余 | 179–184 |
| `knowledge.html` | bootstrap CDN → `api-config.js` → `shared/ark-api-config.js` → `shared/ark-progress.js` → `research-client.js` → `knowledge-module/js/api.js` → 其余 | 208–213 |
| `index.html` | bootstrap CDN → `api-config.js` → `research-client.js` →（页面内联脚本）→ `shared/ark-progress.js` → `shared/ark-midterm.js` | 2423–2425、2803–2804 |

**硬性规则**：`api-config.js` 必须在任何读取 `window.ARK_API_CONFIG` / `ArkApiBase` / `ARK_API_BASE_URL` 的脚本之前加载；新增页面时照抄上表顺序，不要自行在前端业务代码写后端地址。

### 2.5 禁止硬编码 `127.0.0.1`

- 四个模块 `api.js`、`research-client.js` 的业务请求一律基于统一来源拼接；
- 公网页面不得出现 `http://127.0.0.1:8000`（浏览器验收脚本对每页 `/api/` 请求做域名断言，并单独统计"发往 8000 的回环请求数 = 0"）；
- 演示时切换后端用 `?api=` 或 `ARK_API_CONFIG.setBaseUrl()`，不改代码、不改仓库。

### 2.6 研究数据客户端的跨组接线（C 组协议，B 组未改字段）

- 每个模块 `api.js` 的 `fetch` 请求头合并 `window.ArkResearch.headers()`：仅在用户已同意时返回 `{'X-Anonymous-ID': <UUID v4>}`；
- 训练事件（started/completed/aborted）由**服务端**在实际业务接口内记录，客户端不自行上报；旧客户端/未同意请求不携带匿名标识，因此不产生研究记录（兼容性已验收）；
- C 组协议字段（`/api/research/*` 的请求/响应结构、`version=midterm-v1`、`dataset`）由 C 组维护，B 组只负责部署、路由挂载与安全继承，未修改其字段定义。

---

## 3. 接口职责边界

| 组 | 负责范围 | 典型接口/文件 | 边界 |
| --- | --- | --- | --- |
| A 组（前端） | 页面展示、交互、调用训练接口；本地练习进度；研究数据面板 UI | `index.html`、四个模块页面与 `*/js/*`、`shared/ark-progress.js`、`shared/ark-api-config.js` 兼容层 | 不保存后端地址；不自行上报研究事件；本地进度与服务端研究档案分开显示、不相加 |
| B 组（后端/部署） | 训练模块 API、API 地址配置（根目录 `api-config.js`）、公网部署、CORS/限流/请求体/安全头、健康检查、进程与隧道 | `theater-module/anti-fraud-game/api.py` 等、`api-config.js`、`research.py` 的路由挂载与部署配置 | 不改 A 组业务逻辑与样式；不改 C 组数据字段/合规逻辑；不重复建设持久化 |
| C 组（研究数据） | `/api/research/*` 协议与实现、匿名标识、知情同意/撤回、SQLite 持久化、档案与导出 | `theater-module/anti-fraud-game/research.py`、`research-client.js`、`knowledge/router.py` 的 `quiz_id` 埋点 | 研究合规/正式采集/导出授权由 C（及 D）组决定；B 组仅在部署层注入 `ARK_RESEARCH_*` 环境变量 |

---

## 4. 请求格式与请求头

| 项目 | 约定 |
| --- | --- |
| 传输格式 | JSON（UTF-8）；`Content-Type: application/json`（**仅带 body 的请求设置**，GET 不带以免触发额外 CORS 预检） |
| 匿名研究标识 | `X-Anonymous-ID: <UUID v4>`（浏览器 `crypto.randomUUID()` 生成，localStorage 持久；C 组接口使用） |
| 导出授权 | `Authorization: Bearer <ARK_RESEARCH_EXPORT_TOKEN>`（仅 `/api/research/export.csv`；未配置令牌返回 503） |
| 响应头 | 所有 API 响应带 `X-Request-ID`；`Cache-Control: no-store`；`X-Content-Type-Options: nosniff`、`X-Frame-Options: DENY`、`Referrer-Policy: no-referrer`、`Permissions-Policy` |
| 自由文本 | 统一 UTF-8；非法 Unicode 代理项被拒绝为 422（而非 500） |
| 请求体上限 | 64 KB（`MAX_REQUEST_BYTES=65536`），超出返回 413 |

## 5. 统一错误结构

```json
{
  "detail": "错误说明（字符串）或 [{loc,msg,type}]（参数校验）",
  "request_id": "<服务端请求标识，便于排障>"
}
```

| 状态码 | 含义 | 统一行为 |
| --- | --- | --- |
| 200 | 成功 | 业务 JSON |
| 400 | 业务参数不合法 | `detail` 字符串（非法场景/选项/题目等） |
| 403 | 禁止操作 | 旧事件写入接口、无令牌导出、错误令牌 |
| 404 | 资源/会话不存在 | 含已被 TTL 回收的会话 |
| 409 | 状态冲突 | 重复交卷、缺少开始事件、海龟汤并发提问 |
| 413 | 请求体过大 | `detail: 请求体过大（上限 65536 字节）` |
| 422 | 请求结构校验失败 | `detail` 数组**裁剪为 `loc/msg/type`**，不回显用户原始输入 |
| 429 | 触发限流 | 带 `Retry-After` 秒数 |
| 500 | 服务端异常 | 统一 JSON + `request_id`，不返回堆栈/内部路径 |
| 503 | 容量已满 / 导出未配置 | 容量：`Retry-After: 30`；导出未配置：`导出未配置` |

> 前端约定：模块 `api.js` 把非 2xx 响应包装为 `APIError(detail, status)` 并区分"连接失败/超时/业务错误"；A 组页面据此提示，不把失败请求计为训练成果。

## 6. CORS、限流、请求体与会话约束

| 项目 | 当前值 | 实现位置 |
| --- | --- | --- |
| CORS 白名单 | `https://orionfy.github.io`、`http://localhost:5500`、`http://127.0.0.1:5500`、`http://localhost:8000`、`http://127.0.0.1:8000`、`http://localhost:3000`、`http://127.0.0.1:3000`（`CORS_ORIGINS` 可覆盖） | `config.py` / `api.py` |
| CORS 本机正则 | `https?://(localhost\|127\.0\.0\.1)(:\d+)?`（便于本地任意端口联调） | `config.py` |
| 预检缓存 | `max_age=600`；`expose_headers=X-Request-ID` | `api.py` |
| 限流（普通 API） | 每 IP **600 次/分钟**，令牌桶突发 120 | `middleware.py` |
| 限流（创建会话） | 每 IP **30 次/分钟**（剧场/实战营/海龟汤 start），突发取 `min(120, max(5, 15))` | `middleware.py` |
| 豁免 | `/api/health` 与 `OPTIONS` 预检不限流 | `middleware.py` |
| 请求体 | 64 KB，超限 413 | `middleware.py` |
| 会话 TTL | 内存会话闲置 **1800 s（30 分钟）** 回收；清理周期 300 s | `api.py` / `config.py` |
| 会话容量 | 单进程上限 `MAX_SESSIONS=2000`，达到后建局 503 | `middleware.py` / `capacity.py` |
| 知识库 `quiz_id` 会话 | 内存 TTL **1800 s**，单次交卷后失效；重复/过期交卷 409 | `knowledge/router.py` |
| 真实客户端 IP | 隧道/反代后需 `TRUST_PROXY_HEADERS=1`（当前公网部署已开启） | `middleware.py` |

> 新增前端域名（自定义域名、备用 Pages、演示机其他端口）必须更新 `CORS_ORIGINS` 后重启后端，否则浏览器会被 CORS 拦截；本机任意端口已由正则放行。

---

## 7. 接口总表

### 7.1 B 组：健康检查与四模块训练接口（与 C 组 `/api/research/*` 同进程挂载）

| 方法 | 路径 | 用途 | 环境 |
| --- | --- | --- | --- |
| GET | `/api/health` | 健康检查（status/service/version/env/uptime/sessions） | 全部 |
| GET | `/api/scenarios` | 剧场场景列表（9 条） | 全部 |
| POST | `/api/game/start` | 开始剧场一局（返回 `game_id`） | 全部 |
| GET | `/api/game/{game_id}/node` | 当前节点（只读） | 全部 |
| POST | `/api/game/{game_id}/advance` | 推进自动节点 | 全部 |
| POST | `/api/game/{game_id}/choice` | 提交选择（含"报警"） | 全部 |
| DELETE | `/api/game/{game_id}` | 结束并清理会话 | 全部 |
| GET | `/api/battle/scenarios` | 实战营剧本列表（5 条） | 全部 |
| POST | `/api/battle/start` | 开始一局对战（返回 `battle_id`） | 全部 |
| POST | `/api/battle/{battle_id}/reply` | 提交回复（意图识别/评分） | 全部 |
| POST | `/api/battle/{battle_id}/abort` | 主动中止 | 全部 |
| DELETE | `/api/battle/{battle_id}` | 删除会话 | 全部 |
| GET | `/api/soup/puzzles` | 海龟汤谜题列表（6 条） | 全部 |
| POST | `/api/soup/start` | 开始解谜（返回 `session_id`） | 全部 |
| POST | `/api/soup/{session_id}/ask` | 自由提问 | 全部 |
| POST | `/api/soup/{session_id}/hint` | 获取提示 | 全部 |
| POST | `/api/soup/{session_id}/reveal` | 揭晓并评级 | 全部 |
| DELETE | `/api/soup/{session_id}` | 退出解谜 | 全部 |
| GET | `/api/knowledge/topics` | 知识库主题列表（10 条） | 全部 |
| GET | `/api/knowledge/topics/{topic_id}` | 主题详情 | 全部 |
| GET | `/api/knowledge/quiz?count=5&topic_id=` | 抽题（不含答案），返回 `quiz_id`（C 组合并后新增） | 全部 |
| POST | `/api/knowledge/quiz/submit` | 交卷判分（可带 `quiz_id`；旧客户端不带仍可练习） | 全部 |
| DELETE | `/api/knowledge/quiz/{quiz_id}` | 主动退出测验（记录 aborted） | 全部 |
| GET | `/api/games` | 调试：列出全部剧场会话 | **仅 development** |
| GET | `/docs`、`/redoc`、`/openapi.json` | 接口文档 | **仅 development** |

### 7.2 C 组：研究数据接口（C 组定义，B 组部署）

| 方法 | 路径 | 用途 | 备注 |
| --- | --- | --- | --- |
| GET | `/api/research/notice` | 研究说明、协议版本、数据集 | 返回 `version=midterm-v1`、`dataset=development`（当前） |
| GET | `/api/research/consent` | 当前同意状态 | 需要 `X-Anonymous-ID` |
| PUT | `/api/research/consent` | 同意/撤回（`{"accepted": true\|false, "version": "midterm-v1"}`） | 撤回删除该标识全部研究记录 |
| GET | `/api/research/profile` | 个人研究档案（各模块 started/completed/aborted、正确率、训练次数） | 需要 `X-Anonymous-ID` |
| POST | `/api/research/assessment` | 版本化教育性自查（服务端计分，仅 development 保存） | 正式研究前不启用 |
| GET | `/api/research/export.csv?dataset_name=development` | 授权导出 CSV（UTF-8 BOM） | 需 `Authorization: Bearer`；未配置令牌 → **503（预期）** |
| POST | `/api/research/events` | 旧事件上报接口 | **403 禁用**（训练事件只能由服务端业务接口产生） |

### 7.3 生产模式关闭/收敛的接口

| 接口 | production 行为 | 验收证据 |
| --- | --- | --- |
| `/docs`、`/redoc`、`/openapi.json` | 404（不注册） | [public_https_verification.md](evidence/public_https_verification.md) |
| `/api/games`（调试枚举） | 404（不注册） | 同上 |
| `/api/research/export.csv`（未配置令牌时） | 503 `导出未配置`（安全默认，不是故障） | 本轮部署状态说明 |

---

## 8. 统一验证结果与证据

| 验证项 | 结果 | 证据（文件 / 命令） |
| --- | --- | --- |
| 后端回归测试 | **80/80 通过**（B 组 76 + C 组 `test_research.py` 4；`80 passed, 2 warnings`） | 本轮实测 `theater-module/anti-fraud-game` 下 `pytest -q`；归档 [`evidence/pytest_output.txt`](evidence/pytest_output.txt)（`collected 80 items` / `80 passed`）；集成分支提交 `ff12be7` 提交信息亦记录 "pytest 80/80 通过"；复跑命令见 [TEST_REPORT.md](TEST_REPORT.md) §13 |
| 前端单元测试（Node `--test`） | **4/4 通过**（`tests/ark-progress.test.cjs` 3 项 + `tests/research-client.test.cjs` 1 项） | [`evidence/frontend_unit_tests.txt`](evidence/frontend_unit_tests.txt)（集成分支 `9cedbac` 归档；提交信息记录"前端单测全部通过"） |
| 知识库 × C 组数据链路（真实进程 + SQLite + 重启） | **28/28 通过**（3.2 s） | [`evidence/knowledge_data_integration.md`](evidence/knowledge_data_integration.md) / `.json`；详见 [KNOWLEDGE_DATA_INTEGRATION.md](KNOWLEDGE_DATA_INTEGRATION.md) |
| 浏览器联合 UI（A 前端 × B 后端 × C 研究数据，集成后端 8001） | **31/31 通过**；四模块统一配置三别名一致；页面 `/api/` 请求共 **12 个**（每模块 3 个）**全部发往集成后端**，发往 `127.0.0.1:8000` 的回环请求 **0 个**；未捕获 JS 错误 0 | [`evidence/joint_ui_check.md`](evidence/joint_ui_check.md) / `.json`（2026-12-06T14:07:05） |
| 公网恢复后前端重新连接（真实公网 API） | **31/31 通过**；四模块列表 9/5/6/10；12 个 `/api/` 请求全部发往公网隧道地址、回环 0；研究数据同意/写入/档案读取正常 | [`evidence/public_reconnect_check.md`](evidence/public_reconnect_check.md) / `.json`（2026-12-06T14:08:13） |
| 公网 HTTPS / 生产模式 / CORS 验收 | **14/14 通过**（TLS 1.3；`env=production`；`/docs` 等 404；CORS 白名单） | [`evidence/public_https_verification.md`](evidence/public_https_verification.md) / `.json`（2026-12-06T14:09:27） |
| 公网四模块端到端（完整业务回归） | **78/78 通过**（剧场 24、实战营 19、海龟汤 14、知识库 13、通用/部署 8） | [`evidence/e2e_public.md`](evidence/e2e_public.md) / `.json`（以最新文件为准） |
| 线上 GitHub Pages 默认配置验收（第一轮 B1 收口） | 25/25（验收窗口内 `main` 曾包含 B 组版本；当前 `main` 尚未合入统一配置，状态说明见 [B_GROUP_ACCEPTANCE.md](B_GROUP_ACCEPTANCE.md) §7.4） | [`evidence/pages_live_verification.md`](evidence/pages_live_verification.md) |

> 统计口径说明：本轮浏览器联合 UI 证据经 `scripts/joint_ui_check.py` 统计，四模块页面 `/api/` 请求共 **12 个**（每模块仅页面加载时的 3 个列表/配置请求），全部指向集成后端；第一轮 `docs/audit/ui_e2e_report.md` 中"四模块 35 个 API 请求全部走公网域名"是**四模块完整交互流程**（含开始/推进/交卷等训练操作）的口径，两者统计范围不同，但结论一致：全部请求指向统一后端域名、无回环。第二轮浏览器流程本身也在 `joint_ui_check.py` 中完成了知识库自测 + 研究数据写入（见该证据"检查明细"）。

### 8.1 浏览器测试环境限制（如实说明）

本机验收网络无法访问外部 CDN（`cdn.jsdelivr.net`、Google Fonts、Unsplash）。`scripts/joint_ui_check.py` 在**浏览器层**（Playwright route）对 CDN 请求注入最小 Bootstrap 兜底（`d-none`/`hidden` 工具类 + Collapse/Modal 空实现），**未修改仓库前端代码**；线上有网络的用户正常加载真实 Bootstrap/字体/图片。该限制不影响上述所有业务断言（API 域名、列表条数、判分、研究数据写入）。联合 UI 验收使用 `?api=http://127.0.0.1:8001` 指向集成后端属**测试手段**（`source=query`），生产/线上默认走 `deployed` 来源。

### 8.2 统一后的关键断言样例

```text
# joint_ui_check.py（集成后端 8001）
闯关剧场：config={'base': 'http://127.0.0.1:8001', 'aliasA': 'http://127.0.0.1:8001',
                  'aliasC': 'http://127.0.0.1:8001', 'source': 'query', 'research': True, 'progress': True}
四模块页面 /api/ 请求总数：12；全部发往集成后端：True；发往旧地址 127.0.0.1:8000 的请求：0

# public_reconnect_check.py（第二轮公网隧道地址；旧地址已失效，为历史记录）
闯关剧场：config={'base': 'https://searches-alleged-stay-zshops.trycloudflare.com', ... 'source': 'query' ...}
四模块页面 /api/ 请求总数：12；全部发往公网后端：True；发往旧地址 127.0.0.1:8000 的请求：0
```

### 8.3 第三轮复验结果（2026-12-06 21:50–21:58，重建后的新公网地址）

> 背景：第二轮公网地址（旧隧道）于 2026-12-06 约 21:50 被 Cloudflare 回收；重建新隧道 <https://decide-representative-sussex-finding.trycloudflare.com> 后，在**新地址**上完成第三轮复跑。以下数字来自 `docs/evidence/round3/`，与第二轮历史证据分开归档，互不覆盖。

| 验证项 | 第三轮实际结果 | 环境 | 证据（文件 / 命令） |
| --- | --- | --- | --- |
| 后端回归测试 | **80/80 通过**（`80 passed, 2 warnings in 2.19s`） | 本地 venv（集成分支工作区） | [`round3/pytest_output.txt`](evidence/round3/pytest_output.txt)；命令 `pytest tests -v` |
| 前端单元测试（Node `--test`） | **4/4 通过**（`ark-progress` 3 项 + `research-client` 1 项） | 本地 Node | [`round3/frontend_unit_tests.txt`](evidence/round3/frontend_unit_tests.txt) |
| 知识库 × C 组数据链路 | **28/28 通过**（3.4 s；重启 1040.7 ms） | 集成分支本地 8011 真实进程 + SQLite | [`round3/knowledge_data_integration.md`](evidence/round3/knowledge_data_integration.md) / `.json` |
| 联合 UI（本机集成后端 8001） | **36/36 通过**；四模块统一配置三别名一致；页面 `/api/` 请求共 **12 个**全部发往 8001、发往 `127.0.0.1:8000` 回环 **0**；JS 错误 0 | 本地 5500 + 8001 | [`round3/joint_ui_check_local.md`](evidence/round3/joint_ui_check_local.md) / `.json` |
| 公网 HTTPS / 生产模式 / CORS | **14/14 通过**（TLS 1.3；`env=production`；`/docs` 等 404；CORS 白名单） | 公网**新地址** | [`round3/public_https_verification.md`](evidence/round3/public_https_verification.md) / `.json`（21:52:55） |
| 公网四模块端到端 | **78/78 通过**（剧场 24、实战营 19、海龟汤 14、知识库 13、通用/部署 8；271.1 s） | 公网**新地址** | [`round3/e2e_public.md`](evidence/round3/e2e_public.md) / `.json`（21:57:45） |
| 公网联合 UI（前端重连） | **36/36 通过**；四模块列表 9/5/6/10；`/api/` 请求共 **11 个**全部发往新地址、回环 0；JS 错误 0 | 公网**新地址** + 5500 | [`round3/public_frontend_check.md`](evidence/round3/public_frontend_check.md) / `.json`（21:57:46） |
| 隧道失效与重建 | 旧地址 `ConnectTimeout`（DNS/530/握手超时）；新地址健康 200（恢复约 1.0 s）；接口 9/5/6/10 + notice `midterm-v1` | 公网旧→新地址 | [`round3/tunnel_failure_recovery.md`](evidence/round3/tunnel_failure_recovery.md) / `.json` |
| 版本状态 | 分支/diff/PR 快照（快照时间 21:58:55，早于最终 2 提交；以 `git log` 为准） | 本机 git + GitHub API | [`round3/version_status.md`](evidence/round3/version_status.md) / `.json`；结论见 [JOINT_ACCEPTANCE.md](JOINT_ACCEPTANCE.md) §1 |

> 环境口径：**公网**指经新隧道地址访问的 production 后端（回源 `127.0.0.1:8000`）；**本地/集成分支**指本机真实进程（8011/8001/5500）。不得把本地结果表述为公网验收。第三轮测试明细见 [TEST_REPORT.md](TEST_REPORT.md) §14。

---

## 9. 代码版本与分支状态（第二轮验收时；第三轮最新状态见 §8.3 与 [JOINT_ACCEPTANCE.md](JOINT_ACCEPTANCE.md) §1）

| 引用 | 提交 | 说明 |
| --- | --- | --- |
| `main` | `c31d21d`（2026-12-06 13:38:59） | Release approved Ark V11 frontend（A 组 V11 前端发布；**不含** `api-config.js` / `research-client.js`） |
| A 组分支 `origin/dot/ark-midterm-a` | `bbf0e53` | A 组最新前端分支（未合并 `main`） |
| C 组分支 `origin/feature/c-group-data` | `46f95b3` | `feat: complete consent-gated research data and validation`（未合并 `main`） |
| B 组分支 `b-group/backend-deploy` | 远端 `0484c86`（已合并 `main` `c31d21d`；PR #6 共 13 提交、90 文件、mergeable clean） | PR #6 源分支；最终状态以 PR 页面与最新 `git log` 为准 |
| 集成分支 `integration/midterm-abc` | `9cedbac` | 依次合并 `origin/main`（`c396ca0`）、A 组（`ff2c023`）、C 组（`f3ad016`），以 `ff12be7` 完成统一 API 接线，再以 `9cedbac` 修复 A 组兼容层本地回退并补充前端单测证据；**尚未合并 `main`**（遵守"未经确认不合并 main"）；最新 HEAD 以 `git log` 为准 |

> 合并顺序（集成分支实际执行）：`origin/main c31d21d` → `origin/dot/ark-midterm-a bbf0e53` → `origin/feature/c-group-data 46f95b3` → 适配提交 `ff12be7` → 兼容层修复 `9cedbac`。合并冲突已按"保留 B 组统一配置 + 保留 A/C 组业务与协议字段"原则解决。
>
> **第三轮更新（2026-12-06 晚）**：集成分支 HEAD 已推进为 `7988d8b`（新增 `40c2422` 隧道重建/验收脚本与 `7988d8b` 第三轮证据），B 组分支为 `a826f76`；`main` 仍为 `c31d21d`；A 组 `bbf0e53`（PR #5 Draft、`mergeable=False (dirty)`）、C 组 `46f95b3`（无 PR）不变。逐项快照见 [`round3/version_status.md`](evidence/round3/version_status.md)，当前版本结论见 [JOINT_ACCEPTANCE.md](JOINT_ACCEPTANCE.md) §1。

---

## 10. 跨组协作事项

1. **A 组**：后续合并/新增页面时保留 `api-config.js` 最先加载的顺序（`<script src="api-config.js">` 必须在模块 `api.js`、`shared/ark-api-config.js`、`research-client.js` 之前）；不要再在业务代码写后端地址。
2. **C 组**：`/api/research/*` 协议由 C 组维护，B 组未修改其字段；新增字段需同步更新 [API_INTEGRATION.md](API_INTEGRATION.md) 与 [KNOWLEDGE_DATA_INTEGRATION.md](KNOWLEDGE_DATA_INTEGRATION.md)；正式采集前需 D3/D4 合规确认。
3. **部署侧**：新增前端域名（自定义域名等）必须更新 `CORS_ORIGINS`；隧道地址变化只改 `api-config.js` 的 `DEPLOYED_API_BASE` 一处，并重新发布前端。**第三轮已更换一次公网地址**（旧地址 2026-12-06 约 21:50 失效，新地址 <https://decide-representative-sussex-finding.trycloudflare.com>），历史地址见证据文件，不要在新材料中写死旧地址。
4. **验收侧**：联合验收脚本（`scripts/joint_ui_check.py`、`scripts/knowledge_data_integration_check.py`）可重复执行；第一/二轮证据在 `docs/evidence/`，第三轮证据在 `docs/evidence/round3/`，证据文件以对应目录最新归档为准，重跑会覆盖时间戳（第三轮一键复跑见 `scripts/run_round3_acceptance.ps1`）。
5. **Git 流程**：集成分支未合并 `main` 前，线上 Pages 仍是 `main` 旧版本（无统一配置）；PR #6 与集成分支合并完成后需重新执行 `scripts/verify_pages_live.py` 验收线上站点，并在合并后把 `main` 的 `api-config.js` 指向当时有效的隧道地址；以 PR 页面/最新 `git log` 为准。

> 状态时效性声明：PR #6 的提交数、是否 mergeable、最终 HEAD 等会随推送变化；本文 §1–§7 与 §9 为 2026-12-06 第二轮验收基线，§8.3 为第三轮（21:50–21:58）复验结果，版本状态快照为 21:58:55（早于最终 2 提交）。写作与答辩前应复核 **PR #6 页面 / 最新 `git log`** 与 [JOINT_ACCEPTANCE.md](JOINT_ACCEPTANCE.md) §1，不以本文快照代替实时状态。
