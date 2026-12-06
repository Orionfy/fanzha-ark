# 《反诈方舟》公网部署与故障恢复速查（B 组 · 第二轮联合验收交付件）

- 文档版本：v1.0，2026-12-06（第二轮：服务稳定性、API 统一与跨组联合验收）
- 文档定位：**故障恢复速查 / 验收交付件**。完整部署运维手册（首次准备、Linux 命令、环境变量全表、永久部署方案）见 [DEPLOYMENT.md](DEPLOYMENT.md)；线上 HTTPS 验收明细见 [evidence/public_https_verification.md](evidence/public_https_verification.md)。本文不重复手册全文，只提供"当前怎么跑、挂了怎么判、怎么恢复、恢复后怎么验"。
- 被测代码：集成分支 `integration/midterm-abc`（B 组后端 + C 组研究数据模块 + A 组前端接线），HEAD `35272b5`（统一接线 `ff12be7` + A 组兼容层修复 `9cedbac` + 第二轮脚本/证据/文档提交；最新以 `git log` 为准）
- 公网 API（临时地址）：<https://searches-alleged-stay-zshops.trycloudflare.com>
- 相关文档：[API_INTEGRATION.md](API_INTEGRATION.md)（三组统一 API 配置与协议）、[KNOWLEDGE_DATA_INTEGRATION.md](KNOWLEDGE_DATA_INTEGRATION.md)（知识库 × C 组数据链路）、[B_GROUP_ACCEPTANCE.md](B_GROUP_ACCEPTANCE.md)（第二轮验收）、[TEST_REPORT.md](TEST_REPORT.md)（测试记录）

> 一句话结论：后端以 **production 模式**运行在 `127.0.0.1:8000`，由 **Cloudflare 快速隧道**提供公网 HTTPS，前端为静态页面（本机 5500 验收 / 线上 GitHub Pages），C 组研究数据落在独立 SQLite。真实演练结果：后端停服约 1 秒后公网返回 502；重启后本机约 **0.09 s**、公网约 **0.89 s** 恢复 200（隧道无需重建）；隧道重建演练的新地址可用且原隧道不中断。

---

## 1. 当前服务架构

```text
浏览器（本机验收：http://127.0.0.1:5500；线上：GitHub Pages 静态站点）
   │  HTTPS（公网）
   ▼
Cloudflare Quick Tunnel（cloudflared，TLS 终止，随机域名 *.trycloudflare.com）
   │  http://127.0.0.1:8000（本机回环回源；后端不直接对外监听公网）
   ▼
Uvicorn（APP_ENV=production，单 worker）
   └─ theater-module/anti-fraud-game/api.py
        ├─ B 组：/api/health、/api/scenarios、/api/game/*、/api/battle/*、/api/soup/*、/api/knowledge/*
        │        会话状态在进程内存（theater/battle/soup 三类 + 知识库 quiz 会话，TTL 30 分钟）
        └─ C 组：/api/research/*（知情同意 / 个人档案 / 导出）
                 └─ SQLite：ARK_RESEARCH_DB=runtime/public_research.sqlite3（本地运行产物，不入库）
```

| 层 | 组件 | 当前形态 | 说明 |
| --- | --- | --- | --- |
| 公网入口 | Cloudflare 快速隧道 | `cloudflared tunnel --url http://127.0.0.1:8000 --no-autoupdate` | 无需账号；域名随进程变化；地址写入 `runtime/public_url.txt` |
| API 服务 | Uvicorn + FastAPI | `python -m uvicorn api:app --host 127.0.0.1 --port 8000 --proxy-headers --forwarded-allow-ips=*` | `APP_ENV=production`、`TRUST_PROXY_HEADERS=1`，仅监听回环 |
| 训练模块 | 剧场 / 实战营 / 海龟汤 / 知识库 | 同一进程、同端口挂载 | 会话在内存，重启清空（预期行为） |
| 研究数据 | C 组 `/api/research/*` | 同一进程挂载，SQLite 持久化 | 当前为 `development` 数据集；导出令牌未配置（导出返回 503 属预期） |
| 前端 | 静态 HTML/JS | 本机 5500 验收；线上 GitHub Pages | 后端地址唯一来源为根目录 `api-config.js`（见 API_INTEGRATION.md） |

