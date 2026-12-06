# 《反诈方舟》后端部署与运维说明（B 组）

- 文档版本：v1.2，2026-12-06（v1.0 第一轮 B1–B4；v1.1 第二轮集成分支候选版本与 C 组研究数据部署参数；v1.2 第三轮隧道失效重建、公网地址更新与第三轮验收指引）
- 适用对象：演示负责人、运维同学、A/C 组联调人员、中期检查答辩材料
- 代码位置：`theater-module/anti-fraud-game/`（FastAPI 后端）；前端为仓库根目录静态页面
- 相关文档：[B_GROUP_ACCEPTANCE.md](B_GROUP_ACCEPTANCE.md)（阶段成果）、[API_REFERENCE.md](API_REFERENCE.md)（接口）、[TEST_REPORT.md](TEST_REPORT.md)（测试记录）；第二轮新增：[B_GROUP_DEPLOYMENT.md](B_GROUP_DEPLOYMENT.md)（部署与故障恢复速查/验收交付件）、[API_INTEGRATION.md](API_INTEGRATION.md)（三组统一 API 配置）、[KNOWLEDGE_DATA_INTEGRATION.md](KNOWLEDGE_DATA_INTEGRATION.md)（知识库 × C 组数据链路）；第三轮新增：[JOINT_ACCEPTANCE.md](JOINT_ACCEPTANCE.md)（跨组联合验收记录）、[MIDTERM_HANDOVER.md](MIDTERM_HANDOVER.md)（中期技术交接）

> 一句话结论：当前后端以 **production 模式**运行在演示机上，经 **Cloudflare 快速隧道**提供公网 HTTPS；当前地址为 <https://decide-representative-sussex-finding.trycloudflare.com>（**临时地址，隧道重启/被回收后会变化**；旧地址 <https://searches-alleged-stay-zshops.trycloudflare.com> 已于 2026-12-06 约 21:50 失效）。**第二轮起公网服务运行的是集成分支 `integration/midterm-abc` 的候选集成版本（B 组后端 + C 组研究数据模块），第三轮 HEAD `7988d8b`**；故障恢复速查与演练记录见 [B_GROUP_DEPLOYMENT.md](B_GROUP_DEPLOYMENT.md)，第三轮真实隧道失效重建见 [evidence/round3/tunnel_failure_recovery.md](evidence/round3/tunnel_failure_recovery.md)。永久部署配置已备好（Render / Docker / Procfile），但尚未实际部署，需要平台账号后人工执行。

---

## 1. 当前实际部署形态

### 1.1 部署架构

```
浏览器（GitHub Pages 静态前端 / 本机 5500 静态服务）
        │  HTTPS（公网）
        ▼
Cloudflare Quick Tunnel（cloudflared 进程，TLS 终止，随机域名 *.trycloudflare.com）
        │  http://127.0.0.1:8000（隧道进程与本机后端同机）
        ▼
本机 Uvicorn：theater-module/anti-fraud-game/api.py（APP_ENV=production）
        └─ /api/health /api/scenarios /api/game/* /api/battle/* /api/soup/* /api/knowledge/*
           内存会话（theater/battle/soup + 知识库 quiz 会话）
        └─ /api/research/*（C 组研究数据模块，SQLite 持久化）
```

### 1.2 组件与端口

| 组件 | 运行方式 | 端口 | 说明 |
| --- | --- | --- | --- |
| 后端 API | `python -m uvicorn api:app --host 127.0.0.1 --port 8000 --proxy-headers --forwarded-allow-ips=*`，`APP_ENV=production` | 8000 | 主要服务；`/api/health` 用于探活；同时挂载 C 组 `/api/research/*` |
| 前端静态服务 | `python -m http.server 5500`（仓库根目录） | 5500 | 本机演示与各轮浏览器验收使用；团队公网静态站点为 GitHub Pages。**统一前端（含 `api-config.js`、`research-client.js`）当前在集成分支 `integration/midterm-abc` @ `7988d8b`（第三轮），尚未合入 `main`，线上 Pages 在合并前仍是旧版本**（状态更正见 [B_GROUP_ACCEPTANCE.md](B_GROUP_ACCEPTANCE.md) §10、[MIDTERM_HANDOVER.md](MIDTERM_HANDOVER.md) §4） |
| 公网 HTTPS 隧道 | `cloudflared tunnel --url http://127.0.0.1:8000` | 出站连接，无本地端口 | 生成 `https://<random>.trycloudflare.com` |
| C 组研究数据 | 同进程 `/api/research/*` + SQLite | — | 第二轮起随集成分支一起部署；当前部署值见 §1.4 |

### 1.3 当前公网地址与运行状态

