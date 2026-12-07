# 12月8日联调交接包（B 组）

- 生成时间：2026-12-07（交付日期 12月8日）
- 面向：A 组、C 组、项目负责人
- 数据采集状态：**正式研究数据采集继续关闭**；仅使用开发/合成测试数据
- 当前正式站：`https://orionfy.github.io/fanzha-ark/` 仍为旧版 `main`，PR #7 未合并

---

## 1. HTTPS API 信息

| 项目 | 值 |
| --- | --- |
| API Base URL | **https://class-accidents-proof-careful.trycloudflare.com** |
| 健康检查（liveness） | `GET /api/health` |
| 就绪检查（含研究数据库） | `GET /api/health/ready` |
| 四模块检查 | `/api/scenarios`（9）、`/api/battle/scenarios`（5）、`/api/soup/puzzles`（6）、`/api/knowledge/topics`（10） |
| 研究接口 | `/api/research/notice`、`/api/research/consent`、`/api/research/profile` |
| 当前可用性 | **可用**（2026-12-07 13:22 实测：health 200，ready 200，四模块 200） |
| 后端运行版本 | commit **`334adbb`**（`APP_ENV=production`，API version `1.0.0`） |
| 后端地址 | 本机 `127.0.0.1:8000`，经 Cloudflare 快速隧道对外 |
| 部署性质 | **Cloudflare 快速临时隧道（非永久部署）**；地址可能随隧道进程重建而变化，机器需开机联网 |
| 检测时间/证据 | 2026-12-07 13:22–13:30（UTC+8），`docs/evidence/handover1208/verify.md`、`public_https_verification.md` |

实测结果：TLSv1.3 证书有效（Google Trust Services WE1，有效期至 2027-03-03）；HTTP 自动 301 到 HTTPS；公网四模块 9/5/6/10 条；研究接口 `dataset=development`。

## 2. 前端访问配置

### 2.1 Origin 白名单（CORS，实测）

12月8日交接使用**严格白名单**（运行实例设置 `CORS_ORIGIN_REGEX='^$'`，仅显式来源）：

| 类型 | 值 | 用途 |
| --- | --- | --- |
| 正式页面 | `https://orionfy.github.io` | GitHub Pages 正式站 Origin |
| 本地联调 | `http://127.0.0.1:5500` | 本机静态前端 Origin |
| 本地联调 | `http://localhost:5500` | 本机静态前端 Origin（localhost 写法） |

已实测拒绝：`https://evil.example`、`http://127.0.0.1:9999`、`http://192.168.1.50:5500`（均无 `Access-Control-Allow-Origin`）。未使用通配符 `*`。证据：`docs/evidence/handover1208/verify.md`。

> 三个概念区分：
> - **页面 URL**：`https://orionfy.github.io/fanzha-ark/`（浏览器地址栏）；
> - **HTTP 请求 Origin**：浏览器发请求时自动带的页面源（如 `https://orionfy.github.io`），由 CORS 白名单校验；
> - **API Base URL**：后端地址（当前临时隧道地址），在 `api-config.js` 中配置。

若本地联调使用其他端口（如 5600），需要 B 组在启动时把该 Origin 加入 `CORS_ORIGINS` 并重启后端（当前交接实例只放行上表三条）。

### 2.2 唯一 API 配置文件

- 仓库根目录 **`api-config.js`**：`DEPLOYED_API_BASE` 为公网唯一来源；四个模块 `api.js` 均从 `window.ARK_API_CONFIG.baseUrl`（兼容 `window.ArkApiBase` / `window.ARK_API_BASE_URL`）读取；
- **无需各模块单独改地址**；地址变化时只改 `api-config.js` 一处；
- 临时验证可不改代码：页面 URL 加 `?api=https://新地址`；
- 验证是否生效：浏览器 DevTools Network 查看 `/api/` 请求域名；或页面控制台执行 `window.ARK_API_CONFIG.baseUrl`；
- 已验证：四模块页面均加载 `api-config.js`，无硬编码 `127.0.0.1:8000`；公网请求实测指向上述 API Base。

### 2.3 正式 Pages 的 API 生效条件

正式 Pages 只有在 **PR #7（或后续集成发布）合并并完成 Pages 构建后** 才会加载 `api-config.js`。当前正式站仍是旧版（`api-config.js` 404、模块硬编码回环），**12月9日联合验收请使用本地静态前端（5500）或候选合并树（5600）联调，不要以当前正式 Pages 作为 API 生效依据**。

## 3. 启动、检查与恢复（复用第四轮脚本）

前提：Windows、仓库根目录、已执行过 `scripts/setup_backend.ps1`（Python 3.10 venv + requirements）、8000 端口空闲。