> 本地联调另有两个仅用于验收的旁路实例：**8001 集成后端**（`joint_ui_check.py` 直连，不暴露公网）与 **5500 静态服务**。它们不属于公网部署链路，公网流量只走 `隧道 → 127.0.0.1:8000`。

### 1.1 当前部署代码版本

| 项目 | 值 | 取证方式 |
| --- | --- | --- |
| 集成分支 | `integration/midterm-abc`，HEAD `35272b5`（统一接线 `ff12be7` + 兼容层修复 `9cedbac` + 第二轮脚本/证据/文档提交）；远端已推送 | `git log -1 --format="%h %ci %s" integration/midterm-abc` |
| 合并来源 | `main` `c31d21d`（A 组 Ark V11 前端发布）、A 组 `origin/dot/ark-midterm-a` `bbf0e53`、C 组 `origin/feature/c-group-data` `46f95b3`；合并提交 `c396ca0`、`ff2c023`、`f3ad016` | `git log --oneline -6` |
| 集成分支提交 | `ff12be7 feat(integration): 统一 API 地址来源并完成 A/B/C 前端脚本接线`（4 文件，+20/−5）；`9cedbac fix(integration): A 组 API 兼容层保留本地回退，前端单测全部通过`（2 文件，+34/−5） | `git show --stat ff12be7`、`git show --stat 9cedbac` |
| 公网运行实例 | 以集成分支代码（B 组后端 + C 组研究数据模块）运行 | `/api/health` 返回 `version=1.0.0 env=production`；`/api/research/notice` 返回 `midterm-v1`（见 [deployment_recovery_drill.md](evidence/deployment_recovery_drill.md) §4） |

> 时效性说明：B 组 PR #6（`b-group/backend-deploy` → `main`）与集成分支的最新提交/可合并状态**以 PR #6 页面与最新 `git log` 为准**，本文不把某一次快照当作最终状态。

### 1.2 当前公网运行状态（2026-12-06 14:07–14:09 实测）

| 项目 | 实测值 | 证据 |
| --- | --- | --- |
| 公网健康检查 | HTTP 200，`{"status":"ok","service":"fanzha-ark-api","version":"1.0.0","env":"production","uptime_seconds":7346,...}` | [deployment_recovery_drill.md](evidence/deployment_recovery_drill.md) §1 |
| 四模块列表接口 | 剧场 9 / 实战营 5 / 海龟汤 6 / 知识库 10 | 同上 §4 |
| C 组研究说明接口 | `/api/research/notice` 200，`version=midterm-v1` | 同上 §4 |
| CORS | `Access-Control-Allow-Origin: https://orionfy.github.io`；未知来源不返回 ACAO | 同上 §4、[public_https_verification.md](evidence/public_https_verification.md) |
| 生产模式收敛 | `/docs`、`/redoc`、`/openapi.json`、`/api/games` 均 404 | [public_https_verification.md](evidence/public_https_verification.md) |
| HTTPS/TLS | TLSv1.3 / `TLS_AES_256_GCM_SHA384` / CN=`trycloudflare.com` / 至 2027-03-03 | 同上（14/14） |

---

## 2. 服务启动方式

### 2.1 Windows（演示机标准流程）

```powershell
cd C:\Users\12839\Desktop\dachuang\fanzha-ark

# 首次：创建 venv 并安装依赖（见 DEPLOYMENT.md 3.1）
pwsh -File scripts/setup_backend.ps1

# 启动后端（生产模式 + 信任隧道注入的客户端 IP 头）
pwsh -File scripts/start_backend.ps1 -AppEnv production -TrustProxyHeaders
```