| 项目 | 值 |
| --- | --- |
| 公网 API | **当前（第三轮）**：<https://decide-representative-sussex-finding.trycloudflare.com>（2026-12-06 约 21:50 重建）；**旧地址已失效**：<https://searches-alleged-stay-zshops.trycloudflare.com>（第二轮隧道约 7 小时后被 Cloudflare 回收，DNS 不存在/HTTP 530/握手超时） |
| 运行代码版本 | **集成分支 `integration/midterm-abc` @ `7988d8b`（第三轮：B 组后端 + C 组研究数据模块 + A 组前端接线，候选集成版本，未合并 `main`；最新以 `git log` 为准）** |
| 健康检查 | `GET /api/health` → 200，`env=production`，返回 `version=1.0.0`、`uptime_seconds`、三类会话计数（第三轮 21:52:55 实测 uptime 27905 s） |
| TLS | TLSv1.3 / `TLS_AES_256_GCM_SHA384`；证书 CN=`trycloudflare.com`，签发者 WE1（Google Trust Services），有效期至 **2027-03-03 23:00:34 GMT** |
| 生产模式收敛 | `/docs`、`/redoc`、`/openapi.json`、`/api/games` 均返回 404 |
| CORS | 放行 `https://orionfy.github.io` 与本机开发端口；未知来源不返回 `Access-Control-Allow-Origin` |
| C 组研究数据 | `/api/research/*` 已挂载；`/api/research/notice` 返回 `version=midterm-v1`；当前 `dataset=development`（详见 §1.4）；未配置导出令牌，导出 503 属预期 |
| 前端连接方式 | 根目录 `api-config.js` 的 `DEPLOYED_API_BASE` 已指向当前新地址；或页面 URL 加 `?api=<地址>` 临时验证 |
| 隧道失效记录 | **第三轮真实事件**：旧地址失效（后端本机仍正常）→ 重建新隧道 → 更新 `api-config.js` 并推送；新地址约 1.0 s 恢复 200。详见 [evidence/round3/tunnel_failure_recovery.md](evidence/round3/tunnel_failure_recovery.md) / `.json` |
| 线上前端站点 | <https://orionfy.github.io/fanzha-ark/>（GitHub Pages，由 `main` 构建）。当前 `origin/main`=`c31d21d`（A 组 Ark V11）**尚未包含**统一 API 配置（`api-config.js`/`research-client.js`），公网打开四模块仍请求访问者本机 `127.0.0.1:8000`——需按 [B_GROUP_ACCEPTANCE.md](B_GROUP_ACCEPTANCE.md) §10 / [MIDTERM_HANDOVER.md](MIDTERM_HANDOVER.md) §4 的合并方案合入 `main` 后重新验收 |

> 临时地址以演示时 `runtime/public_url.txt` 或 `scripts/start_public_tunnel.ps1` 的终端输出为准；地址每次隧道重启都会变化。

### 1.4 第二轮/第三轮部署补充：集成分支候选版本与 C 组研究数据

> 第二轮（跨组联合验收）把 `main`、A 组前端分支、C 组数据分支合并为集成分支 `integration/midterm-abc` 后，公网 8000 实例**已按该集成分支代码运行**（B+C）。完整的架构速查、启动/重启/隧道恢复命令见 [B_GROUP_DEPLOYMENT.md](B_GROUP_DEPLOYMENT.md)；真实故障恢复演练记录见 [evidence/deployment_recovery_drill.md](evidence/deployment_recovery_drill.md)；第三轮真实隧道失效重建见 [evidence/round3/tunnel_failure_recovery.md](evidence/round3/tunnel_failure_recovery.md)，第三轮复跑见 [TEST_REPORT.md](TEST_REPORT.md) §14。

补充部署事实（2026-12-06 第三轮实测/取证）：

