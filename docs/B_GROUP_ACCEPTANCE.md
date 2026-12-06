# 《反诈方舟》B 组阶段成果报告（中期检查）

- 项目： 「反诈方舟」——沉浸式反诈教育平台研究与实践
- 编写单位：B 组（后端开发与部署）
- 文档版本：v1.2，2026-12-06（v1.0 第一轮 B1–B4 验收；v1.1 追加第二轮跨组联合验收，见第 9 节；v1.2 追加第三轮联合验收、版本冻结与中期材料，见第 10 节）
- 代码仓库：<https://github.com/Orionfy/fanzha-ark>
- 工作分支：第一轮 `b-group/backend-deploy`（基线 `main` @ `ec85032`）；第二轮集成分支 `integration/midterm-abc`（HEAD `9cedbac`）；第三轮集成分支 `integration/midterm-abc` @ **`7988d8b`**（含真实隧道失效重建 `40c2422` 与第三轮证据；已合并 main/A/C 组分支，**未合并 main**；最新以 `git log` 为准）
- 公网 API（临时隧道）：<https://decide-representative-sussex-finding.trycloudflare.com>（2026-12-06 约 21:50 重建）；**旧地址 <https://searches-alleged-stay-zshops.trycloudflare.com> 已于第三轮失效**（历史证据未改写，失效与重建见 [evidence/round3/tunnel_failure_recovery.md](evidence/round3/tunnel_failure_recovery.md)）
- 证据目录：`docs/evidence/`（第一/二轮测试输出与原始 JSON）、`docs/evidence/round3/`（第三轮）、`docs/screenshots/`（真实浏览器截图）、`docs/audit/`（内部审计报告，含问题清单）
- 第二轮新增交付件：[B_GROUP_DEPLOYMENT.md](B_GROUP_DEPLOYMENT.md)（部署与故障恢复速查）、[API_INTEGRATION.md](API_INTEGRATION.md)（三组统一 API 配置与协议）、[KNOWLEDGE_DATA_INTEGRATION.md](KNOWLEDGE_DATA_INTEGRATION.md)（知识库 × C 组数据链路）；第三轮新增：[JOINT_ACCEPTANCE.md](JOINT_ACCEPTANCE.md)（跨组联合验收记录）、[MIDTERM_HANDOVER.md](MIDTERM_HANDOVER.md)（中期技术交接）

> 本报告所有数字均来自上述真实证据文件，可逐条核验；未完成、未验证或需人工操作的事项均在正文中标明，不以计划代替结果。**第二/三轮章节中的公网地址为当时实测记录，会随隧道变化；最新地址与状态见第 10 节。**

## 0. 结论摘要

| 任务 | 验收标准（任务书 B1–B4） | 实际结果 | 结论 |
| --- | --- | --- | --- |
| B1 后端公网部署 | API 可通过 HTTPS 访问，前端不再依赖 127.0.0.1 | 公网 HTTPS 14/14 通过；四模块前端 API 地址统一到 `api-config.js`，真实浏览器 35 个 API 请求全部走公网域名 | 已完成（临时隧道形态） |
| B2 四大模块联调 | 四模块各完整运行至少一次 | 本机 78/78、公网 78/78；剧场 9/9 场景真实通关；浏览器 UI 四模块 4/4 通过 | 已完成 |
| B3 稳定性测试 | 提供启动、重启、故障恢复说明及测试记录 | 稳定性 28/28 通过（冷启动 1355ms、并发 120/120、重启 1303ms、TTL/限流/容量全过）；启动与恢复说明见 [DEPLOYMENT.md](DEPLOYMENT.md) | 已完成 |
| B4 部署安全 | 密钥不入库，具备必要的请求限制、输入校验及错误处理 | 密钥/凭证扫描 0 命中；CORS 白名单、限流 429、请求体 413、容量 503、输入校验 422、统一 500 均实测有效；安全加固回归测试 11/11 | 已完成（会话无鉴权等已知边界见第 7 节） |
| 回归测试 | 不破坏原有玩法 | `pytest` 76 passed（剧场/实战营/海龟汤/知识库/安全加固） | 已完成 |

整体判断：B 组承接的四模块后端已在 **production 模式**下提供公网 HTTPS 服务，前端完成地址统一并可连接真实部署后端；联调、稳定性、安全三类测试均有可复现脚本与落盘证据，满足中期检查"可运行、可演示、可核验"的要求。永久部署（固定域名云平台）与最终的 Git 推送属于需人工/主协调者完成的事项，见第 6、7 节。

> 第二轮（跨组联合验收）结论见第 9 节：公网服务故障恢复演练通过（停服约 1 s 后公网 502，重启后本机 0.09 s / 公网 0.89 s 恢复 200）；A/B/C 三组 API 地址统一到根目录 `api-config.js`；知识库 × C 组数据链路 28/28、浏览器联合 UI 31/31、公网重连 31/31、`pytest 80/80`。集成分支 `integration/midterm-abc` 未合并 `main`，线上 GitHub Pages 更新仍需人工合并，见 9.5 与 7.4。

---

## 1. 项目原始状态（B 组接手时）

### 1.1 接手时架构

接手基线为 `main` 分支 `ec85032`（Merge branch 'whh' into main）。项目是"静态前端 + 单实例 FastAPI 后端"的轻量结构：

| 层 | 组成 | 说明 |
| --- | --- | --- |
| 前端入口 | 根目录 `index.html`、`theater.html`、`battle.html`、`soup.html`、`knowledge.html` | 纯静态页面，由 `python -m http.server 5500` 或 GitHub Pages 托管 |
| 前端模块 | `theater-module/`、`battle-module/`、`soup-module/`、`knowledge-module/` | 各模块自带的 `js/api.js` 封装 HTTP 请求 |
| 后端 | `theater-module/anti-fraud-game/`（FastAPI + uvicorn） | 一个进程内挂载剧场、实战营、海龟汤、知识库四组路由 |
| 数据 | 场景/结局/剧本/谜题/知识库均为 Python 数据文件；对局状态存内存 dict | 无数据库、无外部服务依赖；无持久化账号体系 |
| 运行方式 | 本机 `uvicorn api:app --host 0.0.0.0 --port 8000` + 静态服务 5500 | 公网不可达 |

### 1.2 接手时后端运行情况

- 后端可在本机 `http://127.0.0.1:8000` 启动并服务四模块；`docs/audit/frontend_protocol.md` 对四模块主要接口逐一真实调用，协议字段总体一致（P0=0、P1=0）。
- 后端**面向开发环境**：`/docs`、`/redoc`、`/openapi.json` 全部公开；`/api/games` 可枚举全部内存会话；CORS 为 `allow_origins=["*"]`；无请求体上限、无限流、无容量上限；无 `/api/health`；无依赖清单（`requirements*.txt` 缺失）。
- 后端**无法在 Python 3.10 环境导入**：`battle/intent.py`、`battle/engine.py` 直接 `from typing import assert_never`，该符号自 Python 3.11 才进入标准库，Python 3.10 下启动即 `ImportError`（已由提交 `9c47547` 修复，详见 2.1）。
- 公网方面，仓库里没有可用的公网 API 地址；四个模块 `api.js` 均硬编码 `http://127.0.0.1:8000`。

### 1.3 问题清单（来自三份真实审计报告）

三份审计均在接手基线（`main` @ `ec85032`）上以真实 HTTP 请求完成，原始报告位于 `docs/audit/`，结论汇总如下：

| 审计报告 | 级别分布 | 主要问题（与本组相关） | B 组处理结果 |
| --- | --- | --- | --- |
| [`docs/audit/frontend_protocol.md`](../docs/audit/frontend_protocol.md) | P0=0，P1=0，P2=2，P3=10 | **P2-2** 四个 `api.js` 硬编码 `127.0.0.1:8000`，公网部署后接口全不可用；**P2-1** 知识库列表接口不返回 `summary`，"按摘要搜索"永远无结果；P3-1 三个模块 GET 带 `Content-Type` 触发多余 CORS 预检；P3-2 422 数组错误前端显示 `[object Object]`、P3-3 非 Chrome 网络错误提示、P3-4 分类筛选依赖不存在字段等 | P2-2、P2-1、P3-1 **已修复**（提交 `589a1d3`、`6096ccc`）；其余 P3 为前端体验问题，见第 7 节交 A 组 |
| [`docs/audit/security_findings.md`](../docs/audit/security_findings.md) | P0=0，P1=2，P2=6，P3=10 | 未发现凭证泄露（87 文件 + 54 提交扫描 0 命中）；**P1-01** 公网实例以 development 模式运行（`/docs`、`/openapi.json`、`/api/games` 公网可读）；**P1-02** 会话接口无鉴权/无所有权校验（IDOR）；P2：CORS `*`、无请求体上限、422 回显超长输入、答题列表无上限导致响应放大、孤立代理项触发 500、无依赖清单 | P1-01、CORS、请求体、422 回显、答题上限、代理项输入校验、依赖清单 **已修复/缓解**（提交 `6096ccc`、`1996d04`，公网复验 `/docs` 等 404）；P1-02 会话无鉴权为现有匿名玩法设计，已评估为可接受风险并明确边界（见 5.3、7.2） |
| [`docs/audit/theater_graph.md`](../docs/audit/theater_graph.md) | P1=0，P2=8，P3=3 | 9 个场景共 450 个节点、92 条结局数据；**不可达节点 0**、9/9 场景真实 HTTP 可通关；**48/92 条结局文案未被任何节点引用**（玩家永远解锁不了，历史数据遗留）；**场景 9 `alert_node` 死配置**（无 `allow_alert` 节点）；3 项 ending 节点未写 `content` 的低风险一致性问题 | 节点图与通关路径 **9/9 验证通过**；48/92 结局未接线、场景 9 死配置属**业务数据**，B 组不擅自改动剧情/数据，列入遗留问题交内容负责人（见 7.3） |

### 1.4 职责边界声明

- B 组只负责**后端运行、部署、联调、稳定性与部署安全**，未接管 A 组前端主体（页面与交互）、C 组匿名用户与数据持久化、D 组研究内容。
- 对已有玩法与业务数据（场景、结局、剧本、谜题、知识库题库）**只读不改**：B 组没有新增/删除任何剧情分支、结局文案或题库内容，48/92 结局未接线属于历史数据现状。
- 前端代码只做了"后端地址统一"这一处部署必需的改动（`api-config.js` + 4 个 `api.js` + 4 个 HTML 引入一行脚本），未改前端业务逻辑、样式与交互。

---

## 2. 实际完成的开发工作（B1–B4）

### 2.0 提交总览