等价的直接命令（与当前公网实例一致）：

```powershell
cd theater-module\anti-fraud-game
$env:APP_ENV = "production"
$env:TRUST_PROXY_HEADERS = "1"
.\.venv\Scripts\python.exe -m uvicorn api:app --host 127.0.0.1 --port 8000 `
    --proxy-headers --forwarded-allow-ips="*"
```

### 2.2 Linux / macOS

```bash
cd fanzha-ark
APP_ENV=production TRUST_PROXY_HEADERS=1 bash scripts/start_backend.sh 8000
```

### 2.3 关键环境变量（本次部署实际取值）

| 变量 | 本次部署取值 | 作用 | 完整说明 |
| --- | --- | --- | --- |
| `APP_ENV` | `production` | 关闭 `/docs`、`/redoc`、`/openapi.json`、`/api/games` | [DEPLOYMENT.md](DEPLOYMENT.md) §5 |
| `TRUST_PROXY_HEADERS` | `1` | 隧道后按真实客户端 IP 限流 | 同上 |
| `CORS_ORIGINS` | `https://orionfy.github.io` + 本机 5500/8000 端口 | 前端来源白名单 | 同上 |
| `ARK_RESEARCH_DB` | `runtime/public_research.sqlite3` | C 组研究数据 SQLite 路径（本地运行产物） | [KNOWLEDGE_DATA_INTEGRATION.md](KNOWLEDGE_DATA_INTEGRATION.md) |
| `ARK_RESEARCH_MODE` | 未设置（默认 `development`） | 数据集标记；`formal` 需合规确认后才可启用 | 同上 |
| `ARK_RESEARCH_EXPORT_TOKEN` | **未配置** | 未配置时 `/api/research/export.csv` 返回 503（安全默认） | 同上 |

> 完整环境变量表（TTL、限流、请求体大小、`MAX_SESSIONS` 等）见 [.env.example](../theater-module/anti-fraud-game/.env.example) 与 [DEPLOYMENT.md](DEPLOYMENT.md) §5，本文不重复。

### 2.4 启动成功判据

1. 本机 `GET http://127.0.0.1:8000/api/health` 返回 200 且 `env=production`；
2. 8000 端口有监听（`Get-NetTCPConnection -LocalPort 8000 -State Listen`）；
3. 公网 `<地址>/api/health` 返回 200；
4. `/docs` 返回 404（production 收敛）。

---

## 3. 公网隧道：启动、失效判断与重建

### 3.1 启动方式

```powershell
# 前置条件：本机 8000 后端已在线（脚本会先探活）
pwsh -File scripts/start_public_tunnel.ps1
```

脚本行为（`scripts/start_public_tunnel.ps1`）：探活本机后端 → 启动 `cloudflared`（首次自动下载到 `runtime/tools/cloudflared.exe`；该目录已被 `.gitignore` 忽略）→ 从 `runtime/cloudflared.log` 解析 `https://*.trycloudflare.com` → 写入 `runtime/public_url.txt` 并打印地址与 PID。

拿到地址后**必须同步前端**（只改一处）：

```javascript
// 仓库根目录 api-config.js
var DEPLOYED_API_BASE = 'https://<新地址>.trycloudflare.com';
```

临时验证可页面加 `?api=https://<新地址>`，或控制台 `ARK_API_CONFIG.setBaseUrl('https://<新地址>')` 后刷新（不改代码、不落盘）。

### 3.2 如何判断"后端挂了"还是"隧道挂了"

| 现象 | 判定 | 依据 |
| --- | --- | --- |
| 公网 `/api/health` 返回 **502/1033 或超时**，本机 `127.0.0.1:8000/api/health` 也不通 | **后端不可用**（隧道仍在，源站挂） | 演练：停服后 1.04 s 公网返回 502，同时本机 8000 无监听 |
| 公网 502，但本机 8000 正常 | 隧道→源站链路异常（端口/回源地址错误、本机防火墙） | 对照本机 health 与 `cloudflared` 日志 |
| 公网地址 DNS 不解析/域名彻底失效，本机健康 | **隧道已退出**（快速隧道域名随进程失效） | `cloudflared` 进程不存在；`runtime/cloudflared.log` 无新输出 |
| 公网 429 / 503（JSON） | 服务在线，触发限流/容量保护 | 响应含 `Retry-After`；见 [DEPLOYMENT.md](DEPLOYMENT.md) §7.3 |