| 项目 | 当前值 | 说明 |
| --- | --- | --- |
| 集成分支 | `integration/midterm-abc` @ `7988d8b`（第三轮，已推送远端；合并 `main c31d21d`、A 组 `bbf0e53`、C 组 `46f95b3`，含第二轮统一接线 `ff12be7`/兼容层修复 `9cedbac` 与第三轮 `40c2422`/`7988d8b`） | 未合并 `main`（遵守"未经确认不合并 main"）；最新状态以 `git log`/PR 页面为准 |
| 公网隧道地址 | 当前 <https://decide-representative-sussex-finding.trycloudflare.com>；旧地址 <https://searches-alleged-stay-zshops.trycloudflare.com> **已于 2026-12-06 约 21:50 失效** | 快速隧道被 Cloudflare 回收（DNS 不存在/HTTP 530/握手超时）；重建后约 1.0 s 恢复 200；`api-config.js` 已更新并推送 |
| 故障恢复实测 | 第二轮：停服约 1 s 后公网 502；重启后本机 **0.09 s**、公网 **0.89 s** 恢复 200（隧道无需重建）。第三轮：真实隧道失效后重建，**约 1.0 s** 恢复 200 | [evidence/deployment_recovery_drill.md](evidence/deployment_recovery_drill.md)、[evidence/round3/tunnel_failure_recovery.md](evidence/round3/tunnel_failure_recovery.md) |
| 第三轮公网验收 | HTTPS **14/14**（21:52:55）、四模块 E2E **78/78**（21:57:45，271.1 s）、公网联合 UI **36/36**（21:57:46） | `docs/evidence/round3/` |
| 恢复后前端重连 | 第二轮 31/31；第三轮公网联合 UI **36/36** | [evidence/public_reconnect_check.md](evidence/public_reconnect_check.md)、[evidence/round3/public_frontend_check.md](evidence/round3/public_frontend_check.md) |
| `ARK_RESEARCH_DB` | `runtime/public_research.sqlite3`（本地运行产物，不入库） | C 组 SQLite 持久化路径；正式部署需持久卷 |
| `ARK_RESEARCH_MODE` | 未设置（默认 `development`） | `formal` 需合规确认后才可启用；development/formal 必须独立数据库 |
| `ARK_RESEARCH_EXPORT_TOKEN` | **未配置** | `/api/research/export.csv` 返回 **503「导出未配置」属预期安全行为**，不是故障；正式导出前由 C 组/部署人注入令牌 |

---

## 2. HTTPS / TLS 验收证据

验收脚本：`scripts/verify_public.py --base-url https://<公网地址>`，输出 Markdown + JSON（`runtime/` 下，归档副本在 `docs/evidence/`）。

2026-12-06T12:11:41 实测 14/14 通过，完整记录见 [`docs/evidence/public_https_verification.md`](evidence/public_https_verification.md)；**第三轮 2026-12-06T21:52:55 在新公网地址（旧隧道失效重建后）复跑 14/14 通过**，记录见 [`docs/evidence/round3/public_https_verification.md`](evidence/round3/public_https_verification.md)：

| 检查项 | 实际结果 |
| --- | --- |
| TLS 证书握手（开启证书校验） | ✅ TLSv1.3 / TLS_AES_256_GCM_SHA384 / CN=trycloudflare.com / WE1 / 至 2027-03-03 |
| HTTPS 健康检查 | ✅ 200，`{"status":"ok","service":"fanzha-ark-api","version":"1.0.0","env":"production",...}` |
| 生产模式运行 | ✅ `env=production` |
| 公网四模块列表接口 | ✅ 场景 9 / 剧本 5 / 谜题 6 / 知识库 10 条 |
| 生产模式关闭 `/docs`、`/redoc`、`/openapi.json`、`/api/games` | ✅ 4 项均 404 |
| CORS 放行 GitHub Pages / 拒绝未知来源 | ✅ `ACAO=https://orionfy.github.io` / `ACAO=None` |
| HTTP 自动跳转 HTTPS | ✅ 301 → `https://.../api/health` |

TLS 证书原始 JSON（摘自证据文件）：

```json
{
  "tls_version": "TLSv1.3",
  "cipher": "TLS_AES_256_GCM_SHA384",
  "subject": {"commonName": "trycloudflare.com"},
  "issuer": {"countryName": "US", "organizationName": "Google Trust Services", "commonName": "WE1"},
  "not_before": "Dec  3 22:13:51 2026 GMT",
  "not_after": "Mar  3 23:00:34 2027 GMT"
}
```

> 说明：TLS 由 Cloudflare 隧道边缘终止，证书由 Cloudflare 提供；本机 Uvicorn 自身不配置证书。这是快速隧道的正常形态，浏览器地址栏为有效 HTTPS。

---

## 3. 快速开始（Windows，演示机标准流程）

### 3.1 首次准备

```powershell
cd C:\Users\12839\Desktop\dachuang\fanzha-ark

# 1) 创建 venv 并安装运行依赖（requirements.txt）
pwsh -File scripts/setup_backend.ps1

# 如需跑测试：额外安装 requirements-dev.txt
pwsh -File scripts/setup_backend.ps1 -WithDev
```

依赖已提供清单：`theater-module/anti-fraud-game/requirements.txt`（运行）与 `requirements-dev.txt`（pytest/httpx/playwright 等测试依赖）。验证环境为 Python 3.10.11；后端兼容 Python 3.10+（`battle/intent.py`、`battle/engine.py` 对 `typing.assert_never` 做了回退）。

### 3.2 启动后端（生产模式）

```powershell
# 生产模式 + 信任隧道/反代注入的客户端 IP 头（限流按真实 IP 区分）
pwsh -File scripts/start_backend.ps1 -AppEnv production -TrustProxyHeaders
```

等价的直接命令：

