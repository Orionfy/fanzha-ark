# 反诈方舟（Fanzha-Ark）
## B组技术报告暨部署与跨组联调接口协议

**负责人：** 张滋茂竹
**负责方向：** 后端运行与公网部署、四大训练模块联调、稳定性测试、基础部署安全
**文档版本：** V1.0
**编制日期：** 2026年12月6日
**适用对象：** A、B、C、D组全体成员
**项目阶段：** 中期检查与系统联合验收

> **地址变更提示（2026-12-06 21:50）：** 本文中的公网地址 `searches-alleged-stay-zshops.trycloudflare.com` 为当时快照，该隧道已被 Cloudflare 回收；当前有效地址与恢复流程见 [B_GROUP_DEPLOYMENT.md](B_GROUP_DEPLOYMENT.md) 与 [MIDTERM_HANDOVER.md](MIDTERM_HANDOVER.md)。

---

# 第一部分　个人技术报告

## 1. 项目职责与建设目标

本人负责反诈方舟项目的后端运行保障与公网部署，主要解决平台"只能在开发者本机运行"的问题，并在此基础上完成四大训练模块的端到端联调、稳定性测试与基础部署安全加固。

接手时项目已具备完整的剧情、对话、谜题与知识库数据以及一套 FastAPI 后端，但存在三处直接影响中期验收的问题：**前端四个模块硬编码 `http://127.0.0.1:8000`**、**后端没有任何公网部署配置与依赖清单**、**后端缺少输入校验、跨域收敛、限流与错误处理等基础安全能力**。此外后端代码依赖 Python 3.11+ 的 `typing.assert_never`，在当前 Python 3.10 环境中无法启动。

本阶段建设目标是：在不重构原有玩法、不修改业务数据的前提下，让既有四大训练模块**真实公网可访问、完整流程可演示、异常情况可恢复、部署配置可复现**，并为 A/C/D 组提供统一的 API 地址、接口说明与验收证据。

| 编号 | 负责内容 | 验收标准 | 当前状态 |
|---|---|---|---|
| B1 | 后端公网部署 | API 可通过 HTTPS 访问，前端不再依赖 127.0.0.1 | **验收通过**（Cloudflare 快速隧道形态）；永久域名待平台账号 |
| B2 | 四大模块联调 | 剧场、实战营、海龟汤、知识库各完整运行至少一次 | **验收通过**（本机/公网各 78 项断言，浏览器 UI 4/4） |
| B3 | 稳定性测试 | 启动、重启、故障恢复说明及测试记录 | **验收通过**（28/28 项，含重启/TTL/限流/容量/隔离） |
| B4 | 部署安全 | 密钥不入库，具备请求限制、输入校验与错误处理 | **验收通过**（密钥扫描 0 命中，安全回归 11/11） |

## 2. 整体技术架构

系统采用"静态前端 + 单实例 FastAPI 后端 + 公网 HTTPS 隧道"的轻量架构，不新增独立后端服务、不迁移技术栈，与 C 组的数据持久化模块共用同一个 FastAPI 进程。

### 2.1 技术栈

| 技术层级 | 技术方案 |
|---|---|
| 前端 | HTML、CSS、JavaScript（仓库根目录静态页面） |
| 前端部署 | GitHub Pages（`https://orionfy.github.io/fanzha-ark/`） |
| 前端 API 配置 | 统一 `api-config.js`（`window.ARK_API_CONFIG.baseUrl`，兼容 `window.ArkApiBase` / `window.ARK_API_BASE_URL`） |
| 后端框架 | FastAPI 0.162.5 |
| ASGI 服务器 | Uvicorn 0.54.0（单 Worker） |
| 数据校验 | Pydantic 2.14.4 |
| 运行环境 | Python 3.10.11（兼容 Python 3.10+） |
| 公网 HTTPS | Cloudflare 快速隧道（cloudflared 2026.12.0，无需账号） |
| 部署配置 | 环境变量（`config.py`）、Dockerfile、Render 蓝图、Procfile |
| 自动化测试 | Pytest 9.2.0、httpx |
| 浏览器联测 | Playwright 1.65.3 + 本机 Chrome |
| 版本管理 | Git、GitHub（分支 `b-group/backend-deploy`，PR #6） |

### 2.2 系统部署拓扑与数据流

```text
用户浏览器
  │  打开 https://orionfy.github.io/fanzha-ark/<模块>.html
  ▼
GitHub Pages（HTTPS 静态前端）
  │  读取 api-config.js → window.ARK_API_CONFIG.baseUrl
  ▼
公网 HTTPS API：https://<随机>.trycloudflare.com
  │  Cloudflare 快速隧道（TLS 1.3，证书由 Cloudflare 签发）
  ▼
Uvicorn 127.0.0.1:8000（FastAPI，production 模式）
  ├── /api/health                 健康检查
  ├── /api/scenarios、/api/game/*            闯关剧场（内存会话）
  ├── /api/battle/*               话术实战营（内存会话）
  ├── /api/soup/*                 反诈海龟汤（内存会话）
  ├── /api/knowledge/*            反诈知识库（无状态判分）
  └── /api/research/*             C 组研究数据模块（合并后启用，SQLite 持久化）
```

数据分层边界：

- **游戏进行中的会话**（剧场/实战营/海龟汤）保存在后端内存，由 TTL 后台任务回收，后端重启即清空——这是原有设计，本阶段保持不改；
- **研究数据**（匿名标识、同意状态、训练事件、测评结果）由 C 组负责持久化到 SQLite，B 组只负责部署配置（持久卷/环境变量）与运行验证，不重复建设数据系统；
- **知识库判分**为无状态计算，不产生会话数据。

## 3. 核心技术实现

### 3.1 公网 HTTPS 部署

部署方案选择原则：不迁移技术栈、不依赖付费账号、能立即用于中期演示。

采用 **Cloudflare 快速隧道（Quick Tunnel）**：在本机启动 Uvicorn 后，通过 `cloudflared tunnel --url http://127.0.0.1:8000` 获得一个真实的公网 HTTPS 域名，Cloudflare 负责 TLS 终止与回源，无需注册账号。当前地址：

```text
https://searches-alleged-stay-zshops.trycloudflare.com
```

实测结果（脚本 `scripts/verify_public.py`，14/14 通过）：

| 检查项 | 实测结果 |
|---|---|
| TLS 握手（开启证书校验） | TLSv1.3 / `TLS_AES_256_GCM_SHA384`；证书 CN=`trycloudflare.com`，签发者 WE1，有效期至 2027-03-03 |
| 健康检查 | `GET /api/health` → 200，`env=production`，`version=1.0.0` |
| 四大模块列表 | `/api/scenarios` 9 条、`/api/battle/scenarios` 5 条、`/api/soup/puzzles` 6 条、`/api/knowledge/topics` 10 条 |
| 生产模式收敛 | `/docs`、`/redoc`、`/openapi.json`、`/api/games` 均 404 |
| CORS | 放行 `https://orionfy.github.io`，拒绝未知来源 |
| HTTP 跳转 | `http://` 请求 301 跳转 `https://` |