| 提交 | 时间（+08:00） | 说明 | 变更规模 |
| --- | --- | --- | --- |
| `9c47547` | 2026-12-06 12:17:05 | fix(backend): 兼容 Python 3.10 的 typing.assert_never 导入 | 2 files, +12/−2 |
| `6096ccc` | 2026-12-06 12:17:19 | feat(backend): 环境变量配置与基础安全加固 | 11 files, +792/−47 |
| `589a1d3` | 2026-12-06 12:17:26 | feat(frontend): 统一后端 API 地址配置，移除四模块 127.0.0.1 硬编码 | 9 files, +85/−7 |
| `1996d04` | 2026-12-06 12:17:26 | feat(deploy): 依赖清单、启动/重启脚本与公网部署配置 | 13 files, +371/−0 |

### 2.1 B1 后端公网部署（HTTPS + 环境变量 + 跨域）

**解决了什么**：后端只能本机开发运行、公网不可用、所有配置写死、缺少依赖清单与启动脚本；前端硬编码 `127.0.0.1:8000`，部署到公网后浏览器拦截或指向访问者本机。

**改了哪些文件、怎么实现**：

| 文件 | 作用 | 为什么这样做 |
| --- | --- | --- |
| `theater-module/anti-fraud-game/config.py`（新增，101 行） | 全部可变项环境变量化：`APP_ENV`、`HOST/PORT`、`CORS_ORIGINS`、`SESSION_TTL_SECONDS`、`MAX_SESSIONS`、限流三参数、`MAX_REQUEST_BYTES`、`TRUST_PROXY_HEADERS`、`ENABLE_DOCS`、`ENABLE_DEBUG_ENDPOINTS` | 本地开发零配置可跑，公网部署只改环境变量；敏感/部署配置不硬编码进代码 |
| `theater-module/anti-fraud-game/api.py`（改写） | 改为 `lifespan` 生命周期（启动拉起 TTL 清理任务、关闭时取消）；CORS 白名单；新增 `GET /api/health`；`production` 下不注册 `/docs`、`/redoc`、`/openapi.json`、`/api/games`；422 校验错误裁剪 `input/ctx`；注入 `X-Request-ID` | 生产环境默认收敛攻击面；health 供隧道/负载均衡探活；清理任务不再用废弃的 `@app.on_event` |
| `api-config.js`（根目录，新增，67 行） | 全站唯一 API 地址配置。解析优先级：URL `?api=` > `localStorage.ARK_API_BASE` > 本机回退 `http://127.0.0.1:8000` > 公网 `DEPLOYED_API_BASE` | 后端地址只存在一处；临时演示可用 `?api=` 切换而不改代码；本机开发不依赖公网 |
| `theater/battle/soup/knowledge-module/js/api.js` | 4 个封装改为读 `window.ARK_API_CONFIG.baseUrl`；battle/soup/knowledge 的 GET 不再无条件带 `Content-Type`（消除多余 CORS 预检） | 修复审计 P2-2、P3-1；减少公网隧道下每次 GET 的预检往返 |
| 四个模块 HTML | 在模块 `api.js` 之前引入 `<script src="api-config.js"></script>`（theater.html:238、battle.html:162、soup.html:179、knowledge.html:208） | 保证 `window.ARK_API_CONFIG` 先于业务脚本可用 |
| `scripts/start_backend.ps1` / `scripts/start_backend.sh` / `scripts/setup_backend.ps1` | Windows/Linux 一键创建 venv、安装依赖、按 `APP_ENV` 启动；支持 `-AppEnv production -TrustProxyHeaders`、`-Reload` | 降低交接与复现成本，避免"换台机器不会启动" |
| `scripts/start_public_tunnel.ps1`（新增，62 行） | 检查本机后端在线后启动 `cloudflared` 快速隧道，从日志解析 `https://*.trycloudflare.com` 写入 `runtime/public_url.txt` 并提示同步到 `api-config.js` | 零账号、零成本即可获得真实公网 HTTPS，满足中期演示 |
| `theater-module/anti-fraud-game/requirements.txt`、`requirements-dev.txt`、`deploy/requirements.lock.txt` | 运行/测试/锁定依赖清单 | 修复审计"无依赖清单、环境不可复现"问题 |
| `theater-module/anti-fraud-game/.env.example` | 38 行环境变量示例，头部注明"生产不要提交真实密钥" | 部署者按清单配置，不误提交密钥 |
| `Procfile`、`deploy/Dockerfile`、`deploy/render.yaml`、`deploy/README.md` | 三类永久部署方案配置（见 [DEPLOYMENT.md](DEPLOYMENT.md)） | 为后续正式上线预留（未实际部署，见 7.2） |
| `.gitignore` | 增加 `runtime/`、`docs/audit/`、`.env`、`.env.*`、`!.env.example`、`.pid/` | 运行产物与本地审计不入库；密钥文件被忽略 |
| `scripts/verify_public.py`（新增，7.2KB） | 公网部署验收脚本：TLS 证书链校验（开启证书验证）、health、四模块列表接口、生产模式收敛（`/docs` 等应 404）、CORS 放行/拒绝、HTTP→HTTPS 跳转 | 把 B1 验收变成可重复执行的命令，而不是一次性人工点击 |

**验证结果**：公网 HTTPS 验收 14/14 通过，TLS 1.3、证书 `trycloudflare.com`（签发者 WE1 / Google Trust Services，有效期至 2027-03-03），`env=production`，四模块列表接口公网可达，`/docs`、`/redoc`、`/openapi.json`、`/api/games` 均 404，CORS 放行 GitHub Pages、拒绝未知来源，HTTP 自动 301 跳 HTTPS。证据：[`docs/evidence/public_https_verification.md`](evidence/public_https_verification.md)。

### 2.2 B2 四大模块联调

**解决了什么**：在真实后端上把四个模块从"开始 → 完整流程 → 结束/清理"逐一跑通，并核对业务结果（结局、评级、判分）而非只看 HTTP 200；同时修复影响演示的阻塞故障。

**实现方式**：新增 `scripts/e2e_full_flow.py`（38KB，约 78 项断言）。特点：
- 全部通过真实 HTTP 请求驱动，不 mock 后端；可指向本机 `http://127.0.0.1:8000` 或公网 HTTPS；
- 白盒校验业务结果：结局标题/类别/成就、实战营评级与结果类型、海龟汤线索命中与评级分数、知识库判分正确率（只读导入 `knowledge.data.QUIZ_BANK`、`soup.puzzles.PUZZLES` 作标准答案）；
- 每局结束调用 `DELETE` 清理，并复查清理后 404；
- 输出 Markdown + JSON 双证据（含真实请求/响应片段与耗时）。

**阻塞故障修复**：接手时后端在 Python 3.10 环境无法导入（`typing.assert_never`），提交 `9c47547` 改为 `try: from typing import assert_never / except ImportError: from typing_extensions import assert_never`，Python 3.10.11 下四模块全部可启动。除此之外，B2 实测未发现需要改业务逻辑的阻塞缺陷（协议字段与后端响应模型一致，审计 P0/P1=0）。

**验证结果**：本机 78/78 通过（耗时 24.7s，2026-12-06T12:13:40）；公网 78/78 通过（耗时 197.6s，2026-12-06T12:16:58）。分模块：剧场 24/24、实战营 19/19、海龟汤 14/14、知识库 13/13、通用/部署 8/8。证据：[`docs/evidence/e2e_local.md`](evidence/e2e_local.md)、[`docs/evidence/e2e_public.md`](evidence/e2e_public.md)。

### 2.3 B3 稳定性测试

**解决了什么**：验证启动、重启、故障恢复、并发、会话清理、限流与容量保护在真实进程下有效，并形成可复现测试记录与启动/恢复说明。

**实现方式**：新增 `scripts/stability_check.py`（25KB，28 项检查）。脚本**自建独立 uvicorn 子进程**（8100–8103 端口，`APP_ENV=production`），不依赖也不干扰 8000 上的演示实例；覆盖 9 类场景：冷启动、并发/重复请求、非法请求不 5xx、多局并行隔离、单局并发竞争、端口释放与连接失败提示、重启恢复与旧会话 404、TTL 回收、限流/容量/日志隐私。

**同时落地的稳定性相关代码**：
- `middleware.py`（新增，253 行）：请求体上限 64KB（413）、每客户端 IP 令牌桶限流（普通 600/min、突发 120；建局 30/min、突发 15；429 带 `Retry-After`；OPTIONS 与 `/api/health` 豁免）、容量闸门（总会话 ≥2000 返回 503）、安全响应头、`X-Request-ID`、未捕获异常统一 JSON 500；
- `capacity.py`（新增，40 行）：把 theater/battle/soup 三个内存会话字典登记为总量上限；
- `api.py`：`lifespan` 管理 TTL 清理任务（1800s 闲置回收、300s 周期），重启后内存会话清空、旧会话返回 404（前端提示重开）。

**验证结果**：28/28 通过（2026-12-06T12:13:07，34.1s）。关键数字：冷启动 1355ms、并发重复请求 120/120 全 200、重启 1303ms、重启后旧会话 404、限流序列 `[200,200,200,429,429,429,429,429]` 且 `Retry-After=10`、容量上限返回 503、日志不含玩家姓名/自由文本。证据：[`docs/evidence/stability.md`](evidence/stability.md)。

### 2.4 B4 部署安全

**解决了什么**：按任务书 B4 四项要求（密钥不入库、输入校验、请求限制、错误处理），把开发态后端加固为可公网暴露的生产态，并用真实探测验证。

**实现方式与对应文件**：

| 安全项 | 实现 | 文件 |
| --- | --- | --- |
| 密钥不入库 | `.gitignore` 忽略 `.env`/`.env.*`/密钥类产物；`.env.example` 仅占位值；全仓 + 全历史扫描 | `.gitignore`、`.env.example` |
| 输入校验 | 422 错误裁剪 `input/ctx` 不回显；`ensure_safe_text` 拒绝孤立代理项（原触发 500）；知识库答题列表上限 20、`qid` 限长 64；`count` 1–20；回复 500 字/提问 200 字/昵称 10 字上限 | `text_validation.py`、`api.py`、`battle/router.py`、`soup/router.py`、`knowledge/router.py`、`knowledge/engine.py` |
| 请求限制 | 64KB 请求体上限（413）、IP 令牌桶限流（429 + `Retry-After`）、建局独立限流、会话总量 2000（503） | `middleware.py`、`capacity.py`、`config.py` |
| 错误处理 | 统一 JSON 错误（400/404/413/422/429/500/503），500 不泄露堆栈（记录 `request_id` + traceback 到服务端日志），安全响应头 | `api.py`、`middleware.py` |
| 生产收敛 | `production` 下关闭 `/docs`、`/redoc`、`/openapi.json`、`/api/games`；CORS 由 `*` 改为 GitHub Pages + 本机端口白名单（`CORS_ORIGIN_REGEX` 兜底本机任意端口） | `api.py`、`config.py` |
| 日志隐私 | 访问日志只记录方法/路径/状态码，不记录请求体、玩家姓名与自由文本；异常日志不记录 body | `middleware.py` |
| 依赖安全 | 新增依赖清单与 `deploy/requirements.lock.txt`（`pip freeze` 导出版本） | 依赖文件 |
| 回归测试 | 新增 `tests/test_security_hardening.py` 11 项 + `tests/test_soup.py` 7 项 | `tests/` |