| 操作 | 命令 | 正常输出/说明 |
| --- | --- | --- |
| 启动 | `powershell -File scripts/start_demo.ps1` | 打印端口/数据/日志路径；健康检查成功后退出 0；PID/日志在 `runtime/demo/pids`、`runtime/demo/logs` |
| 检查 | `powershell -File scripts/check_demo.ps1` | 输出 Python/进程/端口/健康/**就绪检查**/版本/数据/四模块/隧道；退出码 0 正常、1 部分异常、2 后端未运行、3 环境问题 |
| 自动验收 | `powershell -File scripts/run_demo_acceptance.ps1` | PASS/FAIL/SKIP + JSON/MD 报告；失败退出非零 |
| 停止 | `powershell -File scripts/stop_demo.ps1` | 只停本脚本启动的演示后端（进程树），保留数据与日志 |
| 数据目录 | `runtime/demo/data/research.sqlite3`（SQLite，开发数据） | 备份：`scripts/backup_demo.ps1`；恢复：`scripts/restore_demo.ps1`（需先停止） |
| 公网隧道 | 独立进程；`powershell -File scripts/start_public_tunnel.ps1 -Port 8000` | 临时隧道，地址变化需同步 `api-config.js`；隧道失效不等于后端故障 |

异常处理：启动报端口占用 → 换端口或人工处理（脚本不误杀）；健康超时 → 看 `runtime/demo/logs/backend-8000.err.log`；恢复备份前必须先 `stop_demo.ps1`。

## 4. 部署版本记录（严禁混为一个版本）

| 环境/对象 | 版本标识 |
| --- | --- |
| B 组分支（远端） | `b-group/backend-deploy` @ **`334adbb`** |
| 后端实际运行版本 | commit **`334adbb`**，`APP_ENV=production`，API `1.0.0`，端口 8000，运行库 `runtime/demo/data/research.sqlite3` |
| 集成分支（联合候选基线） | `integration/midterm-abc` @ **`334adbb`** |
| RC1 冻结提交 | 标签 `rc1-midterm-20261207` → **`fda81df`** |
| RC1.1 可靠性修复标签 | `rc1.1-reliability-20261207` → **`334adbb`** |
| 正式 Pages 当前版本 | 由 `main` **`c31d21d`** 构建（旧版，尚无 `api-config.js`） |
| Pages 候选版本 | PR #7，分支 `release/pages-api-config-rc1` @ **`c40f3bc`**（未合并） |
| A 组 PR #9 | head **`d1af1ee`**（基于集成分支 `334adbb`，未合并） |
| C 组 PR #8 | head **`6db034f`**（基于集成分支 `334adbb`，未合并） |
| B 组 PR #6 | head **`334adbb`**（open、clean，未合并） |

## 5. PR #7 / #8 / #9 兼容性结论（B 组技术验证，不代表合并授权）

详见 `docs/evidence/handover1208/pr_compatibility.md`，摘要：

- **PR #9 + 集成基线**：合并模拟**无冲突**（4 文件）；A 组 6 项前端测试通过（5+1）；6 道情境题数量与内容与基线**完全一致**；即时反馈、不写本地 assessment、不提交服务端 assessment、本地档案/服务端档案分离均经真实浏览器验证通过。
- **PR #8 + 集成基线**：合并模拟**无冲突**（5 文件）；C 组后端测试 5 项通过；知识库/知情同意/研究档案链路正常；按 PR #8 语义，`assessment` 不再写入研究库（`recorded=false`、`latest_assessment=None`），与 PR #9 的“自测仅当次反馈”一致。
- **PR #9 + PR #8 同时合并**：模拟无冲突；候选合并树（本地试验，未推送）后端/前端真实浏览器验证 **21/21 PASS**，四模块统一 API、知识库链路、同意/研究记录、档案均通过。
- **PR #7**：仅含 9 个前端接线文件（`api-config.js` + 四模块 html/api.js），与 PR #8/#9 的改动文件**无重叠**；但它与集成分支已有的统一配置版本在同样 9 个文件上重叠。建议：
  1. 若 12月9日前只需修复正式 Pages，可单独评审合并 PR #7（改 `main`，与 #8/#9 不冲突）；
  2. 若以集成分支为最终发布载体，则先合并 PR #8/#9 到集成分支，再由集成分支（已含统一配置）发布；**不要再把 PR #7 与集成分支同时合并**（9 文件会冲突，应以集成分支版本为准），避免重复维护。合并/发布需负责人授权，B 组不执行。
- **需 B 组执行的依赖**：若 C 组 PR #8 合并后需要验证其 `assessment` 语义，B 组需按新版代码重启后端（当前 8000 运行的是 `334adbb`，PR #8 的 `research.py` 尚未部署到运行实例）。

## 6. 12月9日分工与验收规则（提醒）

- B 组：保证后端/API 可用、记录服务端日志、协助 A/C 验证、处理 B 范围内故障；不代替 A/C 做业务结论；
- A 组：确认前端行为与 UI（6 道题、即时反馈、本地档案展示）；
- C 组：确认数据协议、知情同意、研究事件与档案行为（正式采集关闭）；
- 验收记录使用 `docs/JOINT_ACCEPTANCE_1209.md`，逐模块记录时间/版本/API/步骤/预期/实际/截图/问题/是否通过。