实战判定顺序：① 本机 `GET /api/health` → ② 8000 端口监听与进程 → ③ 公网 `/api/health` → ④ `runtime/public_url.txt` 地址是否仍解析（地址能解析但 502 = 隧道在、源站挂）→ ⑤ `cloudflared` 进程与日志。

### 3.3 隧道重建方法（不影响现有服务先验证）

1. 保持现有隧道与后端不动，再启动**第二条**隧道：`pwsh -File scripts/start_public_tunnel.ps1`；
2. 验证新地址 `/api/health` 200；
3. 新地址可用后，修改 `api-config.js` 的 `DEPLOYED_API_BASE` 并发布前端；
4. 停掉旧隧道进程（`Stop-Process -Id <旧PID>`），把 `runtime/public_url.txt` 更新为新地址；
5. 复验：`scripts/verify_public.py --base-url https://<新地址>` 得到 14/14。

> 真实演练（2026-12-06T14:09:06）：第二条隧道地址 `https://biodiversity-anime-commerce-unwrap.trycloudflare.com` 健康检查 200，**原隧道同时 200**（演练未中断现有公网服务）；演练后清理，`runtime/public_url.txt` 恢复为当前生产地址。

---

## 4. 后端重启方法

```powershell
# Windows：确认 8000 端口占用进程属于本项目 uvicorn 后再停止
Get-NetTCPConnection -LocalPort 8000 -State Listen | Select-Object LocalAddress,LocalPort,OwningProcess
Stop-Process -Id <PID> -Force

# 重新启动（生产模式）
pwsh -File scripts/start_backend.ps1 -AppEnv production -TrustProxyHeaders
```

```bash
# Linux：查看/停止/重启
ss -ltnp | grep :8000
kill <PID>
APP_ENV=production TRUST_PROXY_HEADERS=1 bash scripts/start_backend.sh 8000
```

重启后的已知预期行为：

- **隧道无需重建**，公网地址不变，`/api/health` 在约 1 秒内自动恢复 200（演练实测 0.89 s）；
- 内存会话（剧场/实战营/海龟汤/知识库抽题）全部清空，旧会话请求返回 404，前端提示重开（预期行为）；
- C 组研究数据不受影响：SQLite 已落库的同意状态、档案、事件在重启后完整保留（见 [KNOWLEDGE_DATA_INTEGRATION.md](KNOWLEDGE_DATA_INTEGRATION.md) 重启恢复 4/4）。

---

## 5. 恢复后接口验证方法与命令

```powershell
cd C:\Users\12839\Desktop\dachuang\fanzha-ark
$API = "https://searches-alleged-stay-zshops.trycloudflare.com"

# 1) 健康检查（最快判据）
Invoke-RestMethod "$API/api/health"

# 2) 四模块列表接口（9 / 5 / 6 / 10）+ C 组研究说明
Invoke-RestMethod "$API/api/scenarios"
Invoke-RestMethod "$API/api/battle/scenarios"
Invoke-RestMethod "$API/api/soup/puzzles"
Invoke-RestMethod "$API/api/knowledge/topics"
Invoke-RestMethod "$API/api/research/notice"

# 3) 公网 HTTPS / TLS / 生产模式 / CORS 全量 14 项（推荐）
.\theater-module\anti-fraud-game\.venv\Scripts\python.exe scripts\verify_public.py `
    --base-url $API `
    --output docs/evidence/public_https_verification.md `
    --output-json docs/evidence/public_https_verification.json