**已知限制（如实说明）：** 快速隧道地址随机且随隧道进程重启变化，要求运行后端的机器保持开机联网；永久固定域名需要云平台账号（Render/Docker 等配置已在仓库中备好，但本次未实际部署）。

### 3.2 前端后端地址统一管理

原状：四个模块各自在 `api.js` 中硬编码 `http://127.0.0.1:8000`，公网访问必然失败。

处理方式：新增仓库根目录 `api-config.js`（全站唯一后端地址配置），四个模块页面在模块 `api.js` 之前加载它，业务代码只读取配置，不再出现硬编码地址。

地址解析优先级：

1. URL 查询参数 `?api=https://...`（临时联调/演示切换，不落盘）；
2. `localStorage` 键 `ARK_API_BASE`；
3. 本机访问（`localhost`/`127.0.0.1`）→ `http://127.0.0.1:8000`；
4. 其它情况（GitHub Pages 等公网访问）→ `DEPLOYED_API_BASE`（当前公网隧道地址）。

同时按 C 组《跨组统一接口协议》要求，向页面暴露兼容全局变量：

```javascript
window.ARK_API_CONFIG.baseUrl   // B 组主接口
window.ArkApiBase               // C 组协议约定别名
window.ARK_API_BASE_URL         // C 组协议约定别名
```

三者始终指向同一个后端地址，A/C 组按任一约定接线均可。

真实浏览器验证：四个模块页面在 `?api=<公网地址>` 下共发出 35 个 `/api/` 请求，**100% 发往公网域名，0 个发往 127.0.0.1**；线上 GitHub Pages 默认配置（不带 `?api=`）四模块 25/25 项通过。

### 3.3 环境变量配置与生产模式收敛

新增 `theater-module/anti-fraud-game/config.py`，所有可变项从环境变量读取，本地开发零配置可运行，公网部署只改环境变量，敏感配置不写死在代码里。

```python
APP_ENV                 # development | production（production 关闭调试接口与 /docs）
HOST / PORT             # 监听地址与端口
CORS_ORIGINS            # 允许的前端来源（逗号分隔）
CORS_ORIGIN_REGEX       # 额外允许的来源正则（默认放行本机任意端口）
SESSION_TTL_SECONDS     # 内存会话闲置回收阈值（默认 1800s）
CLEANUP_INTERVAL_SECONDS# 会话清理周期（默认 300s）
MAX_SESSIONS            # 单进程内存会话总量上限（默认 2000）
RATE_LIMIT_PER_MINUTE   # 每 IP 每分钟普通请求上限（默认 600）
RATE_LIMIT_START_PER_MINUTE # 每 IP 每分钟创建会话上限（默认 30）
RATE_LIMIT_BURST        # 令牌桶突发容量（默认 120）
MAX_REQUEST_BYTES       # 请求体大小上限（默认 64KB）
TRUST_PROXY_HEADERS     # 是否信任反代/隧道注入的客户端 IP（部署在隧道后设为 1）
ENABLE_DOCS             # 是否开放 /docs /redoc /openapi.json
ENABLE_DEBUG_ENDPOINTS  # 是否开放 /api/games 调试接口
```

生产模式（`APP_ENV=production`）自动收敛：

- 关闭 `/docs`、`/redoc`、`/openapi.json`（不暴露接口结构）；
- 不注册 `/api/games`（避免枚举全部内存会话）；
- 保留 `/api/health` 供探活与验收。

### 3.4 会话管理与内存回收

三大游戏模块的会话仍按原有设计保存在内存中，本阶段补齐了统一治理：

| 模块 | 会话存储 | 会话标识 | 回收方式 | 并发/重复防护 |
|---|---|---|---|---|
| 闯关剧场 | `api.py` 内存字典 | `game_id`（UUID v4） | 30 分钟闲置 TTL，每 5 分钟扫描 | `processing` 标志位防并发推进 |
| 话术实战营 | `battle.engine.battles` | `battle_id`（UUID v4） | 同上 | 引擎不可变状态替换，重复回复按已结束处理 |
| 反诈海龟汤 | `soup.engine.sessions` | `session_id`（UUID v4） | 同上 | 会话级并发防护（409） |
| 知识库测验 | 无会话（无状态判分） | — | — | 抽题/判分无状态，天然隔离 |

补充机制：

- **总量上限**：新增 `capacity.py`，三大模块内存会话总量达到 `MAX_SESSIONS` 时，创建入口返回 503，防止公网被无限建局打爆内存；
- **生命周期管理**：清理任务改为 FastAPI `lifespan` 生命周期内创建/取消，避免重启或测试时任务泄漏；
- **优雅退出**：会话被清理后，旧 ID 请求统一返回 404，前端可提示重新开始，不会串台。

### 3.5 稳定性保障机制

新增 `middleware.py`，以纯 ASGI 中间件提供四项运行保障：

1. **请求体大小限制**：POST/PUT/PATCH 超过 `MAX_REQUEST_BYTES`（默认 64KB）返回 413；
2. **每客户端 IP 令牌桶限流**：普通接口默认 600 次/分钟；创建会话入口单独限制 30 次/分钟；健康检查豁免；超限返回 429 并携带 `Retry-After`；隧道后通过 `TRUST_PROXY_HEADERS=1` 按真实客户端 IP 区分；
3. **统一异常兜底**：未捕获异常记录 `request_id`、请求方法、路径与服务端堆栈，向客户端只返回统一 JSON 500，不泄露内部路径；
4. **安全响应头**：`X-Request-ID`、`X-Content-Type-Options: nosniff`、`X-Frame-Options: DENY`、`Referrer-Policy: no-referrer` 等；`/api/*` 响应加 `Cache-Control: no-store`。

同时修复了 Pydantic V2 弃用调用（`model_dump`）与 Python 3.10 兼容问题（`assert_never` 回退到 `typing_extensions`），保证在 Python 3.10+ 环境可运行。

### 3.6 基础部署安全加固

| 安全项 | 原状 | 本阶段处理 |
|---|---|---|
| CORS | `allow_origins=["*"]` 全开放 | 改为 GitHub Pages + 本机开发端口白名单，未知来源不返回跨域头 |
| 输入校验 | 姓名仅判长度；自由文本无编码校验 | 统一拒绝不可 UTF-8 编码的孤立代理项（原会触发 500）；答题列表上限 20 条、`qid` 限长 |
| 422 错误回显 | FastAPI 默认回显原始输入（可能放大响应） | 统一裁剪为 `loc/msg/type`，不回显用户输入、不返回 `ctx` |
| 调试接口 | `/api/games` 公开可枚举会话 | production 不注册该路由 |
| 接口文档 | `/docs`、`/openapi.json` 公网暴露 | production 关闭 |
| 密钥管理 | 无依赖清单、无 `.env` 忽略规则 | 新增 `requirements*.txt`、`.env.example`（仅占位值）；`.gitignore` 忽略 `.env`/密钥类文件；全仓与全历史扫描 0 命中 |
| 日志隐私 | 无请求体日志 | 服务端日志只记录方法/路径/状态码，**不记录玩家姓名、自由对话文本或会话正文** |