```powershell
cd theater-module\anti-fraud-game
$env:APP_ENV = "production"
$env:TRUST_PROXY_HEADERS = "1"
.\.venv\Scripts\python.exe -m uvicorn api:app --host 0.0.0.0 --port 8000
```

本机验证：

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/health
# 期望 status=ok、env=production
```

开发模式（保留 `/docs` 与 `/api/games`）：`pwsh -File scripts/start_backend.ps1`（默认 `development`），热重载加 `-Reload`。

### 3.3 启动前端静态服务

```powershell
# 在仓库根目录另开一个终端
python -m http.server 5500
# 浏览器打开 http://127.0.0.1:5500/theater.html
```

> 注意：必须通过 HTTP 静态服务打开页面，**不能双击 `file://` 直接打开**——加固后的 CORS 白名单不放行 `Origin: null`，`file://` 下所有模块会提示"无法连接游戏服务器"。

### 3.4 启动公网 HTTPS 隧道

```powershell
# 前置条件：本机 8000 后端已启动并通过 /api/health
pwsh -File scripts/start_public_tunnel.ps1
```

脚本行为：检查本机后端在线 → 启动 `cloudflared`（首次会自动从 GitHub Releases 下载到 `tools/cloudflared.exe`）→ 从日志解析 `https://xxx.trycloudflare.com` → 写入 `runtime/public_url.txt` 并打印地址。

拿到地址后同步前端配置（二选一）：

```powershell
# 方式 A：修改 api-config.js 中 DEPLOYED_API_BASE 一行（永久生效，建议提交/告知团队）
# 方式 B：演示时页面 URL 加 ?api= 参数，不改代码
http://127.0.0.1:5500/theater.html?api=https://xxx.trycloudflare.com
# 或浏览器控制台：ARK_API_CONFIG.setBaseUrl('https://xxx') 后刷新
```

### 3.5 部署后验收（必做）

```powershell
# 公网 HTTPS/TLS/生产模式/CORS 共 14 项
cd fanzha-ark
.\theater-module\anti-fraud-game\.venv\Scripts\python.exe scripts\verify_public.py `
    --base-url https://<公网地址> `
    --output docs/evidence/public_https_verification.md `
    --output-json docs/evidence/public_https_verification.json
```

期望输出末尾：`检查项 14 项，通过 14 项，失败 0 项`。若失败，按第 7 节逐项排查。

### 3.6 线上 GitHub Pages 前端验收（默认配置，不带 `?api=`）

在 PR #6 合并、GitHub Pages 重新构建后（或合并前的验收窗口内），用真实浏览器验证「普通访问者打开线上网址即可用」：

```powershell
cd fanzha-ark
$env:PYTHONIOENCODING="utf-8"
.\theater-module\anti-fraud-game\.venv\Scripts\python.exe scripts\verify_pages_live.py `
    --pages-url https://orionfy.github.io/fanzha-ark `
    --output docs/evidence/pages_live_verification.md `
    --output-json docs/evidence/pages_live_verification.json
```

2026-12-06 实测 **25/25 通过**：四个模块页面 `window.ARK_API_CONFIG.source=deployed`（使用 `api-config.js` 默认地址，而非 `?api=` 覆盖），
列表数据分别为 9/5/6/10 条且全部来自公网后端，`/api/` 请求无失败、无回环地址；证据
[`docs/evidence/pages_live_verification.md`](evidence/pages_live_verification.md)，截图 `docs/screenshots/pages_live_*.png`。

**隧道地址变化后的完整同步步骤**：

1. `pwsh -File scripts/start_public_tunnel.ps1` 获取新地址；
2. 修改仓库根目录 `api-config.js` 的 `DEPLOYED_API_BASE`；
3. 提交并推送 `main`，等待 GitHub Pages 构建（约 1 分钟）；
4. 重新执行上面的 `verify_pages_live.py` 验收。

---

## 4. 快速开始（Linux / macOS）

```bash
cd fanzha-ark

# 1) 虚拟环境与依赖
python3 -m venv theater-module/anti-fraud-game/.venv
theater-module/anti-fraud-game/.venv/bin/pip install -r theater-module/anti-fraud-game/requirements.txt

# 2) 启动后端（production）
APP_ENV=production TRUST_PROXY_HEADERS=1 \
  bash scripts/start_backend.sh 8000

# 3) 静态前端
python3 -m http.server 5500

# 4) 公网隧道（安装 cloudflared 后）
cloudflared tunnel --url http://127.0.0.1:8000 --no-autoupdate
```

`scripts/start_backend.sh` 使用 `APP_ENV` 环境变量（默认 `development`），端口作为第一个参数（默认 8000）；脚本要求已存在 `.venv`，否则会提示创建命令。

---

## 5. 环境变量

完整清单见 `theater-module/anti-fraud-game/.env.example`（38 行，头部注明"生产不要提交真实密钥"）。启动脚本**不会自动读取 `.env`**，请在启动命令或部署平台的环境变量中设置。