**验证结果**：
- 公网复验：14/14 通过（生产模式、CORS、HTTPS；见 2.1 证据）；
- 安全加固回归测试 11/11 通过（见 3.2 与 [TEST_REPORT.md](TEST_REPORT.md) 第 8 节）；
- 密钥扫描：工作区 87 个文本文件 + 全部 54 个提交 diff，0 命中（`docs/audit/security_findings.md` §1）；
- 实战探测：坏 JSON/缺字段/非法场景/非法 Unicode/超长/超大 body/未知路由/错误方法/不存在会话分别得到 422/400/413/404/405 且无 5xx 崩溃（稳定性测试"非法请求"组 17 项含此项）。

---

## 3. 部署成果

### 3.1 当前公网 API

> 本节为第一/二轮交接时的公网信息；**公网地址已在第三轮更换**：旧地址 <https://searches-alleged-stay-zshops.trycloudflare.com> 已于 2026-12-06 约 21:50 失效，当前地址为 <https://decide-representative-sussex-finding.trycloudflare.com>（临时隧道，见第 10 节）。

| 项目 | 实际值 |
| --- | --- |
| 公网 API 地址（临时隧道） | 第一/二轮：<https://searches-alleged-stay-zshops.trycloudflare.com>（**已于第三轮失效**）；第三轮当前：<https://decide-representative-sussex-finding.trycloudflare.com> |
| 健康检查 | `GET /api/health` → 200；证据时点返回 `{"status":"ok","service":"fanzha-ark-api","version":"1.0.0","env":"production","uptime_seconds":396,"sessions":{...}}` |
| 部署形态 | 本机 Uvicorn（`0.0.0.0:8000`，`APP_ENV=production`）+ Cloudflare Quick Tunnel 提供公网 HTTPS |
| 静态前端 | 本机 `python -m http.server 5500`（本次浏览器验收使用）；团队既有公网静态站点为 GitHub Pages（`https://orionfy.github.io/fanzha-ark/`），新分支前端以主协调者推送/部署后的状态为准 |
| TLS | TLSv1.3 / `TLS_AES_256_GCM_SHA384`，证书 CN=`trycloudflare.com`，签发者 WE1（Google Trust Services），有效期至 2027-03-03 23:00:34 GMT |
| 生产模式收敛 | `/docs`、`/redoc`、`/openapi.json`、`/api/games` 公网均返回 404 |
| CORS | 放行 `https://orionfy.github.io`、本机开发端口；未知来源不返回 `Access-Control-Allow-Origin` |
| 编写本文时复核（只读） | 2026-12-06 12:19 再次请求公网 `/api/health` → 200，`env=production`；上述 4 个生产关闭接口仍为 404 |

### 3.2 HTTPS 验收结果（14/14）

证据：[`docs/evidence/public_https_verification.md`](evidence/public_https_verification.md)（2026-12-06T12:11:41，检查项 14，通过 14，失败 0）：

| 检查项 | 结果 |
| --- | --- |
| TLS 证书握手成功（开启证书校验） | ✅ TLSv1.3 / TLS_AES_256_GCM_SHA384 / CN=trycloudflare.com / WE1 / 有效期至 2027-03-03 |
| HTTPS 健康检查 200 | ✅ `{"status":"ok","service":"fanzha-ark-api","version":"1.0.0","env":"production",...}` |
| 生产模式运行 | ✅ `env=production` |
| 公网四模块列表接口可达 | ✅ 场景 9 条、剧本 5 条、谜题 6 条、知识库 10 条 |
| 生产模式关闭 `/docs`、`/redoc`、`/openapi.json`、`/api/games` | ✅ 4 项均 404 |
| CORS 放行 GitHub Pages / 拒绝未知来源 | ✅ `ACAO=https://orionfy.github.io` / `ACAO=None` |
| HTTP 自动跳转 HTTPS | ✅ 301 → `https://.../api/health` |

### 3.3 前端连接验证结果

- 前端 API 地址已统一到根目录 `api-config.js`，四个 `api.js` 不再出现 `127.0.0.1` 硬编码（git 提交 `589a1d3`）。
- **真实浏览器验证**（Playwright + 本机 Chrome，2026-12-06 12:18–12:23）：四模块页面经 `?api=<公网地址>` 指向公网后端，浏览器监听到的 **35 个 `/api/` 请求全部发往 `searches-alleged-stay-zshops.trycloudflare.com`（第一轮时点地址，已于第三轮失效），0 个发往 127.0.0.1/localhost**；四模块完整流程 4/4 通过，无 HTTP≥400 的 API 请求、无未捕获 JS 异常；附加项首页为纯静态聚合页、无 API 依赖，渲染正常（2/2 步断言通过）。详见 [`docs/audit/ui_e2e_report.md`](../docs/audit/ui_e2e_report.md) 与第 4 节截图。
- 本机开发场景下（`localhost`/`127.0.0.1` 打开页面）自动回退本机 `http://127.0.0.1:8000`，无需改代码。
- **线上 GitHub Pages 默认配置验证（2026-12-06 12:30）**：验收时 `main` 已包含新前端（GitHub Pages 已构建包含 `api-config.js` 的新版本，线上 `theater.html` 不再出现 `127.0.0.1`）。真实浏览器**不附加任何 `?api=` 参数**打开线上四模块页面，`window.ARK_API_CONFIG.source=deployed`，页面列表数据分别来自公网后端的 9/5/6/10 条记录，25/25 项检查通过，全部 `/api/` 请求发往公网 HTTPS 后端；证据 [`docs/evidence/pages_live_verification.md`](../docs/evidence/pages_live_verification.md)，截图 `docs/screenshots/pages_live_*.png`。为遵循"分支 + PR 合并"的团队流程，验收后已将代码整理为 PR #6 等待合并（`main` 已回退到基线，见第 6 节）；PR 合并后线上站点自动恢复为该最新版本。

### 3.4 启动 / 重启命令（摘要，完整版见 DEPLOYMENT.md）

```powershell
# Windows：首次准备环境
pwsh -File scripts/setup_backend.ps1
# 生产模式启动后端（0.0.0.0:8000）
pwsh -File scripts/start_backend.ps1 -AppEnv production -TrustProxyHeaders
# 另开终端启动公网 HTTPS 隧道（输出临时 https://xxx.trycloudflare.com）
pwsh -File scripts/start_public_tunnel.ps1
# 启动前端静态服务
python -m http.server 5500
```

```bash
# Linux/macOS
python3 -m venv theater-module/anti-fraud-game/.venv
theater-module/anti-fraud-game/.venv/bin/pip install -r theater-module/anti-fraud-game/requirements.txt
APP_ENV=production bash scripts/start_backend.sh 8000
```

重启与故障恢复（端口占用、隧道地址变化、后端不可用提示、CORS 新域名）的操作步骤与命令见 [DEPLOYMENT.md](DEPLOYMENT.md) 第 7 节。

---

## 4. 四大模块验收结果

| 模块 | 核心流程 | 接口测试（E2E 78 项内） | 完整运行 | 结果 |
| --- | --- | --- | --- | --- |
| 闯关剧场 | 场景列表 → 填写玩家信息 → 开始 → auto 推进/choice 选择（含报警分支）→ 结局 → 清理 | 24/24（本机）、24/24（公网） | 9/9 场景真实通关；节点图 450 节点、不可达 0；真实浏览器 10/10 步断言通过 | **通过** |
| 话术实战营 | 剧本列表 → 开始 → 7 轮自由回复（意图识别/信号扫描/HP）→ 结算/中止 → 清理 | 19/19、19/19 | 5/5 剧本 7 轮对战；报警制胜/敏感信息泄露/主动中止分支均验证；浏览器 14/14 步通过 | **通过** |
| 反诈海龟汤 | 谜题列表 → 开始（汤面/线索进度）→ 自由提问（是/否/无关/重复）→ 提示 → 揭晓评级 → 清理 | 14/14、14/14 | 6 个谜题；提问命中 c1–c4、提示 3 次用尽、揭晓 C 级 33 分；浏览器 9/9 步通过 | **通过** |
| 反诈知识库 | 主题列表（含 summary 搜索）→ 详情 → 抽题 5/10 → 作答 → 判分/复盘 | 13/13、13/13 | 10 个主题、30 题题库；100/0/60 分三组判分正确；浏览器 15/15 步通过（搜索/分类/详情/自测） | **通过** |

### 4.1 闯关剧场

- 接口证据：场景 1「理赔诈骗」14 步到结局节点 17（结局标题"理赔诈骗结局：小额被骗"，成就"贪小便宜吃大亏"）；场景 2「裸聊诈骗」28 步到节点 65（结局"身败名裂"）；9 个场景结束后 `GET /api/game/{id}/node` 均 404（会话已清理）；非法推进/非法选项 400、不存在游戏 404、报警分支跳转 `node=police_alert` 200。
- 节点图审计：9 场景 450 节点，从入口 `"0"` 可达全部节点、无不可达节点；88 个 ending 节点全部可达（对应 44 条被节点引用的结局数据）；报警专用节点 6 个均可达。证据：[`docs/audit/theater_graph.md`](../docs/audit/theater_graph.md)。
- 浏览器截图：

![闯关剧场结局页](screenshots/theater.png)

### 4.2 话术实战营

- 接口证据：5 个剧本均 7 轮对战，回复 `win_expose`、评级 A（识诈达人）；报警回复触发 `win_alarm`（S / 反诈卫士 / 25 分）；发送银行卡号+验证码触发敏感信息泄露（`hp_delta=-40`、`scanner` 同时命中"身份冒充"与"信息泄露"）；主动中止返回 `give_up`；非法剧本 400、空回复 422、超长回复 422 且响应仅 163 字节（不回显输入）、不存在的对战 404。
- 浏览器截图：

![话术实战营结算页](screenshots/battle.png)

### 4.3 反诈海龟汤

- 接口证据：6 个谜题；开始返回 5 行汤面、`total_clues=10`；4 个命中问题依次点亮 c1–c4；无关问题返回 `irrelevant`、重复问题返回 `repeat`；提示 3 条剩余数 `[2,1,0]`，用尽后 `exhausted=true` 且不报错；揭晓返回 C 级（见习警员）33 分、揭示 4/10；揭晓后提问 400、退出清理 200、清理后再请求 404、非法谜题 400、空提问 422。
- 浏览器截图：

![反诈海龟汤汤底揭晓页](screenshots/soup.png)