### 3.7 四大模块联调方法

不以"接口返回 200"作为通过标准，而是用可复现脚本走完每个模块的完整业务流程：

- `scripts/e2e_full_flow.py`：真实 HTTP 驱动，逐模块执行"开始 → 完整流程 → 结束/清理"，对业务结果做断言（结局数据、回合推进、线索命中、判分正确率等），输出 Markdown + JSON 证据；支持 `--base-url` 指向本机或公网地址；
- `scripts/ui_e2e_playwright.py`：真实浏览器（Chrome/Playwright）操作 DOM 走完四模块流程，记录 console/网络异常并截图；
- `scripts/stability_check.py`：自建独立 uvicorn 子进程，测试启动/并发/非法请求/多局隔离/重启/TTL/限流/容量；
- `scripts/verify_public.py`：公网 HTTPS/TLS/生产模式/CORS/跳转验收；
- `scripts/verify_pages_live.py`：打开线上 GitHub Pages 默认配置，验证前端真实连上公网后端。

联调中发现并修复的问题（最小修改）：

| 问题 | 根因 | 修复 |
|---|---|---|
| 后端在 Python 3.10 无法启动 | 使用 3.11+ 的 `typing.assert_never` | 回退到 `typing_extensions`（3.11+ 仍用标准库） |
| 公网前端全部接口失败 | 四个 `api.js` 硬编码 127.0.0.1 | 统一 `api-config.js` |
| 知识库"按摘要搜索"永远无结果 | 前端读取 `topic.summary`，列表接口未返回该字段 | 后端 `TopicCard` 补充 `summary` 字段 |
| GET 请求触发多余 CORS 预检 | battle/soup/knowledge 的 `api.js` 对所有请求带 `Content-Type` | 仅带 body 时设置 Content-Type |
| 极端输入触发 500 | 孤立 Unicode 代理项无法 UTF-8 编码 | 统一 `text_validation.py` 校验并返回 422 |
| 422 响应回显超长输入 | FastAPI 默认行为 | 统一裁剪校验错误字段 |
| 答题列表可提交超长列表放大响应 | 无长度上限 | `answers` 上限 20 条 |

## 4. 部署设计与运行配置

### 4.1 进程与端口

| 组件 | 运行方式 | 端口 | 说明 |
|---|---|---|---|
| 后端 API | `uvicorn api:app --host 127.0.0.1 --port 8000`（`APP_ENV=production`、`TRUST_PROXY_HEADERS=1`） | 8000 | 单 Worker；仅监听回环地址，对外只经隧道暴露 |
| 公网隧道 | `cloudflared tunnel --url http://127.0.0.1:8000` | 出站连接 | 生成公网 HTTPS 地址，TLS 由 Cloudflare 终止 |
| 前端静态服务 | `python -m http.server 5500` | 5500 | 本机联调/浏览器验收使用；公网由 GitHub Pages 提供 |
| GitHub Pages | `main` 分支自动构建 | 443 | 线上前端站点 |

### 4.2 环境变量清单（部署用）

除第 3.3 节的 B 组变量外，联合部署时还需为 C 组研究数据模块提供以下变量（B 组在部署配置中预留，真实值由部署平台密钥注入，不写入仓库）：

| 环境变量 | 说明 | 责任方 |
|---|---|---|
| `ARK_RESEARCH_DB` | SQLite 持久化路径（须位于持久卷，且不在静态网站公开目录） | B 组配置，C 组使用 |
| `ARK_RESEARCH_MODE` | `development` / `formal`，两环境独立数据库 | C 组使用，B 组部署隔离 |
| `ARK_RESEARCH_EXPORT_TOKEN` | 数据导出授权令牌（Bearer Token） | 部署平台密钥注入，B/C 共同验证 |

### 4.3 目录结构与部署产物

```text
fanzha-ark/
├── api-config.js                     # 前端统一后端地址配置（B 组新增）
├── theater-module/anti-fraud-game/   # FastAPI 后端
│   ├── api.py                        # 入口（健康检查、剧场、生命周期、中间件装配）
│   ├── config.py                     # 环境变量配置（B 组新增）
│   ├── middleware.py                 # 限流/体积/安全头/统一异常（B 组新增）
│   ├── capacity.py                   # 会话总量闸门（B 组新增）
│   ├── text_validation.py            # 自由文本编码校验（B 组新增）
│   ├── requirements.txt              # 运行依赖（B 组新增）
│   ├── requirements-dev.txt          # 测试依赖（B 组新增）
│   ├── .env.example                  # 环境变量示例（含 C 组变量预留）
│   ├── Procfile                      # Railway/Heroku 类平台启动配置
│   └── tests/                        # pytest（76 条）
├── deploy/                           # Dockerfile / Render 蓝图 / 部署说明（B 组新增）
├── scripts/                          # 安装、启动、隧道、验收脚本（B 组新增）
└── docs/                             # B 组验收文档、证据、截图、审计报告
```

### 4.4 与 C 组数据持久化的边界

- B 组**不修改** C 组的匿名用户、事件埋点、SQLite 表结构与导出逻辑；
- B 组负责：同一进程内的路由挂载（C 组代码合并后自动生效）、CORS、限流、请求体限制、生产模式收敛、持久化目录/环境变量部署、重启后服务可用性验证；
- 游戏进行中的内存会话与 C 组的持久化研究数据相互独立：后端重启会清空**未结束的游戏进程**，但不会丢失 C 组已写入 SQLite 的学习记录（需 C 组代码合并后由 B/C 组联合验证）。

## 5. 系统测试与验收结果

### 5.1 功能验收

| 测试项目 | 结果 |
|---|---|
| Pytest 全量回归 | **76/76 通过**（battle 41、knowledge 14、安全回归 11、soup 7、theater 3） |
| 四模块端到端联调（本机） | **78/78 通过**（剧场 24、实战营 19、海龟汤 14、知识库 13、通用 8） |
| 四模块端到端联调（公网 HTTPS） | **78/78 通过** |
| 公网 HTTPS 部署验收 | **14/14 通过** |
| 稳定性测试 | **28/28 通过** |
| 安全加固回归测试 | **11/11 通过** |
| 密钥/凭证扫描（工作区 + 全历史） | **0 命中** |
| 浏览器 UI 四模块完整流程 | **4/4 通过**（剧场 10/10、实战营 14/14、海龟汤 9/9、知识库 15/15 步断言） |
| 线上 GitHub Pages 默认配置 | **25/25 通过**（无 `?api=`，默认连公网后端） |

### 5.2 四大模块完整流程验收