| 变量 | 默认值 | 说明 | 生产建议 |
| --- | --- | --- | --- |
| `APP_ENV` | `development` | `development`/`production`；production 自动关闭 `/docs`、`/redoc`、`/openapi.json`、`/api/games` | **必须 `production`** |
| `HOST` / `PORT` | `0.0.0.0` / `8000` | 监听地址/端口（`python api.py` 时生效；uvicorn 命令行参数优先） | 平台按需 |
| `CORS_ORIGINS` | `https://orionfy.github.io,http://localhost:5500,http://127.0.0.1:5500,http://localhost:8000,http://127.0.0.1:8000,http://localhost:3000,http://127.0.0.1:3000` | 允许跨域的前端来源，逗号分隔；可设为 `*`（不建议） | 只保留实际前端域名 |
| `CORS_ORIGIN_REGEX` | `https?://(localhost\|127\.0\.0\.1)(:\d+)?` | 额外允许的本机来源正则，便于本地任意端口联调 | 生产可收紧或留空 |
| `SESSION_TTL_SECONDS` | `1800`（30 分钟） | 内存会话闲置回收阈值 | 默认即可 |
| `CLEANUP_INTERVAL_SECONDS` | `300`（5 分钟） | 后台清理任务周期 | 默认即可 |
| `MAX_SESSIONS` | `2000` | 单进程内存会话总量上限（剧场+实战营+海龟汤），达到后建局返回 503 | 按内存调整 |
| `RATE_LIMIT_ENABLED` | `1` | 是否开启限流 | `1` |
| `RATE_LIMIT_PER_MINUTE` | `600` | 每 IP 每分钟普通 API 请求上限 | 默认或收紧 |
| `RATE_LIMIT_START_PER_MINUTE` | `30` | 每 IP 每分钟"创建会话"请求上限（剧场/实战营/海龟汤 start） | 默认 |
| `RATE_LIMIT_BURST` | `120` | 令牌桶容量（瞬时突发允许量） | 默认 |
| `MAX_REQUEST_BYTES` | `65536`（64KB） | POST/PUT/PATCH 请求体大小上限，超出返回 413 | 默认 |
| `TRUST_PROXY_HEADERS` | `0` | 是否信任反代/隧道注入的 `CF-Connecting-IP`/`X-Forwarded-For` 头 | **隧道/反代后设 `1`**；仅当前置反代是唯一入口时开启 |
| `ENABLE_DOCS` | production 下 `0` | 是否开放 `/docs`、`/redoc`、`/openapi.json` | 生产保持关闭 |
| `ENABLE_DEBUG_ENDPOINTS` | production 下 `0` | 是否开放调试查询接口 `/api/games`（会暴露内存会话 ID） | 生产保持关闭 |
| `ARK_RESEARCH_DB` | 默认 `~/.local/share/fanzha-ark/{development,formal}.sqlite3`；**当前部署 `runtime/public_research.sqlite3`** | C 组研究数据 SQLite 路径（同进程 `/api/research/*`） | 持久卷 + 权限 0600，不得位于静态公开目录 |
| `ARK_RESEARCH_MODE` | `development`（默认，当前未设置） | 数据集标记；`formal` 为正式研究环境 | **当前保持 development**；formal 需合规确认 + 独立数据库 |
| `ARK_RESEARCH_EXPORT_TOKEN` | 未配置（当前） | 研究数据 CSV 导出授权令牌；未配置时 `/api/research/export.csv` 返回 **503（预期安全行为）** | 由部署平台密钥注入，禁止入库/前端/URL |

> 重要：`TRUST_PROXY_HEADERS=1` 时，若后端可被绕过反代直连，则客户端可伪造 `X-Forwarded-For` 绕过限流。仅当"反代/隧道是唯一入口"时开启。

---

## 6. 生产模式下的行为

| 行为 | 生产模式表现 | 实现位置 |
| --- | --- | --- |
| API 文档 | `/docs`、`/redoc`、`/openapi.json` 不注册（404） | `api.py` + `config.py` |
| 调试接口 | `/api/games` 不注册（404），避免枚举内存会话 | `api.py` |
| 健康检查 | `GET /api/health` 始终可用、不限流；返回 `status/service/version/env/uptime_seconds/sessions` | `api.py`、`middleware.py` |
| 安全响应头 | `X-Request-ID`、`X-Content-Type-Options: nosniff`、`X-Frame-Options: DENY`、`Referrer-Policy: no-referrer`、`Permissions-Policy`、API 响应 `Cache-Control: no-store` | `middleware.py` |
| 请求体上限 | 超过 `MAX_REQUEST_BYTES`（默认 64KB）→ 413 `{"detail":"请求体过大（上限 65536 字节）"}` | `middleware.py` |
| 限流 | 普通 600/min（突发 120）、建局 30/min（突发 15），超限 → 429 `{"detail":"请求过于频繁，请稍后再试"}` + `Retry-After`；`/api/health` 与 OPTIONS 豁免 | `middleware.py` |
| 容量保护 | 会话总量达到 `MAX_SESSIONS` 后建局 → 503 `{"detail":"在线训练人数较多，服务器繁忙，请稍后再试"}` + `Retry-After: 30` | `middleware.py`、`capacity.py` |
| 异常处理 | 未捕获异常 → 统一 JSON 500（含 `request_id`，不含堆栈/内部路径）；记录服务端日志（不含请求体） | `middleware.py` |
| CORS | 白名单来源放行；未知来源不返回 `ACAO`（预检 400） | `api.py`、`config.py` |