# 4) 公网四模块端到端 78 项（完整业务回归）
.\theater-module\anti-fraud-game\.venv\Scripts\python.exe scripts\e2e_full_flow.py `
    --base-url $API `
    --output docs/evidence/e2e_public.md `
    --output-json docs/evidence/e2e_public.json
```

期望：健康检查 200 且 `env=production`；列表条数 9/5/6/10；`verify_public.py` 末尾 `检查项 14 项，通过 14 项，失败 0 项`；`e2e_full_flow.py` 输出 `检查项 78 项，通过 78 项`。
恢复后的**浏览器前端重连**验证见 `scripts/joint_ui_check.py`（31 项，真实 Chrome；默认 `--front-url http://127.0.0.1:5500`、`--api-base http://127.0.0.1:8001`，验公网时用 `--api-base <恢复后的公网地址>`），本轮已实测 31/31（见 §6）。

---

## 6. 真实恢复演练记录

完整原始记录（含探测 JSON、时间线、SQLite/服务快照）：[docs/evidence/deployment_recovery_drill.md](evidence/deployment_recovery_drill.md) / [.json](evidence/deployment_recovery_drill.json)。摘要：

| 阶段 | 时间（2026-12-06，UTC+8） | 实测结果 |
| --- | --- | --- |
| 演练前 | 14:07:33 | 公网健康 200（`env=production`，uptime 7346 s）；本机 200（uptime 7347 s） |
| 后端异常停止 | 14:07:48 | 公网 `/api/health` 探测 **1.04 s 后返回 502**（Cloudflare 源站不可达）；本机 8000 无监听 |
| 重启后端 | 14:07:56 | — |
| 恢复 | 14:07:56 起 | 本机 `/api/health` **约 0.09 s** 恢复 200；公网 **约 0.89 s** 恢复 200（`uptime_seconds=2`，**隧道无需重建**） |
| 接口复验 | 14:08:07 | `/api/scenarios` 200(9)、`/api/battle/scenarios` 200(5)、`/api/soup/puzzles` 200(6)、`/api/knowledge/topics` 200(10)、`/api/research/notice` 200(`midterm-v1`) |
| 恢复后安全复验 | 14:08:07 | CORS `ACAO=https://orionfy.github.io`；`/docs` 404（生产收敛保持） |
| 隧道重建演练 | 14:09:06 | 第二条隧道新地址健康 200；原隧道同时 200；演练后原地址恢复为生产记录 |
| 前端重新连接 | 14:08:13 | 真实浏览器四模块 + 知识库自测 + 研究数据同意/写入/档案读取 **31/31 通过**（[public_reconnect_check.md](evidence/public_reconnect_check.md)） |

---

## 7. 当前方案局限与风险

| # | 局限 | 影响 | 缓解 / 后续 |
| --- | --- | --- | --- |
| 1 | **临时隧道地址** | 域名随 `cloudflared` 进程重启变化，前端地址需同步 `api-config.js` 并重新发布 | 演示前核对 `runtime/public_url.txt`；永久固定域名需永久部署（§8） |
| 2 | **依赖演示机常开联网** | 机器休眠/断网/关机 → 公网不可用 | 演示前预热；答辩准备本机备用演示 |
| 3 | **单 worker + 内存会话** | 重启清空进行中对局（预期）；无法水平扩容 | 中期演示按单实例部署；扩容需共享会话存储 |
| 4 | **限流/容量计数在进程内** | 多 worker/多实例时配额不共享；隧道后需 `TRUST_PROXY_HEADERS=1` 才按真实 IP 区分 | 当前单 worker 部署已开启该变量；正式扩容改用网关限流 |
| 5 | **C 组数据需持久卷** | 当前为演示机本地文件，机器故障即丢失未备份数据 | 正式部署配置持久卷 + 定期备份（由 C 组数据方案负责，见 [KNOWLEDGE_DATA_INTEGRATION.md](KNOWLEDGE_DATA_INTEGRATION.md)） |
| 6 | **未配置导出令牌** | `/api/research/export.csv` 返回 503（**预期安全行为**，不是故障） | 正式研究导出前由 C 组按合规流程注入 `ARK_RESEARCH_EXPORT_TOKEN` |
| 7 | **会话无鉴权（IDOR 已知边界）** | 持有会话 ID 可操作对局 | 匿名玩法为现有设计；uuid4 不可枚举 + production 关闭 `/api/games`；长期开放写入前需会话 ticket（见 [B_GROUP_ACCEPTANCE.md](B_GROUP_ACCEPTANCE.md) §7） |
| 8 | **无自有证书/固定域名** | 依赖 Cloudflare 提供 TLS | 永久部署方案中由平台/反代提供证书 |