| 模块 | 核心流程 | 接口联调 | 完整运行 | 结果 |
|---|---|---|---|---|
| 闯关剧场 | 场景列表 → 填写玩家信息 → 开始 → 剧情推进/选择（含报警分支）→ 结局 → 清理 | 24/24 | 9/9 场景真实通关；450 个节点不可达 0；结局数据完整 | **通过** |
| 话术实战营 | 剧本列表 → 开始 → 7 轮自由回复（意图识别/信号扫描/心态/HP）→ 结算/中止 → 清理 | 19/19 | 5/5 剧本完整对战；报警制胜、敏感信息泄露检测、主动中止均验证 | **通过** |
| 反诈海龟汤 | 谜题列表 → 开始 → 自由提问（是/否/无关/已问过）→ 提示 → 揭晓汤底 → 评级 → 清理 | 14/14 | 6/6 谜题可用；线索命中、提示上限、评级与复盘完整 | **通过** |
| 反诈知识库 | 主题列表 → 搜索/分类 → 详情 → 抽题 → 逐题作答 → 交卷判分 → 结果复盘 | 13/13 | 10/10 主题详情完整；全对/全错/混合/未作答判分正确；不泄露答案 | **通过** |

浏览器真实截图证据（`docs/screenshots/`）：

- 闯关剧场结局页（真实通关到"理赔诈骗结局：小额被骗"）
- 话术实战营结算页（A·识诈达人、总分 54、动态复盘与防骗法则）
- 反诈海龟汤汤底揭晓页（侦探评级、汤底还原、遗漏线索与反诈要点）
- 反诈知识库自测结果页（正确率、称号、逐题回顾与解析）

### 5.3 公网与线上前端验收

| 验证项 | 方法 | 结果 |
|---|---|---|
| 公网 API 可访问 | `verify_public.py --base-url https://...` | 14/14 |
| 前端连接公网后端 | 浏览器监听全部 `/api/` 请求 | 35/35 指向公网域名，0 个 127.0.0.1 |
| 线上 Pages 默认配置 | `verify_pages_live.py`（不带 `?api=`） | 25/25（`source=deployed`） |

### 5.4 已知问题与边界

| 事项 | 现状 | 影响与处理 |
|---|---|---|
| 公网地址为临时隧道 | 真实公网 HTTPS 可用；地址随隧道进程重启变化 | 需同步修改 `api-config.js` 一行；永久部署需平台账号（配置已备） |
| 演示机需保持开机联网 | 关机/断网则公网不可用 | 演示前预热；准备本地备用演示 |
| 内存会话不持久 | 后端重启后未结束对局丢失（返回 404，前端提示重开） | 原有设计，持久化由 C 组负责；研究数据不受影响 |
| 会话无鉴权 | 持有会话 ID 可操作对局 | `game_id` 等为 UUID v4 不可枚举；production 关闭 `/api/games`；匿名玩法为现有设计，未擅自引入用户体系 |
| 单 Worker 限流/容量 | 多 Worker/多实例不共享配额 | 中期单 Worker 部署；正式扩展需共享存储（见第 12 节） |
| 历史结局数据未接线 | 48/92 条结局文案未被节点引用；场景 9 报警节点死配置 | 历史业务数据，B 组不擅自改动，已列入交接内容负责人 |
| 线上站点无 favicon | 浏览器控制台一条 favicon 404 | 无功能影响，属 A 组静态资源项 |

## 6. 代码交付

项目仓库：

https://github.com/Orionfy/fanzha-ark

B 组开发分支：

`b-group/backend-deploy`

合并请求（分支 → main）：

**PR #6：** https://github.com/Orionfy/fanzha-ark/pull/6

累计修改 72 个文件，新增约 1.49 万行（含测试、证据、文档与截图），删除 58 行（最终统计以 PR #6 页面为准）。

主要新增/修改文件：

| 文件 | 用途 |
|---|---|
| `theater-module/anti-fraud-game/config.py` | 环境变量配置（部署/安全/会话） |
| `theater-module/anti-fraud-game/middleware.py` | 限流、请求体限制、安全响应头、统一异常 |
| `theater-module/anti-fraud-game/capacity.py` | 内存会话总量闸门 |
| `theater-module/anti-fraud-game/text_validation.py` | 自由文本编码校验 |
| `theater-module/anti-fraud-game/api.py` | 健康检查、生命周期、CORS 白名单、生产收敛 |
| `api-config.js` | 前端统一后端地址配置（含 C 组协议别名） |
| `theater-module/js/api.js`、`battle-module/js/api.js`、`soup-module/js/api.js`、`knowledge-module/js/api.js` | 移除 127.0.0.1 硬编码 |
| `requirements.txt` / `requirements-dev.txt` / `.env.example` / `Procfile` | 依赖与环境配置 |
| `deploy/Dockerfile` / `deploy/render.yaml` / `deploy/README.md` | 永久部署配置 |
| `scripts/setup_backend.ps1` / `start_backend.ps1` / `start_backend.sh` / `start_public_tunnel.ps1` | 安装、启动、公网隧道 |
| `scripts/e2e_full_flow.py` / `stability_check.py` / `verify_public.py` / `verify_pages_live.py` / `ui_e2e_playwright.py` | 自动化验收脚本 |
| `tests/test_security_hardening.py` / `tests/test_soup.py` | 新增回归测试 |
| `docs/B_GROUP_ACCEPTANCE.md`、`DEPLOYMENT.md`、`API_REFERENCE.md`、`TEST_REPORT.md` | 验收文档 |
| `docs/evidence/`、`docs/screenshots/`、`docs/audit/` | 测试原始证据、真实截图、审计报告 |

代码已推送至 GitHub 独立分支 `b-group/backend-deploy`，并通过 **PR #6** 请求合并到 `main`；在 PR 合并前线上 Pages 仍为旧版本，合并后自动更新为最新前端。

---

# 第二部分　跨组统一接口协议（后端服务部分）

> 本部分与 C 组《跨组统一接口协议》配套使用：C 组定义**研究数据接口**（`/api/research/*`），B 组定义**服务部署与训练模块接口**（API 地址、健康检查、四大训练模块）。两组共用同一 FastAPI 进程与同一公网地址。

## 7. 协议基本约定

### 7.1 API 地址与前端配置

当前公网环境（临时隧道）：

```text
https://searches-alleged-stay-zshops.trycloudflare.com
```

本地开发环境：

```text
http://127.0.0.1:8000
```

前端统一使用根目录 `api-config.js` 提供的地址，禁止在任何正式页面写死本地地址：

```javascript
// B 组主接口
window.ARK_API_CONFIG.baseUrl
// C 组协议约定别名（与上面同值）
window.ArkApiBase
window.ARK_API_BASE_URL
```

临时切换后端（不改代码）：页面 URL 加 `?api=https://新地址`，或控制台执行
`ARK_API_CONFIG.setBaseUrl('https://新地址')` 后刷新。

**隧道地址变更流程：** 修改 `api-config.js` 的 `DEPLOYED_API_BASE` → 提交到分支/PR → 合并 `main` → GitHub Pages 自动重建（约 1 分钟）→ 执行 `scripts/verify_pages_live.py` 复验。

### 7.2 请求格式与统一响应

请求：

```http
Content-Type: application/json
```

（自由文本字段统一按 UTF-8 JSON 传输；非法 Unicode 代理项会被拒绝为 422。）

成功响应：各接口 JSON 结构见第 9 节；HTTP 200。