---

## 7. 启动 / 停止 / 重启 / 故障恢复

### 7.1 Windows 常用命令

```powershell
# 查看 8000 端口占用
Get-NetTCPConnection -LocalPort 8000 -State Listen

# 停止占用 8000 的后端（谨慎：确认 PID 属于本项目的 uvicorn）
Get-NetTCPConnection -LocalPort 8000 -State Listen | ForEach-Object { Stop-Process -Id $_.OwningProcess -Force }

# 重启后端（生产模式）
pwsh -File scripts/start_backend.ps1 -AppEnv production -TrustProxyHeaders

# 健康检查
Invoke-RestMethod http://127.0.0.1:8000/api/health
```

```bash
# Linux：查看/停止 8000 端口
ss -ltnp | grep :8000
kill <PID>
# 重启
APP_ENV=production TRUST_PROXY_HEADERS=1 bash scripts/start_backend.sh 8000
```

### 7.2 隧道重启

隧道进程停止/重启后**公网地址会变化**，必须同步前端：

1. 重新执行 `pwsh -File scripts/start_public_tunnel.ps1`（或重启原 cloudflared 进程；第三轮已把地址等待窗口提升至 120 s）；
2. 读取新地址：`runtime/public_url.txt`；
3. 把 `api-config.js` 的 `DEPLOYED_API_BASE` 改为新地址（或演示临时用 `?api=<新地址>`）；
4. 浏览器强刷页面，重新执行 `scripts/verify_public.py` 验收。

> 第三轮真实事件（2026-12-06 约 21:50）：旧隧道地址被 Cloudflare 回收（DNS 不存在/HTTP 530/握手超时，本机后端仍正常），已按上述流程重建新隧道 <https://decide-representative-sussex-finding.trycloudflare.com> 并更新 `api-config.js`；完整记录见 [`docs/evidence/round3/tunnel_failure_recovery.md`](evidence/round3/tunnel_failure_recovery.md)，演示前检查清单见 [MIDTERM_HANDOVER.md](MIDTERM_HANDOVER.md) §1.6。

### 7.3 常见故障与恢复

| 现象 | 可能原因 | 恢复步骤 |
| --- | --- | --- |
| 公网 `/api/health` 502/1033 | cloudflared 已停止，或本机后端未运行 | 先确认本机 `http://127.0.0.1:8000/api/health` 200，再重启隧道脚本 |
| 公网地址打不开/DNS 不解析 | 隧道进程已退出或被 Cloudflare 回收（快速隧道域名随进程失效；第三轮真实发生过） | 重启隧道并同步 `api-config.js`，按 [evidence/round3/tunnel_failure_recovery.md](evidence/round3/tunnel_failure_recovery.md) 复验 |
| 前端所有模块提示"无法连接游戏服务器" | 后端未启动、地址不对、或页面是 `file://` 直开 | 检查后端 health；检查 `api-config.js`/`?api=` 指向；改用 `http://127.0.0.1:5500` 打开 |
| 浏览器控制台 CORS 报错 | 前端来源不在白名单（新增域名/GitHub Pages 自定义域名） | 更新 `CORS_ORIGINS`（逗号分隔）后重启后端；本机任意端口已由 `CORS_ORIGIN_REGEX` 放行 |
| 请求返回 429 | 触发限流（普通 600/min，建局 30/min） | 按 `Retry-After` 等待；演示前避免脚本高频建局，或调高 `RATE_LIMIT_*` |
| 请求返回 413 | 请求体超过 64KB | 检查前端是否误传大字段；必要时调高 `MAX_REQUEST_BYTES` |
| 建局返回 503 | 内存会话达到 `MAX_SESSIONS=2000` | 等待 TTL 回收或重启后端；检查是否有异常脚本持续建局 |
| 重启/演示中途对局 404、前端提示重新开始 | 后端重启或 TTL 到期会清空内存会话（预期行为） | 重新开局即可；无持久化数据损失（持久化研究数据由 C 组负责） |
| `/api/research/export.csv` 返回 503「导出未配置」 | `ARK_RESEARCH_EXPORT_TOKEN` 未配置（当前部署即如此） | **预期安全行为，不是故障**；正式导出前注入令牌（见 §5） |
| `/api/research/*` 返回 503/5xx 或研究数据不落库 | SQLite 路径不可写/磁盘满/权限问题 | 检查 `ARK_RESEARCH_DB` 目录权限与剩余空间；训练功能不受影响（研究存储失败不阻断学习） |
| `/docs` 打不开 | production 模式已关闭，属预期 | 本地开发时用 `development` 模式启动 |