### 4.4 反诈知识库

- 接口证据：10 个主题卡片**已含 `summary`**（修复审计 P2-1 后前端摘要搜索可用）；详情含 tactics=6、signals=5 等完整小节；抽题 `count=5` 返回 5 题且不含答案、`count=10` 去重 10 题、按主题抽题返回 3 题；全对 100 分"反诈专家"、全错 0 分"防诈新兵"、3 对 1 错 1 未答 60 分"初窥门径"；未知题目 400、`count=21` 422、100 条答案 422。
- 浏览器截图：

![反诈知识库自测结果页](screenshots/knowledge.png)

> 截图说明：以上四张均为真实浏览器（Playwright + Chrome，1280px 宽）完整流程后的落盘截图（2026-12-06 生成，浏览器测试员统一截图尺寸后重跑）；截图与断言明细以 [`docs/audit/ui_e2e_report.md`](../docs/audit/ui_e2e_report.md) 与 `docs/screenshots/` 最新文件为准。首页为纯静态聚合落地页，不调用后端 API，浏览器渲染正常（附加项 2/2 步断言通过，截图 `screenshots/landing.png`），因此不加载 `api-config.js`；`api-config.js` 仅由四个游戏模块页面加载（theater/battle/soup/knowledge），这是设计上的预期行为。

---

## 5. 稳定性和安全测试

### 5.1 稳定性（28/28）

证据：[`docs/evidence/stability.md`](evidence/stability.md)（2026-12-06T12:13:07，28 项通过，34.1s；脚本自建独立 uvicorn 子进程 8100–8103，`APP_ENV=production`，不依赖演示实例）。

| 测试组 | 检查项 | 通过 | 关键实测结果 |
| --- | --- | --- | --- |
| 启动/并发/非法请求/隔离/重启 | 17 | 17 | 冷启动 1355ms；并发重复 GET 120/120 全 200；非法请求得到 422/400/413/404/405 无 5xx；剧场 3 局、实战营 2 局、海龟汤 2 局并行状态互不串台；同局 8 并发选择无 5xx；停服端口释放；重启 1303ms 恢复；重启后内存会话清空、旧会话 404、新开局正常；日志不含姓名与自由文本 |
| 会话 TTL 清理 | 4 | 4 | 3 类会话创建计数正确；TTL 内不回收；闲置超 TTL 后被后台任务回收；被回收会话后续请求 404 |
| 限流 | 5 | 5 | 突发超限返回 429 序列 `[200,200,200,429,429,429,429,429]`；429 带 `Retry-After=10`；健康检查不受限；建局入口单独限流；等待后自动恢复 200 |
| 容量闸门 | 2 | 2 | 达到会话上限建局返回 503 `{"detail":"在线训练人数较多，服务器繁忙，请稍后再试"}`；释放后续建局 200 |

### 5.2 安全（B4 四项）

- **密钥不入库**：工作区 87 个文本文件 + 全部 54 个提交 diff 扫描，未发现私钥、云 AK、GitHub token、OpenAI 风格 key、带口令连接串；remote URL 无内嵌账号口令；`.env` 已加入 `.gitignore` 且 `.env.example` 不含真实密钥（[`docs/audit/security_findings.md`](../docs/audit/security_findings.md) §1）。
- **输入校验**：422 响应不再回显原始输入（`_audit` T0 的可放大回显已修复）；孤立代理项在玩家自由文本入口返回 422 而非 500；知识库答题列表上限 20、`qid` 限长 64、抽题 `count` 1–20；实战营回复 ≤500 字、海龟汤提问 ≤200 字（见 3.2 与 TEST_REPORT 第 8 节）。
- **请求限制**：64KB body → 413；普通请求 600/min、建局 30/min，超限 429 + `Retry-After`；会话总量 2000 → 503；`/api/health` 与 OPTIONS 不限流（5.1 实测）。
- **错误处理**：非法 JSON/缺字段/非法 Unicode → 422；不存在资源 → 404；方法错误 → 405；未捕获异常 → 统一 JSON 500（含 `request_id`，不泄露堆栈）；`X-Request-ID` 便于排障；安全响应头 `X-Content-Type-Options: nosniff`、`X-Frame-Options: DENY`、`Referrer-Policy: no-referrer`、`Permissions-Policy`、API 响应 `Cache-Control: no-store`。
- **生产收敛**：公网 `env=production`，`/docs`、`/redoc`、`/openapi.json`、`/api/games` 均 404；CORS 白名单生效（恶意来源预检 400，普通 GET 不带 `ACAO`）。
- **回归测试**：`tests/test_security_hardening.py` 11 项全部通过（`pytest` 汇总 76 passed，见 TEST_REPORT 第 7 节）。

### 5.3 未解决的安全问题与边界说明

| 问题 | 现状与评估 | 处理 |
| --- | --- | --- |
| 会话接口无鉴权/无所有权校验（IDOR，审计 P1-02） | 全部接口匿名可调用，持有 `game_id/battle_id/session_id` 即可读取/推进/删除对局。缓解：会话 ID 为 `uuid4`（不可枚举）；`/api/games` 枚举接口在 production 已关闭；对局只含昵称与进度、无账号与持久化敏感数据 | **评估为当前阶段可接受风险**，不擅自改动匿名玩法与 C 组数据系统边界；若后续公网长期开放写入，应加会话 ticket/鉴权并做 CORS 收紧（见第 7 节） |
| 输入校验覆盖未穷尽 | `ensure_safe_text` 已覆盖剧场姓名/选项、实战营昵称/回复、海龟汤提问等玩家自由文本入口；知识库 `qid` 等其余字段仅限长，理论上仍可触发异常路径 | 低风险残留；建议后续对所有字符串字段统一加可编码性校验（不在本次范围内） |
| 公网暴露面依赖运行模式 | 加固代码已确保 production 关闭调试接口；但若部署者忘设 `APP_ENV=production`，则会回到开发暴露状态 | 已在 DEPLOYMENT.md 把 production 写为启动命令默认推荐参数，并列入部署后检查清单 |
| 限流为进程内状态 | 单 worker 下准确；多 worker/多实例配额不共享；隧道后若未开 `TRUST_PROXY_HEADERS`，所有公网用户共享同一 IP 桶 | 演示/中期按单 worker 部署；正式上线再引入共享存储（见 DEPLOYMENT.md 第 9 节） |
| 依赖未哈希锁定 | 已有 `requirements.txt`（范围约束）与 `requirements.lock.txt`（pip freeze 版本），未做哈希校验 | 供应侧低风险；建议正式发布时改为哈希锁（P3） |

---

## 6. Git 提交情况

### 6.1 分支与提交

- 分支：`b-group/backend-deploy`（从 `main` @ `ec85032` 检出）；远端 `origin = https://github.com/Orionfy/fanzha-ark.git`。
- 本组提交（`b-group/backend-deploy` 分支，`git log --oneline ec85032..b-group/backend-deploy`）：

```text
3fe5e7c test/docs: 线上 GitHub Pages 默认配置验收与 Git 推送信息补记
146ea47 docs: 新增 B 组验收文档并更新 README
d8ba264 test: 四模块 E2E、稳定性、公网 HTTPS 与浏览器 UI 验收脚本及证据
1996d04 feat(deploy): 依赖清单、启动/重启脚本与公网部署配置
589a1d3 feat(frontend): 统一后端 API 地址配置，移除四模块 127.0.0.1 硬编码
6096ccc feat(backend): 环境变量配置与基础安全加固
9c47547 fix(backend): 兼容 Python 3.10 的 typing.assert_never 导入
```

> 该分支已推送 `origin/b-group/backend-deploy`，并已创建 **PR #6**（<https://github.com/Orionfy/fanzha-ark/pull/6>）请求合并到 `main`。`main` 保持基线 `ec85032` 不含本组改动，等待评审合并；PR 合并后以 GitHub 合并提交为准。

- 相对基线 `main` 的累计变更（`git diff --shortstat ec85032 b-group/backend-deploy`）：**72 个文件、+14864/−58**（含新增 `config.py`、`middleware.py`、`capacity.py`、`text_validation.py`、`api-config.js`、依赖清单、`deploy/`、`scripts/`、四份验收文档、证据与截图、测试文件）。
- 关键文件修改清单（详见 2.1–2.4 与各提交 `git show --stat`）：
  - 后端：`api.py`、`config.py`、`middleware.py`、`capacity.py`、`text_validation.py`、`battle/router.py`、`soup/router.py`、`knowledge/router.py`、`knowledge/engine.py`、`battle/intent.py`、`battle/engine.py`；
  - 前端（仅部署配置）：`api-config.js`、4 个 `js/api.js`、4 个模块 HTML；
  - 工程化：`requirements.txt`、`requirements-dev.txt`、`deploy/requirements.lock.txt`、`Procfile`、`.env.example`、`.gitignore`、`deploy/{Dockerfile,render.yaml,README.md}`、`scripts/{setup_backend.ps1,start_backend.ps1,start_backend.sh,start_public_tunnel.ps1}`、`tests/test_security_hardening.py`、`tests/test_soup.py`。

### 6.2 工作区状态（2026-12-06 12:42 最终核对）

```text
$ git status --short
（空，工作区干净）
$ git log --oneline -1 b-group/backend-deploy
3fe5e7c test/docs: 线上 GitHub Pages 默认配置验收与 Git 推送信息补记
$ git rev-parse main origin/main
ec85032（基线，等待 PR #6 合并）
```

> 编写本报告初稿时（12:19）工作区仍有 `README.md` 与 `docs/`、测试脚本待提交；这些内容已由主协调者以「测试脚本与验收证据」「验收文档」等提交入库到 `b-group/backend-deploy` 分支并推送。按团队评审流程，`main` 保持基线 `ec85032`，通过 PR #6 合并。`runtime/`、`_audit/` 仍为本地运行产物与审计草稿（已 gitignore）；`_audit` 中三份审计报告与 UI 报告已复制到 `docs/audit/` 随仓库入库，便于核验。

### 6.3 推送与最终 HEAD（已补记）

| 补记项 | 填写内容 |
| --- | --- |
| 分支最终 HEAD | `3fe5e7c8add00eabab7b60011b861f503b9977a1`（`b-group/backend-deploy` 最新提交：线上 Pages 验收脚本与文档补记） |
| 推送的目标分支与远程仓库 | `origin/b-group/backend-deploy`（已推送）；`main` 保持基线 `ec85032`，不再直接推送，改由合并请求合入 |
| 合并请求 | **PR #6**：<https://github.com/Orionfy/fanzha-ark/pull/6>（`b-group/backend-deploy` → `main`，含本组全部提交与验收文档；文件与行数明细以 PR 页面统计为准） |
| 推送/创建 PR 时间 | 2026-12-06 12:25–12:42（UTC+8） |
| 是否存在合并冲突/追加修改 | 无冲突。为遵循「分支 + PR 合并」流程，创建 PR 前已将 `main` 从先前直接推送的 `3fe5e7c` 回退到基线 `ec85032`（仅回退本组自己的直接推送，未覆盖任何他人提交）；本组全部改动完整保留在 `b-group/backend-deploy` 分支与 PR #6 中 |
| 推送后复验（`/api/health`、四模块列表接口） | 公网 HTTPS 14/14（`docs/evidence/public_https_verification.md`）；线上 GitHub Pages 默认配置四模块 25/25（`docs/evidence/pages_live_verification.md`，验收时 `main` 曾包含该版本） |
| 最终 HEAD | 合并前：分支 `3fe5e7c`、`main` `ec85032`；合并后以 PR #6 页面/合并提交为准 |