错误响应统一为：

```json
{
    "detail": "错误说明（字符串或校验错误数组）",
    "request_id": "<服务端请求标识，便于排障>"
}
```

- `detail` 为字符串时可直接展示给用户；
- `detail` 为数组时为参数校验错误（`loc/msg/type`），不含用户原始输入；
- 服务端 500 不返回任何堆栈或内部路径，只返回统一提示 + `request_id`。

### 7.3 模块标识（与 C 组协议一致）

所有组统一使用以下英文标识，不得自行设置同义字段：

| 模块标识 | 中文名称 |
|---|---|
| theater | 闯关剧场 |
| battle | 话术实战营 |
| soup | 反诈海龟汤 |
| knowledge | 知识库自测 |
| assessment | 测评或教育性自查 |

### 7.4 训练事件口径（与 C 组协议衔接）

C 组负责在训练业务接口内记录 `started / completed / aborted` 事件，B 组保证接口返回明确的终态信号供 C 组判定：

| 模块 | 开始信号 | 完成信号 | 主动退出信号 |
|---|---|---|---|
| 闯关剧场 | `POST /api/game/start` 返回 `game_id` | 节点响应 `is_ending=true` 且 `ending` 非空 | `DELETE /api/game/{game_id}` |
| 话术实战营 | `POST /api/battle/start` 返回 `battle_id` | 响应 `is_over=true` 且 `result` 非空 | `POST /api/battle/{id}/abort` / `DELETE /api/battle/{id}` |
| 反诈海龟汤 | `POST /api/soup/start` 返回 `session_id` | 揭晓响应 `is_over=true` 且 `result` 非空 | `DELETE /api/soup/{session_id}` |
| 知识库自测 | 抽题接口返回题目 | 交卷响应包含判分结果 | 无会话（无状态）；取消不产生记录 |

B 组接口只负责"游戏/训练状态机"，事件写入由 C 组数据模块完成；B 组不另行设计一套重复的数据系统。

### 7.5 会话标识与生命周期

| 模块 | 标识 | 格式 | 生命周期 |
|---|---|---|---|
| 剧场 | `game_id` | UUID v4 | 30 分钟闲置回收；`DELETE` 立即结束 |
| 实战营 | `battle_id` | UUID v4 | 同上 |
| 海龟汤 | `session_id` | UUID v4 | 同上 |
| 知识库 | 无会话 | — | 无状态判分（C 组合并后新增服务端 `quiz_id` 会话，见 9.7） |

会话 ID 不可枚举（UUID v4），但接口本身不做身份鉴权（匿名玩法为现有设计）；生产环境已关闭可枚举全部会话的调试接口。

### 7.6 HTTP 状态码规范

| 状态码 | 含义 | 典型场景 |
|---|---|---|
| 200 | 请求正常完成 | 所有正常业务响应 |
| 400 | 业务参数不合法 | 非法场景/剧本/谜题 ID、非法选项、当前节点不支持该操作 |
| 404 | 资源或会话不存在 | 不存在的 game/battle/session ID（含已被 TTL 回收） |
| 409 | 业务状态冲突 | 同一解谜会话并发请求（海龟汤） |
| 413 | 请求体过大 | 超过 64KB |
| 422 | 请求结构校验失败 | 缺字段、超长/空文本、非法 Unicode |
| 429 | 请求过于频繁 | 触发每 IP 限流，响应含 `Retry-After` |
| 500 | 服务端异常 | 统一 JSON，不泄露堆栈，带 `request_id` |
| 503 | 服务容量已满 | 内存会话达到上限，提示稍后重试 |

前端收到异常响应时应展示相应提示，不得将失败请求计入训练成果。

## 8. API 接口总表

B 组负责的后端接口（与 C 组 `/api/research/*` 同进程挂载）：

| 请求方式 | 接口 | 功能 | 环境 |
|---|---|---|---|
| GET | `/api/health` | 服务健康检查（版本/环境/运行时长/会话数） | 全部 |
| GET | `/api/scenarios` | 闯关剧场场景列表 | 全部 |
| POST | `/api/game/start` | 开始一局闯关剧场 | 全部 |
| GET | `/api/game/{game_id}/node` | 获取当前剧情节点 | 全部 |
| POST | `/api/game/{game_id}/advance` | 推进自动剧情节点 | 全部 |
| POST | `/api/game/{game_id}/choice` | 提交剧情选择（含"报警"） | 全部 |
| DELETE | `/api/game/{game_id}` | 结束并清理剧场会话 | 全部 |
| GET | `/api/battle/scenarios` | 话术实战营剧本列表 | 全部 |
| POST | `/api/battle/start` | 开始一局对战 | 全部 |
| POST | `/api/battle/{battle_id}/reply` | 提交玩家回复（意图识别/评分） | 全部 |
| POST | `/api/battle/{battle_id}/abort` | 主动中止对战 | 全部 |
| DELETE | `/api/battle/{battle_id}` | 删除对战会话 | 全部 |
| GET | `/api/soup/puzzles` | 海龟汤谜题列表 | 全部 |
| POST | `/api/soup/start` | 开始解谜 | 全部 |
| POST | `/api/soup/{session_id}/ask` | 提交自由提问 | 全部 |
| POST | `/api/soup/{session_id}/hint` | 获取提示 | 全部 |
| POST | `/api/soup/{session_id}/reveal` | 揭晓汤底并评级 | 全部 |
| DELETE | `/api/soup/{session_id}` | 退出解谜 | 全部 |
| GET | `/api/knowledge/topics` | 知识库主题列表 | 全部 |
| GET | `/api/knowledge/topics/{topic_id}` | 主题详情 | 全部 |
| GET | `/api/knowledge/quiz?count=5&topic_id=` | 抽题（不含答案） | 全部 |
| POST | `/api/knowledge/quiz/submit` | 交卷判分与逐题复盘 | 全部 |
| GET | `/api/games` | 调试：列出全部剧场会话 | 仅 development |
| GET | `/docs`、`/redoc`、`/openapi.json` | 接口文档 | 仅 development |
| GET | `/api/research/*` | C 组研究数据接口（匿名标识/同意/档案/事件/导出） | 由 C 组定义，B 组部署 |

## 9. 接口详细定义

> 完整字段与示例见 [`docs/API_REFERENCE.md`](API_REFERENCE.md) 与 `docs/evidence/openapi.json`（23 条路由快照）。以下为跨组联调必需的核心定义。

### 9.1 健康检查

**GET `/api/health`**（无需鉴权，不受限流影响）

```json
{
    "status": "ok",
    "service": "fanzha-ark-api",
    "version": "1.0.0",
    "env": "production",
    "uptime_seconds": 1604,
    "sessions": { "theater": 0, "battle": 0, "soup": 0 }
}
```

用途：部署平台探针、A 组连接失败重试、D 组验收截图。`sessions` 为三类内存会话计数，供运维观察，不含任何用户信息。

### 9.2 闯关剧场

**GET `/api/scenarios`** → 9 个场景（`id/name/description/icon/theme/tags/difficulty/cover`）。