---

## 8. 永久部署方案（已备配置，尚未实际部署）

当前公网地址是临时隧道，适合中期演示；正式上线需固定域名。仓库已提供三套配置，任选其一（均需人工提供平台账号）：

| 方案 | 配置文件 | 人工操作 | 说明 |
| --- | --- | --- | --- |
| Render（推荐，免运维） | `deploy/render.yaml` | 注册 Render → 绑定 GitHub → New → Blueprint → 选择 `Orionfy/fanzha-ark` 仓库 | 蓝图已设 `APP_ENV=production`、`TRUST_PROXY_HEADERS=1`、`CORS_ORIGINS=https://orionfy.github.io`、`healthCheckPath=/api/health`、`PYTHON_VERSION=3.12.7`；免费实例会休眠，演示前访问 `/api/health` 预热 |
| Docker（任意云主机） | `deploy/Dockerfile` | 提供云主机与域名 | 构建：`docker build -f deploy/Dockerfile -t fanzha-ark-api .`；运行：`docker run -p 8000:8000 -e CORS_ORIGINS=https://orionfy.github.io fanzha-ark-api`；已内置 HEALTHCHECK 与 `--proxy-headers` |
| Railway / Heroku 类 | `theater-module/anti-fraud-game/Procfile` | 注册平台并绑定仓库 | `web: uvicorn api:app --host 0.0.0.0 --port $PORT --proxy-headers --forwarded-allow-ips="*"` |

部署后检查清单（缺一不可）：

1. `https://<域名>/api/health` 返回 `{"status":"ok", ..., "env":"production"}`；
2. `CORS_ORIGINS` 包含实际前端域名（如 `https://orionfy.github.io`）；
3. `APP_ENV=production`（验证 `/docs`、`/redoc`、`/openapi.json`、`/api/games` 均为 404）；
4. 反代/平台后设置 `TRUST_PROXY_HEADERS=1`，限流按真实客户端 IP 区分；
5. 平台健康检查路径填 `/api/health`；
6. 把永久域名写入 `api-config.js` 的 `DEPLOYED_API_BASE` 并重新部署前端；
7. 运行 `scripts/verify_public.py --base-url https://<域名>` 得到 14/14。

> 责任边界：以上第 1–7 步需要平台账号/域名/人工点击，B 组本次未执行，因此**不能宣称已完成永久部署**；已做的部分是配置编写、静态审查与临时隧道公网验证。

---

## 9. 已知限制

1. **公网地址临时**：Cloudflare 快速隧道域名随机且随进程重启变化，需同步 `api-config.js`；**第三轮已真实发生一次隧道被回收事件**（旧地址约 7 小时后失效，见 [evidence/round3/tunnel_failure_recovery.md](evidence/round3/tunnel_failure_recovery.md)）；不建议把该地址写死在文档/答辩材料中作为永久地址，演示前按 [MIDTERM_HANDOVER.md](MIDTERM_HANDOVER.md) §1.6 检查。
2. **依赖演示机常开联网**：隧道与后端均运行在本机；机器休眠/断网/关机对公网不可用。中期演示前需提前开机预热。
3. **内存会话不持久**：对局状态在单进程内存，重启即清空（API 返回 404，前端引导重开）；持久化研究数据由 C 组方案负责，两者边界独立。
4. **单 worker 限流**：限流/容量计数在进程内，多 worker 或多实例部署时配额不共享；正式扩容需引入共享存储或网关限流。
5. **真实客户端 IP**：隧道后若不设 `TRUST_PROXY_HEADERS=1`，所有公网请求在限流器看来都是 `127.0.0.1`，会共享同一令牌桶。
6. **会话无鉴权**：持有会话 ID 即可操作对局（IDOR，审计 P1-02 已评估为当前匿名玩法下的可接受风险）；缓解措施为 uuid4 不可枚举 + production 关闭 `/api/games`。公网长期开放写入前建议增加会话 ticket/鉴权。
7. **供应链**：`scripts/start_public_tunnel.ps1` 下载 `cloudflared` 未校验哈希；`deploy/Dockerfile` 以 root 运行且基础镜像未固定 digest。仅为演示便利，正式上线前应补校验与镜像加固。
8. **前端静态站点与 API 分离**：GitHub Pages 为 HTTPS，API 必须为 HTTPS（隧道满足）；若换 HTTP API 会被浏览器混合内容拦截。