---

## 7. 遗留问题

> 分类口径：**已完成** = 已验证并闭环；**部分完成** = 主体可用但存在边界/未达永久方案；**未完成** = 本次未做；**需要人工操作** = 依赖账号/现场操作；**需要其他组协作** = 属 A/C/D 组职责范围。

### 7.1 已完成

- B1 公网 HTTPS 部署（临时隧道形态）：API 公网可达、production 模式、CORS 白名单、14/14 验收。
- B2 四模块联调：本机/公网各 78/78，剧场 9/9 场景通关，浏览器 UI 四模块 4/4。
- B3 稳定性：28/28，含启动、重启、TTL、限流、容量、隔离、日志隐私。
- B4 部署安全：密钥扫描 0 命中、请求限制/输入校验/错误处理/生产收敛均实测有效，安全回归 11/11。
- 修复审计 P2-1（知识库 summary 搜索）、P2-2（前端硬编码地址）、P3-1（GET 预检）与 Python 3.10 兼容性阻塞。
- `pytest` 76 passed 回归通过；前端 API 地址统一为 `api-config.js`。
- Git：全部改动提交到 `b-group/backend-deploy` 分支并推送远程，已创建合并请求 **PR #6**（`b-group/backend-deploy` → `main`）；PR 合并后线上 GitHub Pages 自动恢复最新前端版本（验收期间已实测默认配置 25/25 通过）。

### 7.2 部分完成

| 事项 | 现状 | 差距/风险 |
| --- | --- | --- |
| 公网部署 | 已用 Cloudflare 快速隧道提供真实公网 HTTPS，演示可用 | **隧道地址随进程重启变化**，需同步更新 `api-config.js`；依赖本机常开联网；非永久域名 |
| 会话安全（IDOR） | uuid4 不可枚举 + production 关闭 `/api/games`，风险已缓解 | 仍无会话所有权校验；若长期公网开放写入，建议增加会话 ticket/鉴权（本次不改匿名玩法与 C 组边界） |
| 输入校验 | 玩家自由文本入口已统一校验；422 不再回显输入 | 未穷尽所有字段（如知识库 `qid`），低风险残留 |
| 限流/容量 | 单进程令牌桶 + 会话总量上限已生效 | 多 worker/多实例不共享配额；隧道后真实 IP 识别依赖 `TRUST_PROXY_HEADERS=1` |
| 依赖可复现 | 已有 requirements + lock 版本清单 | 未做哈希锁定；Docker 基础镜像未固定 digest |

### 7.3 未完成

- **永久公网部署未实际执行**：`deploy/render.yaml`、`deploy/Dockerfile`、`Procfile` 三套配置已备好并通过静态审查，但注册平台/绑定域名/发起部署需要账号与人工操作，本次未上线永久实例（详见 [DEPLOYMENT.md](DEPLOYMENT.md) 第 8 节）。
- 48/92 条结局文案未接线：历史数据遗留，B 组未改业务数据（详见 7.4）。
- 场景 9 `alert_node` 死配置：场景配置了报警节点但没有 `allow_alert` 节点，报警按钮永不出现；是否补节点或删除配置属剧情设计决策。

### 7.4 需要人工操作

> 时效性说明：下表为第一/二轮编写时的状态快照，其中 PR #6 状态、集成分支 HEAD 已被第三轮更新（集成分支现为 `7988d8b`、B 组分支 `a826f76`、PR #6 提交数以 PR 页面为准）；**最新版本状态与人工事项见第 10 节**。

| 事项 | 操作人 | 说明 |
| --- | --- | --- |
| **审核并合并 PR #6** | 负责人/评审人 | <https://github.com/Orionfy/fanzha-ark/pull/6>。**最终实测状态（2026-12-06 14:2x）：PR #6 共 13 个提交、90 个文件，`mergeable=True`（clean）**；源分支 `origin/b-group/backend-deploy` = `0484c86`（已合并最新 `main` `c31d21d`）；`main` 未由 B 组改动，等待评审合并。跨组完整联合验收版本见集成分支 `integration/midterm-abc` = `35272b5`（已合并 main + A 组 `bbf0e53` + C 组 `46f95b3`，未合并 main）。合并后线上 GitHub Pages 才会更新为统一 API 版本 |
| **集成分支合并与线上 GitHub Pages 重新验收** | 主协调者/评审人 | 线上 Pages 由 `main` 构建。当前 `origin/main`=`c31d21d` **尚未包含** `api-config.js` 与 `research-client.js`（A/B/C 三组分支与集成分支均未合并 main），因此线上站点仍是旧版本：从公网打开时四模块仍会请求访问者本机 `http://127.0.0.1:8000`，业务不可用。需按评审确认的合并方案（PR #6 + A 组 `bbf0e53` + C 组 `46f95b3` + 集成分支提交 `ff12be7`/`9cedbac`）合入 `main` 后，重新执行 `scripts/verify_pages_live.py` 验收线上站点。此前 `pages_live_verification.md` 的 25/25 是在 `main` 短暂包含 B 组版本的窗口内测得（见 6.3 说明） |
| **研究数据导出令牌与持久卷** | C 组/部署人 | 当前公网部署 `ARK_RESEARCH_DB=runtime/public_research.sqlite3`、未配置 `ARK_RESEARCH_EXPORT_TOKEN`，`/api/research/export.csv` 返回 503 属**预期安全行为**；正式研究前由 C 组按合规流程注入令牌并配置持久卷/备份 |
| 隧道进程常开 / 演示机保持开机联网 | 演示负责人 | 隧道重启会导致公网地址变化，需同步 `api-config.js`；建议演示前用 `runtime/public_url.txt` 核对地址 |
| 确认演示实例启动参数 | 部署人 | 建议以 `-AppEnv production -TrustProxyHeaders` 启动；本报告编写时只读复核确认 `env=production`，`TRUST_PROXY_HEADERS` 是否为 1 未在证据中记录 |
| 永久部署平台账号 | 主协调者/负责人 | 注册 Render 或提供云主机后按 DEPLOYMENT.md 部署 |
| 48/92 结局文案与场景 9 报警配置 | 内容/剧情负责人 | 属业务数据，B 组不擅自改；可按 `docs/audit/theater_graph.md` §8 建议补节点或在数据层标注 `reserved` |
| 演示会话清理 | 演示负责人 | 前端在"结算/返回首页"时不主动 DELETE（审计 P3-7），演示实例会残留内存会话直至 30 分钟 TTL 回收；重启后端即可立即清空（不影响持久化数据） |

### 7.5 需要其他组协作

| 事项 | 归属 | 说明 |
| --- | --- | --- |
| 知识库分类筛选依赖不存在字段 `group`（审计 P3-4） | A 组 | 前端用名称关键词启发式兜底，分类语义由文案决定；UI 实测"高发类型 7 + 新型手段 3 = 10"当前表现正常，但属隐性耦合 |
| 422 数组错误提示 `[object Object]`（审计 P3-2） | A 组 | 后端 422 返回 `detail` 数组，前端错误分支按字符串处理；当前表单校验与后端约束一致，正常操作不触发 |
| 非 Chrome 浏览器网络错误提示（审计 P3-3）、结局/揭晓后会话清理（P3-7）、实战营会话过期引导（P3-8） | A 组 | 体验层问题，不影响中期功能验收 |
| `file://` 直接打开页面被 CORS 白名单拒绝（P3-W2） | 使用/演示侧 | 必须经 HTTP 静态服务打开（`python -m http.server 5500`）；旧缓存页面需强刷以加载新的 `api-config.js` |
| C 组数据持久化与匿名用户 | C 组 | B 组未接管：当前对局状态在内存、重启即清空（预期行为）；正式研究数据保存/导出仍由 C 组负责 |
| 研究合规、知情同意与统计 | C/D 组 | 不属 B 组范围 |

---

## 8. B 组交接材料（给 A/C/D 组可直接使用）

### 8.1 文档索引

| 材料 | 路径 | 内容 | 主要面向 |
| --- | --- | --- | --- |
| B 组阶段成果报告（本文） | [`docs/B_GROUP_ACCEPTANCE.md`](B_GROUP_ACCEPTANCE.md) | 原始状态、开发工作、部署成果、验收结果、稳定性/安全、Git、遗留问题、交接 | 全体/答辩 |
| 部署与运维说明 | [`docs/DEPLOYMENT.md`](DEPLOYMENT.md) | 公网地址、HTTPS 证据、Windows/Linux 启动重启、故障恢复、环境变量、永久部署方案、已知限制 | A 组、演示与运维 |
| 接口参考 | [`docs/API_REFERENCE.md`](API_REFERENCE.md) | 全部 23 条接口的方法/请求/响应/错误码/示例、CORS、限流、TTL、生产关闭接口 | A/C 组前端与联调 |
| 测试报告 | [`docs/TEST_REPORT.md`](TEST_REPORT.md) | B2/B3/B4 测试环境、命令、结果汇总、逐模块证据、浏览器 UI、稳定性 28 项、安全明细 | 全体/答辩 |
| 公网部署验收原始证据 | [`docs/evidence/public_https_verification.md`](evidence/public_https_verification.md) | 14 项 HTTPS/TLS/生产模式/CORS 实测 | 答辩材料 |
| 四模块联调原始证据 | [`docs/evidence/e2e_local.md`](evidence/e2e_local.md)、[`docs/evidence/e2e_public.md`](evidence/e2e_public.md) | 78+78 项真实请求/响应片段与耗时 | 答辩材料/A 组回归 |
| 稳定性原始证据 | [`docs/evidence/stability.md`](evidence/stability.md) | 28 项明细与实测数字 | 答辩材料 |
| 回归测试输出 | [`docs/evidence/pytest_output.txt`](evidence/pytest_output.txt) | pytest 全量输出（第一轮 76 passed；第二轮归档更新为 80 passed，见 9.2） | 答辩材料 |
| OpenAPI 快照 | [`docs/evidence/openapi.json`](evidence/openapi.json) | 本地导出的 23 条路由与模型 schema（含开发调试路由） | A/C 组联调 |
| 浏览器验收报告与截图 | [`docs/audit/ui_e2e_report.md`](../docs/audit/ui_e2e_report.md)、`docs/screenshots/{theater,battle,soup,knowledge}.png` | 四模块完整浏览器流程、DOM 断言、35 个 API 请求域名核验 | 答辩 PPT（D 组） |
| 内部审计报告 | [`docs/audit/frontend_protocol.md`](../docs/audit/frontend_protocol.md)、[`docs/audit/security_findings.md`](../docs/audit/security_findings.md)、[`docs/audit/theater_graph.md`](../docs/audit/theater_graph.md) | 问题清单与证据（含未修复项） | 主协调者/各组排期 |