**POST `/api/game/start`**

```json
{ "name": "小安", "gender": "1", "identity": "2", "scenario_id": "1" }
```

→ 返回 `GameState`：`game_id`、`node_id`、`content[]`、`type`（auto/choice/ending）、`choices[]`、`allow_alert`、`is_ending`、`ending`、`scenario_name` 等。

约束：姓名 2–4 个字符；`gender` 1/2/3；`identity` 1–5；`scenario_id` 必须存在。

**GET `/api/game/{game_id}/node`** → 当前节点（只读，不推进）。

**POST `/api/game/{game_id}/advance`** → 自动节点推进到 `next`。

**POST `/api/game/{game_id}/choice`**

```json
{ "choice": "1" }        // 选项 id
{ "choice": "报警" }      // 仅 allow_alert=true 的节点可用
```

**DELETE `/api/game/{game_id}`** → 结束并清理。

### 9.3 话术实战营

**GET `/api/battle/scenarios`** → 5 个剧本（含 `rounds`、`fraud_type`、`tips`）。

**POST `/api/battle/start`**

```json
{ "scenario_id": "1", "player_name": "小北" }
```

→ `BattleState`：`battle_id`、`round_no/total_rounds`、`round_phase/round_title`、`scammer`、`scammer_msg`、`signals[]`、`scammer_state`（策略/心态）、`hp`、`score`、`feedback`、`is_over`、`result`。

**POST `/api/battle/{battle_id}/reply`**

```json
{ "text": "不用了，我没兴趣" }
```

→ 后端完成意图识别（refuse/suspect/stall/comply/chat/alert/expose）、诈骗信号扫描、防御力评分与骗子心态更新；`feedback` 包含 `intent/intent_label/rating/defense_point/hp_delta/scammer_mood_delta/comment/scanner[]`。

约束：`text` 1–500 字符；对局结束后再回复返回 400。

**POST `/api/battle/{battle_id}/abort`** → 主动中止并返回 `give_up` 结算；**DELETE** → 清理。

### 9.4 反诈海龟汤

**GET `/api/soup/puzzles`** → 6 个谜题（不含汤底与线索答案）。

**POST `/api/soup/start`** → `{ "puzzle_id": "1" }` → `SoupState`（汤面、线索进度、提问数）。

**POST `/api/soup/{session_id}/ask`** → `{ "text": "是不是共享屏幕？" }` →

```json
{
    "answer": "yes",
    "reply": "答对了关键一环——骗子引导小陈开启了共享屏幕……",
    "clue": { "id": "c4", "answer": "yes", "answer_text": "..." },
    "revealed_count": 4,
    "total_clues": 10,
    "ask_count": 4,
    "hints_used": 0
}
```

`answer` 取值：`yes` / `no` / `irrelevant` / `repeat`。

**POST `/api/soup/{session_id}/hint`** → 最多 3 条提示（影响最终评级）。

**POST `/api/soup/{session_id}/reveal`** → 汤底还原 + 遗漏线索 + 侦探评级（S/A/B/C/D）。

**DELETE `/api/soup/{session_id}`** → 退出解谜。

### 9.5 反诈知识库

**GET `/api/knowledge/topics`** → 10 个主题卡片（`id/name/icon/tagline/summary/difficulty/quiz_count`）。

**GET `/api/knowledge/topics/{topic_id}`** → 详情（套路拆解/典型话术/识别信号/防骗法则/案例剖析/相关推荐）。

**GET `/api/knowledge/quiz?count=5&topic_id=`** → 抽题，**绝不返回答案与解析**（`qid/topic_id/question/options`）。

**POST `/api/knowledge/quiz/submit`**

```json
{ "answers": [ { "qid": "<题目ID>", "choice": 1 }, { "qid": "<题目ID>", "choice": null } ] }
```

→ `total/correct_count/accuracy/rating/review[]`；`review` 含正确答案与解析；未作答 `choice` 可为 `null`。

约束：`answers` 1–20 条；未知 `qid` 返回 400；交卷判分不依赖前端报告。

### 9.6 通用资源限制与生产收敛

| 限制项 | 默认值 | 超限响应 |
|---|---|---|
| 每 IP 普通接口请求 | 600 次/分钟（突发 120） | 429 + `Retry-After` |
| 每 IP 创建会话 | 30 次/分钟 | 429 |
| 内存会话总量 | 2000 | 503（创建会话入口） |
| 请求体大小 | 64KB | 413 |
| 会话闲置回收 | 30 分钟（每 5 分钟扫描） | 旧 ID 请求 404 |

生产模式（`APP_ENV=production`）下 `/docs`、`/redoc`、`/openapi.json`、`/api/games` 均返回 404。

### 9.7 与 C 组 `/api/research` 的关系

- `/api/research/*` 的路径、字段、状态码与业务语义**由 C 组定义**（见 C 组《跨组统一接口协议》），B 组不修改；
- 两组接口挂载在同一个 FastAPI 应用、同一公网地址下，前端只需配置一次 API base；
- C 组研究数据模块合并后，B 组负责：环境变量与持久化目录部署、CORS/限流/体积限制对研究接口同样生效（同进程中间件）、生产收敛、重启后服务可用性与数据一致性联合验证；
- 知识库测验的服务端 `quiz_id` 会话（C 组改造）合并后，B 组将按 C 组协议做一次联合回归，确保 `/api/knowledge/*` 旧练习接口与新会话接口同时可用。

---

# 第三部分　稳定性、安全与运维规范

## 10. 稳定性运行指标与保障

稳定性测试由 `scripts/stability_check.py` 在独立 uvicorn 子进程上执行（不干扰演示实例），共 28 项全部通过：

| 测试组 | 项目数 | 结果 | 关键指标 |
|---|---|---|---|
| 启动 / 并发 / 非法请求 / 隔离 / 重启 | 17 | 通过 | 冷启动约 1.36s；重启约 1.30s 恢复；120 并发请求全部 200；非法请求全部 4xx、服务不崩溃 |
| 会话 TTL 清理 | 4 | 通过 | 3 类会话按 TTL 被后台任务回收，活跃会话不被误删 |
| 限流 | 5 | 通过 | 429 带 `Retry-After`；健康检查豁免；等待后自动恢复 |
| 容量闸门 | 2 | 通过 | 达到上限返回 503；释放会话后可继续建局 |

重点保障结论：

- **异常请求不影响其他用户**：非法 JSON、超长字段、非法 Unicode、未知会话 ID 均返回 4xx，服务保持健康；
- **多局游戏状态不串台**：3 局剧场 + 2 局实战营 + 2 局海龟汤并行运行，各自 `game_id/scenario_id/round_no/ask_count` 独立；
- **服务重启可恢复**：重启后健康检查 200、内存会话按预期清空、旧 ID 返回 404（前端提示重开）、新开局正常；
- **日志不记录隐私**：服务端日志仅记录方法/路径/状态码，不记录玩家姓名与自由文本；
- **前端不会无限等待**：所有 API 请求有 10s 超时；429/413/503 均返回明确 `detail`，前端可展示提示。