---

## 10. 命令速查

```powershell
# 安装/启动/隧道
pwsh -File scripts/setup_backend.ps1
pwsh -File scripts/start_backend.ps1 -AppEnv production -TrustProxyHeaders
pwsh -File scripts/start_public_tunnel.ps1
python -m http.server 5500

# 探活
Invoke-RestMethod http://127.0.0.1:8000/api/health

# 验收（本机四模块 78 项 / 公网四模块 78 项 / 稳定性 28 项 / 公网 HTTPS 14 项）
cd theater-module\anti-fraud-game
.\.venv\Scripts\python.exe ..\..\scripts\e2e_full_flow.py
.\.venv\Scripts\python.exe ..\..\scripts\e2e_full_flow.py --base-url https://<公网地址>
.\.venv\Scripts\python.exe ..\..\scripts\stability_check.py
.\.venv\Scripts\python.exe ..\..\scripts\verify_public.py --base-url https://<公网地址>

# 回归测试
.\.venv\Scripts\python.exe -m pytest -q

# 第二轮联合验收（集成分支）
.\.venv\Scripts\python.exe ..\..\scripts\knowledge_data_integration_check.py   # 知识库×C组数据链路 28 项
.\.venv\Scripts\python.exe ..\..\scripts\joint_ui_check.py --help               # 浏览器联合 UI（5500+8001，第三轮 36 项）
.\.venv\Scripts\python.exe ..\..\scripts\verify_public.py --base-url https://<公网地址>   # 公网 HTTPS 14 项
.\.venv\Scripts\python.exe ..\..\scripts\e2e_full_flow.py --base-url https://<公网地址>   # 公网 E2E 78 项

# 第三轮一键复跑（在仓库根目录；证据写入 docs/evidence/round3/）
pwsh -NoProfile -ExecutionPolicy Bypass -File scripts/run_round3_acceptance.ps1
# 版本状态核查（git + GitHub API，写入 docs/evidence/round3/version_status.*）
.\.venv\Scripts\python.exe ..\..\scripts\check_version_status.py
```

---

> 证据索引：第一/二轮——公网 HTTPS 14/14 → [`docs/evidence/public_https_verification.md`](evidence/public_https_verification.md)；联调 78/78 → [`docs/evidence/e2e_local.md`](evidence/e2e_local.md)、[`docs/evidence/e2e_public.md`](evidence/e2e_public.md)；稳定性 28/28 → [`docs/evidence/stability.md`](evidence/stability.md)；回归 pytest（第一轮 76 passed；第二轮/80 项）→ [`docs/evidence/pytest_output.txt`](evidence/pytest_output.txt)；故障恢复演练 → [`docs/evidence/deployment_recovery_drill.md`](evidence/deployment_recovery_drill.md)、知识库×C组数据链路 28/28 → [`docs/evidence/knowledge_data_integration.md`](evidence/knowledge_data_integration.md)、联合 UI 31/31 → [`docs/evidence/joint_ui_check.md`](evidence/joint_ui_check.md)、公网重连 31/31 → [`docs/evidence/public_reconnect_check.md`](evidence/public_reconnect_check.md)；第二轮回归明细见 [TEST_REPORT.md](TEST_REPORT.md) §13。
>
> **第三轮**（2026-12-06 21:50–21:58，新公网地址）：隧道失效重建 → [`docs/evidence/round3/tunnel_failure_recovery.md`](evidence/round3/tunnel_failure_recovery.md)；`pytest 80/80` → [`round3/pytest_output.txt`](evidence/round3/pytest_output.txt)；前端单测 4/4 → [`round3/frontend_unit_tests.txt`](evidence/round3/frontend_unit_tests.txt)；知识库链路 28/28 → [`round3/knowledge_data_integration.md`](evidence/round3/knowledge_data_integration.md)；联合 UI 本地 36/36 → [`round3/joint_ui_check_local.md`](evidence/round3/joint_ui_check_local.md)；公网 HTTPS 14/14 → [`round3/public_https_verification.md`](evidence/round3/public_https_verification.md)；公网 E2E 78/78 → [`round3/e2e_public.md`](evidence/round3/e2e_public.md)；公网联合 UI 36/36 → [`round3/public_frontend_check.md`](evidence/round3/public_frontend_check.md)；版本状态 → [`round3/version_status.md`](evidence/round3/version_status.md)。第三轮明细见 [TEST_REPORT.md](TEST_REPORT.md) §14，跨组验收与交接见 [JOINT_ACCEPTANCE.md](JOINT_ACCEPTANCE.md)、[MIDTERM_HANDOVER.md](MIDTERM_HANDOVER.md)。