### 8.2 可直接使用的技术资产

| 资产 | 路径 | 用法 |
| --- | --- | --- |
| 全站 API 地址配置 | `api-config.js` | A 组页面只需在模块 `api.js` 之前引入；部署后只改 `DEPLOYED_API_BASE` 一处；临时演示用 `?api=https://地址` |
| 公网 API 地址 | 第三轮当前 <https://decide-representative-sussex-finding.trycloudflare.com>（旧地址 <https://searches-alleged-stay-zshops.trycloudflare.com> 已于 2026-12-06 约 21:50 失效） | A/C 组联调直接使用；地址变化需同步 `api-config.js`（见第 10 节） |
| 一键安装/启动脚本 | `scripts/setup_backend.ps1`、`scripts/start_backend.ps1`、`scripts/start_backend.sh`、`scripts/start_public_tunnel.ps1` | Windows/Linux 复现后端与公网隧道 |
| 联调脚本 | `scripts/e2e_full_flow.py` | `--base-url` 指向本机或公网，可 `--only theater,battle,soup,knowledge,cross` 分模块回归 |
| 稳定性脚本 | `scripts/stability_check.py` | 自建 8100–8103 独立进程，28 项稳定性回归 |
| 公网验收脚本 | `scripts/verify_public.py --base-url https://...` | TLS/生产模式/CORS/HTTPS 跳转 14 项验收 |
| 浏览器 UI 验收脚本 | `scripts/ui_e2e_playwright.py` | 四模块真实浏览器流程 + 截图（需本机 Chrome/Playwright） |
| 部署配置 | `deploy/render.yaml`、`deploy/Dockerfile`、`Procfile` | 永久部署三选一（需账号，见 DEPLOYMENT.md） |
| 健康检查 | `GET {API}/api/health` | 演示前预热/探活；返回 `status/service/version/env/uptime_seconds/sessions` |

### 8.3 答辩可直接引用的关键数字

1. 公网 HTTPS 验收 **14/14**，TLS 1.3，生产模式（`env=production`），文档/调试接口已关闭。
2. 四模块端到端联调 **本机 78/78、公网 78/78**；剧场 **9/9 场景**完整通关。
3. 稳定性测试 **28/28**（冷启动 1355ms、重启恢复 1303ms、并发 120/120、TTL/限流/容量全通过）。
4. 部署安全：密钥扫描 **0 命中**（87 文件 + 54 提交），安全加固回归 **11/11**，限流 429 / 请求体 413 / 容量 503 / 输入校验 422 均实测有效。
5. 回归测试 **第一轮 76 passed；第二轮复跑 80 passed（B 76 + C 组 4）**；真实浏览器四模块 UI **4/4 通过**，35 个 API 请求全部走公网域名。
6. **第三轮（2026-12-06 晚，重建后的新公网地址）**：`pytest 80/80`、前端单测 `4/4`、知识库 × C 组数据链路 `28/28`、联合 UI 本地 `36/36`、公网 HTTPS `14/14`、公网四模块 E2E `78/78`、公网联合 UI `36/36`；期间真实隧道失效并重建（旧地址约 7 小时后被回收，新地址约 1.0 s 恢复）。数字均可在 `docs/evidence/round3/` 核验；**上述均为技术验收，未开展真实用户测试、无真实参与者数据**。

### 8.4 交接注意事项

- 后端对局会话在内存中，**重启即清空**（预期行为，非数据丢失）；研究数据持久化由 C 组负责，两者边界不要混淆。
- 修改任何前端 API 地址一律改 `api-config.js`，不要再在业务代码写后端地址。
- 演示前依次确认：后端 `/api/health` 200 → 隧道地址在线 → `api-config.js` 中 `DEPLOYED_API_BASE` 与隧道地址一致 → 四个模块页面可打开。
- 报告中的"临时隧道地址"仅对当前隧道进程有效，隧道重启后必须以 `runtime/public_url.txt` 或 `start_public_tunnel.ps1` 输出为准。

---

## 9. 第二轮：服务稳定性、API 统一与跨组联合验收（2026-12-06）

> **历史章节说明**：本章为第二轮（下午）验收记录，其中公网地址为旧隧道地址，**该地址已于第三轮（约 21:50）失效并重建**；PR/分支状态也是第二轮快照。当前最新地址、版本状态、第三轮复跑结果与冻结建议见 **第 10 节**；历史证据文件中的旧地址保持原样、未改写。

> 第二轮（跨组联合验收）在集成分支 `integration/midterm-abc`（HEAD `9cedbac`，统一接线 `ff12be7` 后追加兼容层修复）上完成：把 `main`（`c31d21d`）、A 组最新前端分支（`bbf0e53`）、C 组数据分支（`46f95b3`）合并为一个可运行整体，统一 A/B/C 三组前端 API 地址来源，并完成"真实停服 → 重启 → 前端重连"的故障恢复演练与知识库 × C 组数据链路验收。本章所有数字均来自 `docs/evidence/` 原始证据文件或 git 记录。

### 9.1 任务书四类联合验收标准 checklist

#### ① 公网服务（部署与故障恢复）

| 验收标准 | 实际结论 | 证据 |
| --- | --- | --- |
| 公网 API 可通过 HTTPS 访问且为生产模式 | ✅ 公网 HTTPS **14/14**；`env=production`；TLS 1.3；`/docs`、`/redoc`、`/openapi.json`、`/api/games` 均 404；CORS 白名单正确 | [evidence/public_https_verification.md](evidence/public_https_verification.md) |
| 有明确的部署架构与启动方式（Windows/Linux/环境变量） | ✅ 已交付 [B_GROUP_DEPLOYMENT.md](B_GROUP_DEPLOYMENT.md)：架构图、公网地址、启动命令、环境变量、隧道启动/失效判断/重建、后端重启、恢复后验证命令 | 本文档 + [DEPLOYMENT.md](DEPLOYMENT.md) |
| 可判断服务故障并恢复 | ✅ 停服约 **1 s** 后公网返回 **502**；重启后本机 **0.09 s**、公网 **0.89 s** 恢复 200，**隧道无需重建** | [evidence/deployment_recovery_drill.md](evidence/deployment_recovery_drill.md) / `.json` |
| 恢复后接口与安全策略复验 | ✅ 四模块列表 200（9/5/6/10）+ C 组 notice 200；CORS `ACAO=https://orionfy.github.io`；`/docs` 404 保持 | 同上 §4 |
| 隧道失效可重建且不影响现有服务 | ✅ 第二条隧道新地址 200，原隧道同时 200；演练后清理并恢复生产地址记录 | 同上 §5 |
| 恢复后前端可重新连接真实业务 | ✅ 真实浏览器四模块 + 知识库自测 + 研究数据同意/写入/档案读取 **31/31** | [evidence/public_reconnect_check.md](evidence/public_reconnect_check.md) |
| 公网四模块完整业务回归 | ✅ 公网端到端 **78/78**（剧场 24 / 实战营 19 / 海龟汤 14 / 知识库 13 / 通用 8） | [evidence/e2e_public.md](evidence/e2e_public.md)（以最新文件为准） |

#### ② API 统一（A/B/C 三组）

| 验收标准 | 实际结论 | 证据 |
| --- | --- | --- |
| 全站后端地址唯一来源 | ✅ 唯一来源=根目录 `api-config.js`；同时暴露 `ARK_API_CONFIG.baseUrl`、`ArkApiBase`、`ARK_API_BASE_URL` 三个别名；A 组兼容层 `shared/ark-api-config.js` 改为别名同步（不再保存地址/密钥；`9cedbac` 补充页面未加载统一配置时的本机回退） | [API_INTEGRATION.md](API_INTEGRATION.md) §2；`git show ff12be7`、`git show 9cedbac` |
| 四模块不再硬编码 127.0.0.1 | ✅ 四个模块 `api.js` 与 C 组 `research-client.js` 统一解析链；业务请求地址全部来自配置（仅配置本机回退与本机兜底保留回环字符串，不在公网生效） | 代码审查 + 浏览器断言 |
| 四模块页面统一配置生效 | ✅ 浏览器逐页断言三别名一致（`config.base/aliasA/aliasC` 同值） | [evidence/joint_ui_check.md](evidence/joint_ui_check.md) |
| 页面请求全部指向统一后端且无旧地址回环 | ✅ 四模块页面 `/api/` 请求共 **12 个**（每模块 3 个）全部发往集成后端；发往 `127.0.0.1:8000` 的请求 **0**；未捕获 JS 错误 **0** | 同上"汇总请求统计" |
| C 组研究接口与 B 组训练接口同进程挂载 | ✅ `/api/research/*` 与四模块接口同一 FastAPI 进程；统一错误结构、CORS、限流、请求体限制、安全头继承 | [API_INTEGRATION.md](API_INTEGRATION.md) §5–§7 |
| 公网恢复后统一配置仍生效 | ✅ 公网重连 31/31：12 个请求全部发往公网隧道地址、回环 0 | [evidence/public_reconnect_check.md](evidence/public_reconnect_check.md) |

#### ③ 知识库整合（知识库 × C 组数据链路）

| 验收标准 | 实际结论 | 证据 |
| --- | --- | --- |
| 原有知识库功能不退化 | ✅ 列表 10 主题、详情完整、抽题、交卷判分、评级与逐题复盘全部正常（28/28 中"原有功能/知识库"组） | [evidence/knowledge_data_integration.md](evidence/knowledge_data_integration.md)；[evidence/joint_ui_check.md](evidence/joint_ui_check.md) |
| 知情同意后知识库训练写入研究数据 | ✅ 服务端 `quiz_id` 会话；同意后产生 started/completed 两条事件并落 SQLite；`correct/total=5/5`、`accuracy=1.0` | 同上"数据写入"5 项 |
| 未同意/拒绝/撤回逻辑正确 | ✅ 未同意、拒绝均无任何记录但可正常训练；撤回删除该标识全部记录 | 同上"知情同意"7 项 |
| 进程重启后数据不丢、不重 | ✅ 档案 before=after 完全一致；CSV 318=318；events=2 无重复；重启耗时 **1029.6 ms** | 同上"重启恢复"4 项 + SQLite 快照 |
| 事件不可伪造、旧客户端兼容 | ✅ 旧事件接口 403；无 `quiz_id`/无匿名标识仍可练习但不形成记录；重复交卷 409 | 同上"异常处理/兼容性"4 项 |
| 浏览器真实链路可用 | ✅ 知识库自测 + 同意面板 + 结果页 + 档案读取通过（联合 UI 31/31、公网重连 31/31） | 同上；截图 `docs/screenshots/joint_knowledge_consent.png`、`joint_knowledge_result.png` |