### 测试环境限制说明（如实记录）

本次浏览器联合验收在**本机封闭网络**执行，无法访问外部 CDN（`cdn.jsdelivr.net`、Google Fonts、Unsplash）。为在真实浏览器中稳定验证业务逻辑，`scripts/joint_ui_check.py` 在**浏览器层**（Playwright route）注入了最小 Bootstrap 兜底（`d-none`/`hidden` 等工具类与 Collapse/Modal 空实现），**未修改仓库前端代码**；线上有正常网络的用户仍加载真实 Bootstrap 与字体/图片。该限制不影响本轮所有业务断言（API 请求域名、列表条数、知识库判分、研究数据写入等）。同理，`docs/evidence/` 中部分截图为本地无 CDN 环境下的页面，样式与线上存在差异。

---

## 8. 永久部署方案（已备配置，需平台账号）

当前临时隧道仅适合中期检查/演示；正式上线需固定域名。三套配置已备好并通过静态审查，实际部署需要**平台账号与人工操作**（B 组本次未执行，不能宣称已完成永久部署）：

| 方案 | 配置文件 | 人工操作 |
| --- | --- | --- |
| Render（推荐，免运维） | `deploy/render.yaml` | 注册 Render → 绑定 GitHub → Blueprint 选择 `Orionfy/fanzha-ark` |
| Docker（任意云主机） | `deploy/Dockerfile` | 提供云主机与域名；`docker build -f deploy/Dockerfile -t fanzha-ark-api .` |
| Railway / Heroku 类 | `theater-module/anti-fraud-game/Procfile` | 注册平台并绑定仓库 |

完整步骤、部署后检查清单（7 项）与责任边界见 [DEPLOYMENT.md](DEPLOYMENT.md) §8；**C 组数据持久卷与导出令牌属于永久部署的前置条件**。

---

## 9. 交付验收对照（本轮任务一）

| 验收要求 | 本文对应内容 | 证据 |
| --- | --- | --- |
| 当前服务架构与公网 API 地址 | §1 | [deployment_recovery_drill.md](evidence/deployment_recovery_drill.md) §1 |
| 部署代码版本 | §1.1（集成分支 `35272b5`，最新以 PR #6/git log 为准） | `git log`/`git show` |
| 服务启动方式（Windows/Linux/环境变量） | §2 | 本文 + [DEPLOYMENT.md](DEPLOYMENT.md) §3–5 |
| 隧道启动 / 失效判断 / 重建 / 后端重启 / 恢复后验证 | §3–§5 | 本文 + `scripts/*.ps1` |
| 真实恢复演练记录 | §6 | [deployment_recovery_drill.md](evidence/deployment_recovery_drill.md) / `.json` |
| 当前方案局限性与永久部署方案 | §7–§8 | 本文 + [DEPLOYMENT.md](DEPLOYMENT.md) §8–9 |
| 恢复后前端重连 | §6 | [public_reconnect_check.md](evidence/public_reconnect_check.md)（31/31） |

> 复现提示：所有命令均可在仓库根目录执行；若隧道地址已变化，先按 §3.1 获取新地址并把 `api-config.js` 的 `DEPLOYED_API_BASE` 同步为新地址，再执行 §5 验收命令。