## 11. 安全基线规范

| 类别 | 规范 |
|---|---|
| 密钥管理 | 仓库不得包含 token/密码/私钥；`.env` 与密钥文件已 gitignore；`.env.example` 仅占位值；导出令牌等通过部署平台密钥注入 |
| 跨域 | 仅允许 `https://orionfy.github.io` 与本机开发端口；新增域名必须显式加入 `CORS_ORIGINS` |
| 输入校验 | 字段长度/枚举/格式校验；自由文本拒绝非法 Unicode；超长请求体 413；校验失败 422 且不回显输入 |
| 请求限制 | 每 IP 限流 + 创建会话独立限流 + 内存会话总量上限；健康检查豁免 |
| 错误处理 | 统一 JSON 错误结构；500 不泄露堆栈/内部路径；返回 `request_id` 供排障 |
| 生产收敛 | 关闭接口文档与调试接口；不暴露全部会话列表 |
| 日志隐私 | 不记录玩家姓名、自由对话、研究数据内容、导出令牌 |
| 依赖管理 | `requirements.txt` 范围约束 + `deploy/requirements.lock.txt` 验收环境精确版本 |
| 部署 | 后端仅监听回环地址，公网只经 HTTPS 隧道/反代暴露；容器部署信任转发头并启用 production |

## 12. 运维与故障处理

### 12.1 启动 / 重启

```powershell
# 首次准备（创建 venv 并安装依赖）
pwsh -File scripts/setup_backend.ps1

# 生产模式启动后端（仅本机回环，供隧道回源）
pwsh -File scripts/start_backend.ps1 -AppEnv production -TrustProxyHeaders

# 启动公网 HTTPS 隧道（输出 https://xxx.trycloudflare.com）
pwsh -File scripts/start_public_tunnel.ps1
```

```bash
# Linux / macOS
python3 -m venv theater-module/anti-fraud-game/.venv
theater-module/anti-fraud-game/.venv/bin/pip install -r theater-module/anti-fraud-game/requirements.txt
bash scripts/start_backend.sh 8000
```

重启：先停止占用 8000 端口的进程，再执行启动命令；隧道进程独立运行，后端重启期间公网地址不变，恢复后 `/api/health` 自动回到 200。

### 12.2 常见故障与处理

| 现象 | 原因 | 处理 |
|---|---|---|
| 前端全部模块提示"无法连接游戏服务器" | 后端未启动 / API 地址不对 / 页面 `file://` 直开 | 检查 `/api/health`；确认 `api-config.js` 或 `?api=` 指向；用静态 HTTP 服务打开 |
| 公网地址打不开 | 隧道进程退出（快速隧道域名随进程失效） | 重启隧道并同步 `api-config.js`，重新执行线上验收 |
| 浏览器 CORS 报错 | 前端来源不在白名单（新域名/自定义域名） | 更新 `CORS_ORIGINS` 后重启后端 |
| 请求频繁 429 | 触发每 IP 限流 | 按 `Retry-After` 等待；课堂演示可适当上调 `RATE_LIMIT_PER_MINUTE` |
| 创建会话 503 | 内存会话达到上限 | 等待 TTL 回收或重启后端；检查是否有异常脚本大量建局 |
| 旧对局提示不存在（404） | 会话已被 TTL 回收或后端重启 | 前端提示重新开始（预期行为） |
| 线上 Pages 为旧版本 | PR #6 尚未合并 / Pages 构建中 | 合并 PR 后等待约 1 分钟；执行 `verify_pages_live.py` 复验 |

### 12.3 监控与验收命令

```powershell
# 公网 HTTPS / 生产模式 / CORS（14 项）
.\theater-module\anti-fraud-game\.venv\Scripts\python.exe scripts\verify_public.py --base-url https://<公网地址>

# 四模块完整流程（本机或公网，78 项）
.\theater-module\anti-fraud-game\.venv\Scripts\python.exe scripts\e2e_full_flow.py --base-url https://<公网地址>

# 稳定性（28 项，自建独立进程）
.\theater-module\anti-fraud-game\.venv\Scripts\python.exe scripts\stability_check.py

# 线上 Pages 默认配置（25 项，真实浏览器）
.\theater-module\anti-fraud-game\.venv\Scripts\python.exe scripts\verify_pages_live.py
```

## 13. 与 C 组数据体系的联合部署规范

1. **同一进程部署**：C 组研究数据模块合并后随 FastAPI 应用一起启动，不新增服务、不新增端口；
2. **持久化目录**：`ARK_RESEARCH_DB` 指向持久卷（如 `/data/fanzha-ark/development.sqlite3`），不得位于静态网站公开目录；
3. **环境隔离**：`development` 与 `formal` 使用独立数据库，未经合规确认不开启 formal；
4. **密钥注入**：`ARK_RESEARCH_EXPORT_TOKEN` 只通过部署平台密钥/环境变量注入，禁止写入仓库、前端或 URL 参数；
5. **安全继承**：研究接口自动继承 B 组的 CORS、限流、请求体限制、统一错误与日志隐私策略；
6. **联合验证清单**：服务重启后 C 组数据可查询、授权导出可用、未授权导出被拒绝、拒绝同意后训练功能正常、训练事件只由业务接口产生。

---

# 第四部分　部署与团队协作协议

## 14. B组部署规范

### 14.1 环境变量

| 环境变量 | 说明 | 默认/建议 |
|---|---|---|
| `APP_ENV` | 运行环境 | 生产为 `production` |
| `HOST` / `PORT` | 监听地址/端口 | 隧道回源场景 `127.0.0.1:8000` |
| `CORS_ORIGINS` | 允许的前端来源 | `https://orionfy.github.io` + 本机开发端口 |
| `SESSION_TTL_SECONDS` | 会话闲置回收阈值 | 1800 |
| `CLEANUP_INTERVAL_SECONDS` | 会话清理周期 | 300 |
| `MAX_SESSIONS` | 内存会话总量上限 | 2000 |
| `RATE_LIMIT_PER_MINUTE` | 每 IP 每分钟请求上限 | 600 |
| `RATE_LIMIT_START_PER_MINUTE` | 每 IP 每分钟建局上限 | 30 |
| `RATE_LIMIT_BURST` | 令牌桶突发容量 | 120 |
| `MAX_REQUEST_BYTES` | 请求体大小上限 | 65536 |
| `TRUST_PROXY_HEADERS` | 反代后按真实客户端 IP 限流 | 隧道/反代后设为 `1` |
| `ENABLE_DOCS` | 接口文档开关 | production 默认关闭 |
| `ENABLE_DEBUG_ENDPOINTS` | 调试接口开关 | production 默认关闭 |
| `ARK_RESEARCH_DB` / `ARK_RESEARCH_MODE` / `ARK_RESEARCH_EXPORT_TOKEN` | C 组研究数据模块（合并后） | 持久卷 + 平台密钥注入 |

### 14.2 后端启动

```bash
cd theater-module/anti-fraud-game
python -m uvicorn api:app --host 127.0.0.1 --port 8000 \
  --proxy-headers --forwarded-allow-ips="*"
```