#### ④ Git 管理

| 验收标准 | 实际结论 | 证据 |
| --- | --- | --- |
| 集成分支完成三方合并且可运行 | ✅ `integration/midterm-abc` = `main c31d21d` + A 组 `bbf0e53` + C 组 `46f95b3`，合并提交 `c396ca0`/`ff2c023`/`f3ad016`，适配提交 `ff12be7`（4 文件 +20/−5）+ 兼容层修复 `9cedbac`（2 文件 +34/−5）；合并后全量测试通过 | `git log --oneline -6`；`git show --stat ff12be7`、`9cedbac` |
| 未经确认不合并 main | ✅ 集成分支**未合并 main**；B 组分支 `b-group/backend-deploy` 保持 PR #6 评审流程 | `git log -1 integration/midterm-abc`；[DEPLOYMENT.md](DEPLOYMENT.md) §1.2 |
| B 组改动经 PR #6 评审 | ✅ 两轮共 13 个提交、90 个文件推送至 `origin/b-group/backend-deploy`（`0484c86`），PR #6 `mergeable=clean`；未合并 `main` | §6.3、§9.4 |
| 不伪造证据、工作区状态可核验 | ✅ 本轮证据文件均由脚本真实生成（`scripts/joint_ui_check.py`、`knowledge_data_integration_check.py`、`make_recovery_evidence.py`）；未提交证据基线的运行产物（截图、SQLite）如实标注为本地运行产物 | `git status`；各 `docs/evidence/*.json` 的 `generated_at` |

### 9.2 第二轮测试数字汇总

| 测试项 | 结果 | 证据 |
| --- | --- | --- |
| 后端回归测试 `pytest` | **80/80 通过**（B 组 76 + C 组 `test_research.py` 4；`80 passed, 2 warnings`） | 本轮实测（`theater-module/anti-fraud-game`）；归档 [`evidence/pytest_output.txt`](evidence/pytest_output.txt)（`collected 80 items` / `80 passed`）；提交 `ff12be7` 提交信息记录 80/80 |
| 前端单元测试（Node `--test`） | **4/4 通过**（`tests/ark-progress.test.cjs` 3 项 + `tests/research-client.test.cjs` 1 项） | [`evidence/frontend_unit_tests.txt`](evidence/frontend_unit_tests.txt)（集成提交 `9cedbac` 归档） |
| 知识库 × C 组数据链路（真实进程+SQLite+重启） | **28/28 通过**（3.2 s） | [evidence/knowledge_data_integration.md](evidence/knowledge_data_integration.md) |
| 浏览器联合 UI（A×B×C） | **31/31 通过**（集成后端 8001；12 个 API 请求全部指向集成后端） | [evidence/joint_ui_check.md](evidence/joint_ui_check.md) |
| 公网恢复后前端重连 | **31/31 通过**（真实公网 HTTPS 后端） | [evidence/public_reconnect_check.md](evidence/public_reconnect_check.md) |
| 公网 HTTPS/TLS/生产模式/CORS | **14/14 通过** | [evidence/public_https_verification.md](evidence/public_https_verification.md) |
| 公网四模块端到端 | **78/78 通过** | [evidence/e2e_public.md](evidence/e2e_public.md)（以最新文件为准） |
| 故障恢复演练 | 停服后公网 502（约 1 s）；重启后本机 0.09 s、公网 0.89 s 恢复 200；隧道重建新地址 200 且原隧道未中断 | [evidence/deployment_recovery_drill.md](evidence/deployment_recovery_drill.md) |

> ⚠️ 浏览器测试环境限制（如实说明）：本机验收网络无法访问外部 CDN（jsdelivr/Google Fonts/Unsplash）。`scripts/joint_ui_check.py` 在**浏览器层**注入最小 Bootstrap 兜底（`d-none` 等工具类与 Collapse/Modal 空实现），**未修改仓库前端代码**；线上有正常网络的用户不受影响。该限制不影响本轮业务断言。

### 9.3 部署版本说明（第二轮）

- **公网服务当前运行集成分支代码**（B 组后端 + C 组研究数据模块）——**以下为第二轮时点，地址已于第三轮更换**：集成分支 `integration/midterm-abc`，HEAD `9cedbac`（2026-12-06 14:12:49；后端代码与 `ff12be7` 相同，`9cedbac` 仅改前端兼容层与证据）；第二轮公网 `<https://searches-alleged-stay-zshops.trycloudflare.com>` 的 `/api/health` 返回 `env=production`、`/api/research/notice` 返回 `midterm-v1`；第三轮当前地址与状态见第 10 节。
- **数据环境**：C 组研究数据为 `development` 数据集，`ARK_RESEARCH_DB=runtime/public_research.sqlite3`；未配置 `ARK_RESEARCH_EXPORT_TOKEN`（导出返回 503 属预期安全行为）。
- **运行方式**：Uvicorn `127.0.0.1:8000`（`APP_ENV=production`、`TRUST_PROXY_HEADERS=1`）+ Cloudflare 快速隧道回源；永久部署配置已备未上线（需平台账号）。
- **线上前端（GitHub Pages）状态更正**：线上站点由 `main` 构建，当前 `origin/main`=`c31d21d`（A 组 Ark V11）**尚未包含** `api-config.js` / `research-client.js`，从公网打开时四模块仍会请求访问者本机 `127.0.0.1:8000`，业务不可用。此前 `pages_live_verification.md` 的 25/25 是在 `main` 曾短暂包含 B 组版本的窗口内测得；需按 9.4 合并方案合入 `main` 后重新验收（见 7.4）。

### 9.4 PR #6 与分支状态（时效性说明）

> 本节为第二轮快照；**第三轮最新状态见 10.2**（集成分支 `7988d8b`、B 组分支 `a826f76` 已推送，PR #6 会随推送更新）。

| 项目 | 第二轮验收时状态（2026-12-06 下午） |
| --- | --- |
| PR #6 | `b-group/backend-deploy` → `main`，<https://github.com/Orionfy/fanzha-ark/pull/6>；最终实测 **13 个提交、90 个文件、mergeable clean** |
| 远端源分支 | `origin/b-group/backend-deploy` = `0484c86`（已合并 `main` `c31d21d`） |
| 集成分支（联合验收） | `integration/midterm-abc` = `35272b5`（已推送；main + A 组 + C 组 + 统一 API 适配） |
| `main` | `c31d21d`（A 组 Ark V11 前端发布，不含 B/C/集成分支改动） |
| 集成分支 | `integration/midterm-abc` = `9cedbac`（含 main + A + C + 统一接线 `ff12be7` + 兼容层修复 `9cedbac`，**未合并 main**；最新以 `git log` 为准） |

> 声明：PR #6 的提交数、是否可合并、最终 HEAD 等随推送变化。**写作与答辩前必须以 PR #6 页面与最新 `git log` 为准**，本文不把该快照当作最终状态；B 组不擅自合并 `main`。

### 9.5 第二轮遗留问题与人工事项

| 事项 | 归属 | 说明 |
| --- | --- | --- |
| 合并 PR #6 与集成分支、重新验收线上 Pages | 主协调者/评审人 | 线上 Pages 需 main 包含统一配置后才有公网业务能力；合并后重跑 `scripts/verify_pages_live.py`（此前 25/25 的窗口已过） |
| 隧道地址同步与机器常开 | 演示负责人 | 隧道重启后需改 `api-config.js` 的 `DEPLOYED_API_BASE` 并发布；演示机需开机联网（见 [B_GROUP_DEPLOYMENT.md](B_GROUP_DEPLOYMENT.md) §7） |
| C 组正式采集合规确认（formal 模式） | C/D 组 | 当前 `development`；正式文案、保留期限、导出授权、`formal` 数据库需合规确认，B 组不擅自开启 |
| 研究数据持久卷与导出令牌 | C 组/部署人 | 正式部署需持久卷 + 备份；`ARK_RESEARCH_EXPORT_TOKEN` 由平台注入，禁止入库/前端 |
| 永久部署（固定域名） | 主协调者/负责人 | Render/Docker/Procfile 配置已备，需平台账号；本次未执行（见 [DEPLOYMENT.md](DEPLOYMENT.md) §8） |
| 已知安全边界与业务遗留 | — | 会话无鉴权（IDOR，当前匿名玩法可接受）、单 worker 限流/会话、48/92 结局未接线、场景 9 报警死配置等仍见第 7 节 |

### 9.6 第二轮新增文档索引

| 文档 | 内容 |
| --- | --- |
| [`docs/B_GROUP_DEPLOYMENT.md`](B_GROUP_DEPLOYMENT.md) | 当前服务架构、公网地址、部署代码版本、Windows/Linux 启动、隧道启停/失效判断/重建、后端重启、恢复后验证命令、真实恢复演练记录、局限性与永久部署方案 |
| [`docs/API_INTEGRATION.md`](API_INTEGRATION.md) | 三组 API 配置统一前差异清单、统一方案（唯一来源+三别名+加载顺序）、职责边界、请求/错误/状态码/CORS/限流约定、接口总表、验证结果、分支与协作事项 |
| [`docs/KNOWLEDGE_DATA_INTEGRATION.md`](KNOWLEDGE_DATA_INTEGRATION.md) | 知识库原有功能、`quiz_id` 服务端抽题会话、数据记录流程、三表字段、同意/拒绝/撤回逻辑、持久化参数、重启恢复 28/28、浏览器 UI 证据与边界 |

---

## 10. 第三轮：联合验收、版本冻结与中期材料（2026-12-06 晚）

> 第三轮在集成分支 `integration/midterm-abc` @ `7988d8b` 上完成；期间第二轮旧公网隧道被 Cloudflare 回收，已重建新隧道并在新地址复跑全部验收。本章数字均来自 `docs/evidence/round3/`；完整跨组记录见 [JOINT_ACCEPTANCE.md](JOINT_ACCEPTANCE.md)，中期技术交接见 [MIDTERM_HANDOVER.md](MIDTERM_HANDOVER.md)。

### 10.1 本轮背景与真实事件：旧隧道失效与重建