### 14.3 部署要求

- 必须使用 HTTPS（隧道或反代终止 TLS）；
- 后端仅监听回环地址，公网通过隧道/反代暴露，不直接开放 8000 端口；
- 配置数据库持久化目录或持久卷（C 组数据），且不得位于静态网站公开目录；
- 配置 `CORS_ORIGINS` 为实际前端域名，不保留通配符；
- 配置请求频率限制与会话总量上限，课堂演示前按人数评估上调；
- 生产环境设置 `APP_ENV=production`，关闭接口文档与调试接口；
- 不得在日志中输出匿名访问凭据、导出令牌或玩家自由文本；
- 当前游戏会话为内存存储，正式部署暂使用单 Worker；服务重启后需验证学习数据一致性；
- 合规及联调验收完成前不得开启 `formal` 模式。

### 14.4 永久部署方案（需人工账号）

| 方案 | 配置文件 | 人工操作 |
|---|---|---|
| Render（免运维） | `deploy/render.yaml` | 注册 Render → Blueprint 选择仓库 → 将分配域名写入 `api-config.js` |
| Docker（任意云主机） | `deploy/Dockerfile` | 提供服务器与（可选）域名，构建运行镜像 |
| Railway/Heroku 类 | `theater-module/anti-fraud-game/Procfile` | 注册平台并绑定仓库 |

当前已完成真实的公网 HTTPS 验收（快速隧道形态）；永久固定域名部署因需平台账号，本次未实际执行，属明确标注的人工操作项。

## 15. 各组协作职责

| 小组 | 主要职责 | 与 B 组协作内容 |
|---|---|---|
| A组 | 前端与项目统筹 | 从 B 组获取实际 API 地址；前端读取 `api-config.js` 的 `window.ARK_API_CONFIG.baseUrl`（或 C 组协议别名）；联调四模块加载、错误提示；不再使用 127.0.0.1 |
| B组 | 后端与部署 | 提供公网 HTTPS API、接口说明、CORS 要求、部署与稳定性说明；保障四模块后端运行 |
| C组 | 后端数据体系 | 研究数据接口与持久化；与 B 组共同验证服务重启后数据一致性、跨域、授权导出与生产安全 |
| D组 | 科研调研与分析 | 使用 B 组提供的架构说明、接口说明、真实运行截图、测试记录与稳定性结论制作答辩材料 |

### A组接线要求

- 前端统一从 `api-config.js` 读取后端地址，禁止在正式页面写死 `127.0.0.1`；
- 四个模块页面需在模块 `api.js` 之前加载 `api-config.js`（B 组已改好，合并后生效）；
- 收到 429/413/503/500 时展示明确错误提示，不把失败请求计入训练成果。

### C组接线要求

- `/api/research/*` 挂载在同一 FastAPI 应用，B 组负责生产部署、CORS、限流与持久化目录配置；
- 共同验证：服务重启后数据可查询、导出授权有效、训练事件只由业务接口产生；
- B 组不修改 C 组数据表结构、埋点逻辑与导出逻辑。

### D组接线要求

- 可直接引用 B 组提供的架构说明、接口总表、部署截图、四模块运行截图、稳定性与安全测试结论；
- 所有截图与技术结论均来自真实运行结果，不使用虚构数据；
- 汇报中涉及公网部署状态时，应如实说明"当前为临时隧道地址、永久域名待平台账号"。

## 16. 接口变更管理

为避免多组并行开发导致接口冲突，B 组承诺遵守以下约定：

1. 不擅自修改已确定的接口路径及公共字段（`game_id/battle_id/session_id` 等）；
2. 新增字段优先采用向后兼容方式（只增不改、不改变已有字段语义）；
3. 修改评分/结局/谜题等业务规则须由业务负责组确认，B 组不擅自改动；
4. 影响 A/C 组的接口变更须提前通知并在 PR 中说明；
5. 合并主分支前完成 `pytest` 回归与四模块 E2E 复跑；
6. 不提交数据库文件、真实用户记录、生产环境密钥；
7. 部署配置（API 地址、环境变量）变更时同步更新 `docs/DEPLOYMENT.md` 并通知 A/C 组。

## 17. 后续工作安排

| 日期 | 工作内容 |
|---|---|
| 12月7日 | 与 A/C 组确认接口与数据字段；B 组 API 地址与前端接线确认 |
| 12月9日 | B1 公网部署验收（已完成临时隧道形态；如有平台账号则切换永久域名） |
| 12月10日 | B2/B3/B4 联合验收：四模块完整流程、稳定性、安全检查；与 C 组验证数据持久化与重启一致性 |
| 12月10—12日 | 配合 A 组完成前后端联调与页面接入；提供技术证据给 D 组 |
| 12月12—13日 | 整理技术支撑材料，配合 A 组完成中期检查报告与系统提交 |
| 12月15日 | 答辩预演；准备演示环境与备用方案（本地演示/录屏） |
| 12月16日 | 中期答辩（暂定） |

## 18. 阶段性总结

截至2026年12月6日，B 组已完成后端公网部署、四大模块端到端联调、稳定性测试与基础部署安全加固的全部技术工作，并形成可复现的测试脚本与完整验收证据：

- **可公网运行**：真实 HTTPS 地址可直接访问，前端四模块不再依赖 127.0.0.1；
- **可完整演示**：四个模块均通过"开始 → 全流程 → 结束"验收，本机与公网各 78 项断言通过，真实浏览器 4/4 通过；
- **可稳定运行**：28 项稳定性测试通过，涵盖启动、重启、并发、非法请求、多局隔离、TTL 回收、限流与容量保护；
- **可安全部署**：密钥扫描 0 命中，CORS 白名单、请求限制、输入校验、统一错误处理与生产收敛均已实测；全量回归 76/76 通过。

当前阶段的主要边界：公网地址为临时隧道（永久域名需平台账号）、游戏会话仍为内存存储（持久化由 C 组负责）、单 Worker 限流（正式扩展需共享存储）。这些均已如实记录在验收文档中。

下一阶段重点为：合并 PR #6 并恢复线上最新前端、与 C 组完成数据持久化联合部署验证、在合规条件满足后开展小规模自愿用户测试，并配合 A/D 组完成中期检查材料与答辩准备。

---

**技术负责人：张滋茂竹**

**所属小组：B组**

**代码分支：** `b-group/backend-deploy`

**合并请求：** https://github.com/Orionfy/fanzha-ark/pull/6

**技术文档：**
- https://github.com/Orionfy/fanzha-ark/blob/b-group/backend-deploy/docs/B_GROUP_ACCEPTANCE.md
- https://github.com/Orionfy/fanzha-ark/blob/b-group/backend-deploy/docs/DEPLOYMENT.md
- https://github.com/Orionfy/fanzha-ark/blob/b-group/backend-deploy/docs/API_REFERENCE.md
- https://github.com/Orionfy/fanzha-ark/blob/b-group/backend-deploy/docs/TEST_REPORT.md

**版本状态：** 中期开发验收版，待跨组联合确认。