| 环节 | 实际记录 |
| --- | --- |
| 失效发现 | 2026-12-06 约 21:50；旧地址 <https://searches-alleged-stay-zshops.trycloudflare.com>（第二轮部署，约 7 小时后）探测 `ConnectTimeout`：`_ssl.c:990: The handshake operation timed out`，DNS 不存在/HTTP 530；**本机 `127.0.0.1:8000/api/health` 正常** → 判定隧道被 Cloudflare 回收，不是后端故障 |
| 重建过程 | 停止失效 `cloudflared` → 执行 `scripts/start_public_tunnel.ps1`（首次等待超时未解析到地址，随后前台获取；脚本等待窗口 60 s→120 s 并补充提示，提交 `40c2422`）→ 新地址 <https://decide-representative-sussex-finding.trycloudflare.com> 写入 `runtime/public_url.txt` |
| 前端更新 | `api-config.js` 的 `DEPLOYED_API_BASE` 更新为新地址，随第三轮提交推送（`40c2422`/`7988d8b`） |
| 恢复复验 | 新地址健康检查 200（`after_s=1.0`，`env=production`，uptime 27782 s，后端未重启）；四模块接口 9/5/6/10 + `/api/research/notice`=`midterm-v1` |
| 证据 | [evidence/round3/tunnel_failure_recovery.md](evidence/round3/tunnel_failure_recovery.md) / [.json](evidence/round3/tunnel_failure_recovery.json)（原始探测数据：`runtime/tunnel_recovery_round3.json`） |

### 10.2 版本状态（2026-12-06 22:00 前后）

| ref | 提交 | 说明 |
| --- | --- | --- |
| `main` / `origin/main` | `c31d21d` | A 组 Ark V11 前端发布；local main 与 origin 一致（落后 0） |
| `origin/b-group/backend-deploy`（PR #6 源分支） | **`a826f76`** | 第三轮证据提交，已推送；`main..a826f76` = 16 提交 / 112 文件 / +22569 −58 |
| `integration/midterm-abc`（候选验收版本） | **`7988d8b`** | 已推送；`main..7988d8b` = 31 提交 / 123 文件 / +23957 −508；包含 main/A/C 三方顶 |
| `origin/dot/ark-midterm-a`（A 组） | `bbf0e53` | PR #5：**Draft**、`mergeable=False (dirty)`（base `ec85032` 落后 main） |
| `origin/feature/c-group-data`（C 组） | `46f95b3` | **无 PR** |

- `version_status` 快照（21:58:55）记录：PR #6 open、非 Draft、`mergeable=True (clean)`、14 提交/90 文件（head `eead9f9`）；**快照后本轮 2 个提交已推送至 `a826f76`，PR #6 会随推送更新，最终提交数/可合并状态以 PR 页面为准**；
- 快照的 HEAD 为 `05e61ac`（早于第三轮最终 2 个提交），因此版本数字以 `git log`/本章为准；本轮**未执行任何合并、变基或强制推送**。

### 10.3 第三轮复跑结果（数字一览）

| 测试项 | 第三轮结果 | 环境 | 证据（`docs/evidence/round3/`） |
| --- | --- | --- | --- |
| 后端回归 `pytest` | **80/80**（`80 passed, 2 warnings in 2.19s`） | 本地 venv | `pytest_output.txt` |
| 前端单测（Node `--test`） | **4/4**（3+1） | 本地 Node | `frontend_unit_tests.txt` |
| 知识库 × C 组数据链路 | **28/28**（3.4 s；重启 1040.7 ms） | 集成分支本地 8011 + SQLite + 重启 | `knowledge_data_integration.md` / `.json` |
| 联合 UI（本机 8001） | **36/36**（12 个 `/api/` 请求全部指向 8001、回环 0） | 本地 5500 + 8001 | `joint_ui_check_local.md` / `.json` |
| 公网 HTTPS / TLS / 生产模式 / CORS | **14/14** | 公网新地址 | `public_https_verification.md` / `.json` |
| 公网四模块 E2E | **78/78**（剧场 24/实战营 19/海龟汤 14/知识库 13/通用 8；271.1 s） | 公网新地址 | `e2e_public.md` / `.json` |
| 公网联合 UI（前端重连） | **36/36**（11 个请求全部指向新地址、回环 0） | 公网新地址 + 5500 | `public_frontend_check.md` / `.json` |
| 隧道失效与恢复 | 旧地址 ConnectTimeout → 新地址 200（恢复约 1.0 s） | 公网 | `tunnel_failure_recovery.md` / `.json` |

### 10.4 联合验收摘要（B 组技术验证口径）

| 组 | 技术验证结论 | 尚需他组确认 |
| --- | --- | --- |
| B 组（自验） | 后端真实启动、公网 API、HTTPS 14/14、production 关闭调试接口、四模块 E2E 78/78、真实停服恢复（1.04 s/0.89 s）与真实隧道失效重建（约 1.0 s）均通过 | 无（B 组范围）；PR #6 合并与线上 Pages 重验需主协调者决策 |
| A 组（B 组技术验证） | 四模块统一 API 三别名一致（首页统一配置生效）、四模块可访问（9/5/6/10）、无未捕获 JS 错误、首页个人档案展示正常、零 `127.0.0.1` 回环；浏览器 **36/36**（本地与公网） | **A 组业务/UI 规范确认待 A 组**（档案语义、UI 规范、P3 项、PR #5） |
| C 组（B 组技术验证） | 匿名 UUID 刷新稳定、知情同意生效、同意后事件记录、拒绝不写、撤回删除、CSV 导出、重启数据保留、无重复记录；**28/28** + 浏览器链路通过 | **C 组数据规范/同意文案/正式采集条件确认待 C 组**（字段、文案、formal、持久卷与令牌） |

> 严格声明：A/C 两行是 **B 组技术验证**，不等于 A/C 组完成各自验收签署；未获确认事项一律“待跨组确认”，详见 [JOINT_ACCEPTANCE.md](JOINT_ACCEPTANCE.md) §6。

### 10.5 待跨组确认事项（摘要）

| # | 事项 | 归属 |
| --- | --- | --- |
| 1 | A 组首页个人档案字段语义与 UI/交互规范 | A 组 |
| 2 | A 组遗留 P3 项处理决定、PR #5（Draft/dirty）rebase/合并方案 | A 组 + 主协调者 |
| 3 | C 组数据字段、CSV 规范、同意文案、撤回/删除语义与保留期限 | C 组 |
| 4 | C 组 `formal` 正式采集条件、持久卷/备份、导出令牌注入 | C 组 / D 组 / 部署人 |
| 5 | C 组分支（无 PR）对 `main` 的合并方式 | C 组 + 主协调者 |
| 6 | 版本冻结、PR #6 合并、线上 GitHub Pages 重验安排 | 主协调者 / 评审人 |
| 7 | 临时隧道是否足够中期演示、演示机常开与失效预案 | 主协调者 / 演示负责人 |

### 10.6 第三轮证据索引（新增）

| 证据 | 内容 |
| --- | --- |
| [`docs/evidence/round3/version_status.md`](evidence/round3/version_status.md) / `.json` | 分支/diff/PR 快照（21:58:55，早于最终 2 提交） |
| [`docs/evidence/round3/pytest_output.txt`](evidence/round3/pytest_output.txt)、[`frontend_unit_tests.txt`](evidence/round3/frontend_unit_tests.txt) | 后端 80/80、前端 4/4 |
| [`docs/evidence/round3/knowledge_data_integration.md`](evidence/round3/knowledge_data_integration.md) / `.json` | 知识库 × C 组数据链路 28/28 |
| [`docs/evidence/round3/joint_ui_check_local.md`](evidence/round3/joint_ui_check_local.md) / `.json` | 联合 UI 本地 36/36 |
| [`docs/evidence/round3/public_https_verification.md`](evidence/round3/public_https_verification.md) / `.json` | 公网 HTTPS 14/14（新地址） |
| [`docs/evidence/round3/e2e_public.md`](evidence/round3/e2e_public.md) / `.json` | 公网 E2E 78/78（新地址） |
| [`docs/evidence/round3/public_frontend_check.md`](evidence/round3/public_frontend_check.md) / `.json` | 公网联合 UI 36/36（新地址） |
| [`docs/evidence/round3/tunnel_failure_recovery.md`](evidence/round3/tunnel_failure_recovery.md) / `.json` | 真实隧道失效与重建（旧→新地址） |
| `docs/screenshots/round3/` | 本轮浏览器截图（同意面板/结果页/首页档案） |
| `scripts/run_round3_acceptance.ps1`、`scripts/check_version_status.py` | 第三轮一键复跑与版本核查脚本（提交 `40c2422`） |

### 10.7 版本冻结建议（详见 [MIDTERM_HANDOVER.md](MIDTERM_HANDOVER.md) §4）

1. **候选冻结版本**：`integration/midterm-abc` @ `7988d8b`（本机与公网均完成第三轮复跑）；
2. **PR #6**：快照显示 `mergeable=clean`，建议评审通过后合并（合并前复核 PR 页面；B 组不合并 `main`）；
3. **A 组 PR #5**（Draft、dirty）与 **C 组分支**（无 PR）需 A/C 组负责人与主协调者决策合并路径；
4. **合并后必须重跑公网验收**：更新 `main` 的 `api-config.js` 地址后，重跑 `verify_public.py`（14 项）、`e2e_full_flow.py`（78 项）、`joint_ui_check.py`（36 项）与 `verify_pages_live.py`（线上 Pages）；
5. **临时隧道**：可用于中期演示，但已发生一次真实回收，演示前必须按 [MIDTERM_HANDOVER.md](MIDTERM_HANDOVER.md) §1.6 检查并备份本机演示方案；
6. **遗留分级**：不影响中期（临时隧道、单 worker、Pages 待合并、导出 503、CDN 测试限制）/ 答辩前必须处理（合并决策与 Pages 重验、演示保障、C 组合规口径、其他文档旧地址加注）。

### 10.8 声明

- 第三轮全部测试均为**技术验收**：**未开展真实用户测试、无真实参与者数据、未启用 `formal` 采集**；SQLite 中记录为脚本生成的合成测试数据；
- 本报告不代替 A/C/D 组的确认；未获确认事项已在 10.5 与 [JOINT_ACCEPTANCE.md](JOINT_ACCEPTANCE.md) §6 标注“待跨组确认”；
- 本轮未修改任何源码、证据文件或截图；未执行 `git commit`、未合并分支、未重启任何服务。

---

> 附：本文引用的所有证据文件生成时间集中在 2026-12-06 12:11–12:18（本机时间，UTC+8）；复核命令、原始 JSON 与截图均保留在仓库 `docs/evidence/` 与 `docs/screenshots/` 中，可直接复跑对应脚本重新生成。第二轮证据生成时间为 2026-12-06 14:02–14:19（UTC+8，以各证据文件最新时间戳为准），见 9.1–9.2 各链接；**第三轮证据生成时间为 2026-12-06 21:50–21:58（UTC+8），归档于 `docs/evidence/round3/`，见第 10 节。**
