# 《反诈方舟》B 组中期检查技术交接说明（第三轮）

- 文档版本：v1.0，2026-12-06（第三轮：联合验收、版本冻结与中期材料）
- 编写单位：B 组（后端开发与部署）
- 交接对象：主协调者（A/B/C/D 组负责人）、答辩材料负责人、下一阶段运维/演示负责人
- 交接时间点：2026-12-06 22:00 前后（UTC+8）；版本状态以 2026-12-06 当晚证据为准
- 交接环境：Windows 演示机（本机运行后端与静态服务、Cloudflare 快速隧道提供公网 HTTPS）
- 当前公网地址：<https://decide-representative-sussex-finding.trycloudflare.com>（2026-12-06 约 21:50 重建）
- 候选冻结版本：`integration/midterm-abc` @ `7988d8b`；B 组分支 `b-group/backend-deploy` @ `a826f76`；PR #6；`main` @ `c31d21d`
- 配套文档：[JOINT_ACCEPTANCE.md](JOINT_ACCEPTANCE.md)（跨组联合验收记录）、[B_GROUP_DEPLOYMENT.md](B_GROUP_DEPLOYMENT.md)（部署与故障恢复速查）、[DEPLOYMENT.md](DEPLOYMENT.md)（部署运维手册）、[API_INTEGRATION.md](API_INTEGRATION.md)（统一 API 配置）、[KNOWLEDGE_DATA_INTEGRATION.md](KNOWLEDGE_DATA_INTEGRATION.md)（知识库 × C 组数据链路）、[B_GROUP_ACCEPTANCE.md](B_GROUP_ACCEPTANCE.md)（B 组阶段成果）、[TEST_REPORT.md](TEST_REPORT.md)（测试记录）

> 一句话交接：中期演示可按本说明在本机一键启动；公网地址为**临时隧道地址**，2026-12-06 已发生一次真实的隧道被 Cloudflare 回收事件并按流程重建，**演示前必须按 §1.6 检查**。版本冻结候选为 `integration/midterm-abc` @ `7988d8b`，PR #6 已具备评审合并基础（以 PR 页面为准），A 组 PR #5 与 C 组分支仍需负责人决策；合并后必须重跑公网验收。

> **文档提交后最终远端状态（2026-12-06 22:15）：** 集成分支 `integration/midterm-abc` = `d2ca245`、B 组分支 `b-group/backend-deploy` = `826c54c`、`main` 保持 `c31d21d`；相较冻结快照 `7988d8b`/`a826f76` 仅新增文档提交，**被测代码与测试结果不变**。合并/交接前请以 `git ls-remote` 与 PR #6 页面复核（当前 17 提交 / 114 文件、`mergeable=True (clean)`）。

---

## 0. 交接范围与阅读顺序

| 接手人 | 先读 | 再读 |
| --- | --- | --- |
| 演示负责人 | §1（公网演示）、§1.6（演示前检查清单） | [B_GROUP_DEPLOYMENT.md](B_GROUP_DEPLOYMENT.md) §3–§6 |
| 主协调者/评审人 | §4（版本冻结建议）、§6（需决策事项） | [JOINT_ACCEPTANCE.md](JOINT_ACCEPTANCE.md) §1、§6 |
| A 组 | §5.1 | [API_INTEGRATION.md](API_INTEGRATION.md)、[JOINT_ACCEPTANCE.md](JOINT_ACCEPTANCE.md) §4 |
| C 组 | §5.2 | [KNOWLEDGE_DATA_INTEGRATION.md](KNOWLEDGE_DATA_INTEGRATION.md)、[JOINT_ACCEPTANCE.md](JOINT_ACCEPTANCE.md) §5 |
| D 组/答辩材料 | §4.6、§5.3 | [JOINT_ACCEPTANCE.md](JOINT_ACCEPTANCE.md)、[TEST_REPORT.md](TEST_REPORT.md) §14 |

**本文只交接 B 组技术范围**：部署与运维、四模块后端、统一 API 配置、测试证据与版本建议。A 组业务/UI 规范、C 组数据规范与正式采集条件不在 B 组确认范围，相关事项见 [JOINT_ACCEPTANCE.md](JOINT_ACCEPTANCE.md) §6。

---

## 1. 公网演示说明

### 1.1 当前公网地址与状态

| 项目 | 当前值 | 证据/说明 |
| --- | --- | --- |
| 当前公网地址（临时） | <https://decide-representative-sussex-finding.trycloudflare.com> | `runtime/public_url.txt`；`api-config.js` 的 `DEPLOYED_API_BASE` 已更新为该地址（第三轮提交） |
| 旧公网地址 | <https://searches-alleged-stay-zshops.trycloudflare.com> **已于 2026-12-06 约 21:50 失效** | 第二轮部署的快速隧道在约 7 小时后被 Cloudflare 回收（DNS 不存在、HTTP 530、SSL 握手超时）；**历史证据文件中的旧地址是当时的真实记录，不得改写**；失效与重建记录见 [tunnel_failure_recovery.md](evidence/round3/tunnel_failure_recovery.md) / `.json` |
| 公网健康检查 | HTTP 200，`{"status":"ok","service":"fanzha-ark-api","version":"1.0.0","env":"production",...}` | [public_https_verification.md](evidence/round3/public_https_verification.md)（21:52:55 实测） |
| TLS | TLSv1.3 / `TLS_AES_256_GCM_SHA384`；证书 CN=`trycloudflare.com`、签发者 WE1（Google Trust Services）、有效期至 2027-03-03 23:00:34 GMT | 同上 |
| 运行代码版本 | 集成分支 `integration/midterm-abc` @ `7988d8b`（B 组后端 + C 组研究数据模块；公网实例以该分支代码运行） | `git log -1 integration/midterm-abc`；`/api/health` 返回 `env=production` |
| 数据环境 | C 组研究数据 `dataset=development`；`ARK_RESEARCH_DB=runtime/public_research.sqlite3`；**未配置导出令牌**（导出 503 属预期） | [B_GROUP_DEPLOYMENT.md](B_GROUP_DEPLOYMENT.md) §2.3 |
| 线上前端（GitHub Pages） | <https://orionfy.github.io/fanzha-ark/> 仍由 `main`（`c31d21d`）构建，**尚未包含**统一 `api-config.js`/`research-client.js`，公网打开四模块仍会请求访问者本机 `127.0.0.1:8000` | 需 PR #6 与 A/C 分支合入 `main` 后重新验收（见 §4） |

> 注意：临时隧道地址**只对当前 cloudflared 进程有效**，进程停止/重启/被回收后会变化；不得把该地址当作永久地址写入答辩材料的固定信息（可在演示材料中标注“演示时以页面/`runtime/public_url.txt` 为准”）。

### 1.2 启动方式（演示机标准流程）

详细步骤（含首次安装、Linux 命令、环境变量全表）见 [DEPLOYMENT.md](DEPLOYMENT.md) 与 [B_GROUP_DEPLOYMENT.md](B_GROUP_DEPLOYMENT.md)；演示机常用四步：

```powershell
cd C:\Users\12839\Desktop\dachuang\fanzha-ark

# 1) 后端（production 模式 + 信任隧道注入的客户端 IP 头）；首次先跑 setup_backend.ps1
pwsh -File scripts/setup_backend.ps1        # 仅首次
pwsh -File scripts/start_backend.ps1 -AppEnv production -TrustProxyHeaders

# 2) 前端静态服务（另开终端，仓库根目录）
python -m http.server 5500
# 浏览器打开：http://127.0.0.1:5500/theater.html

# 3) 公网隧道（另开终端；脚本先探活本机后端，再从日志解析新地址写入 runtime/public_url.txt）
pwsh -File scripts/start_public_tunnel.ps1

# 4) 隧道地址变化时：把新地址填入 api-config.js 的 DEPLOYED_API_BASE 并重新推送
#    临时验证可不改代码：页面 URL 加 ?api=https://<新地址>
```

前端访问方式：本机演示用 `http://127.0.0.1:5500/...`（必须经 HTTP 静态服务，不能双击 `file://` 打开）；公网/线上访问的 API 地址由根目录 `api-config.js` 唯一决定（见 [API_INTEGRATION.md](API_INTEGRATION.md)）。

### 1.3 健康检查命令

```powershell
# 本机
Invoke-RestMethod http://127.0.0.1:8000/api/health

# 公网（先读当前地址）
$API = (Get-Content runtime/public_url.txt -Raw).Trim()
Invoke-RestMethod "$API/api/health"
```

期望：本机与公网均 HTTP 200，`status=ok`、`env=production`；公网 `/docs` 返回 404（production 收敛）。

### 1.4 后端停止后的恢复（历史真实演练）

| 场景 | 实测记录 | 证据 |
| --- | --- | --- |
| 后端进程异常停止 | 公网 `/api/health` 探测 **1.04 s** 后返回 **502**（Cloudflare 源站不可达）；本机 8000 无监听 | [deployment_recovery_drill.md](evidence/deployment_recovery_drill.md)（第二轮 14:07:48） |
| 重启后端 | 本机 **0.09 s**、公网 **0.89 s** 恢复 200；**隧道无需重建**、地址不变；内存会话清空（旧会话返回 404，属预期） | 同上（14:07:56 起） |
| 第三轮真实隧道失效（不是后端故障） | 本机健康 200 但旧公网地址不可用（DNS 不存在/HTTP 530/握手超时）→ 判定隧道被回收 → 重建新隧道后 **约 1.0 s** 恢复 200 | [tunnel_failure_recovery.md](evidence/round3/tunnel_failure_recovery.md) |

恢复操作命令详见 [B_GROUP_DEPLOYMENT.md](B_GROUP_DEPLOYMENT.md) §4；重启后 C 组研究数据（SQLite）不受影响，重启恢复 4/4（见知识库链路证据）。

### 1.5 隧道失效判断与重建步骤（第三轮真实事件流程）

**判断顺序**：① 本机 `GET http://127.0.0.1:8000/api/health`；② 8000 端口监听/进程；③ 公网 `<地址>/api/health`；④ `runtime/public_url.txt` 中的域名是否仍解析；⑤ `cloudflared` 进程与 `runtime/cloudflared.log`。

| 现象 | 判定 | 处置 |
| --- | --- | --- |
| 本机健康不通、公网 502 | 后端不可用（隧道仍在） | 按 §1.4 重启后端 |
| 本机健康正常、旧公网域名 DNS 不存在 / HTTP 530 / 握手超时 | **隧道失效**（被 Cloudflare 回收或进程退出） | 重建隧道（下述步骤） |
| 公网返回 429 / 503 JSON | 服务在线，触发限流/容量保护 | 按 `Retry-After` 等待；见 [DEPLOYMENT.md](DEPLOYMENT.md) §7.3 |
| `/api/research/export.csv` 返回 503 | `ARK_RESEARCH_EXPORT_TOKEN` 未配置 | **预期安全行为，不是故障** |

**重建步骤**（按 2026-12-06 21:50 真实事件实际执行）：

1. 停止失效的 `cloudflared` 进程（Windows：`Stop-Process -Id <PID>`；确认 PID 属于 cloudflared）；
2. 执行 `pwsh -File scripts/start_public_tunnel.ps1`：脚本先探活后端 → 启动 cloudflared → 从日志解析新地址 → 写入 `runtime/public_url.txt`；
3. 若脚本等待超时未解析到地址（本轮首次即出现）：确认 `runtime/cloudflared.log` 有 `trycloudflare.com` 地址后，可前台手动运行 cloudflared 获取地址；**脚本等待窗口已由 60 s 提升至 120 s 并补充提示**（第三轮提交 `40c2422`）；
4. 更新仓库根目录 `api-config.js` 的 `DEPLOYED_API_BASE` 为新地址（全站唯一地址来源），提交并推送前端（第三轮已推送，`40c2422`/`7988d8b`）；
5. 用新地址复验：`scripts/verify_public.py --base-url https://<新地址>` 得 14/14；四模块列表接口 9/5/6/10；`/api/research/notice`=`midterm-v1`；
6. 用真实浏览器复验：`scripts/joint_ui_check.py --api-base https://<新地址>`（本轮 36/36）；
7. 若旧隧道进程仍存在可清理；在 `runtime/public_url.txt` 保留新地址，并通知 A/C/D 组新地址已变化。

> 真实事件结论：快速隧道**不是长期稳定服务**；恢复流程有效但需要人工介入并更换地址。演示当天应提前约 30 分钟检查，若失效按上述步骤重建并复验。

### 1.6 演示前检查清单（8–10 项，逐项确认）

| # | 检查项 | 通过判据 |
| --- | --- | --- |
| 1 | 演示机开机、联网、不休眠 | 可访问外网，cloudflared 可建立出站连接 |
| 2 | 后端本机在线 | `Invoke-RestMethod http://127.0.0.1:8000/api/health` → 200、`env=production` |
| 3 | 8000 端口监听属于本项目 uvicorn | `Get-NetTCPConnection -LocalPort 8000 -State Listen` |
| 4 | 隧道进程在线且公网可达 | `Invoke-RestMethod "$API/api/health"` → 200（`$API` 取 `runtime/public_url.txt`） |
| 5 | 新地址与前端配置一致 | `api-config.js` 的 `DEPLOYED_API_BASE` 与 `runtime/public_url.txt` 完全相同 |
| 6 | 四模块列表接口正常 | `/api/scenarios`、`/api/battle/scenarios`、`/api/soup/puzzles`、`/api/knowledge/topics` 均 200，条数 9/5/6/10 |
| 7 | production 收敛 | `/docs`、`/redoc`、`/openapi.json`、`/api/games` 均 404 |
| 8 | 前端静态服务在线 | 浏览器打开 `http://127.0.0.1:5500/theater.html`，四模块可进入、无“无法连接游戏服务器” |
| 9 | 公网浏览器冒烟 | 浏览器打开 `http://127.0.0.1:5500/theater.html?api=<公网地址>`，列表加载正常；或直接运行 `scripts/joint_ui_check.py --api-base <公网地址>`（36 项） |
| 10 | 备用方案就绪 | 若公网隧道临时不可用，改用本机 `http://127.0.0.1:5500` + `http://127.0.0.1:8000` 演示（不依赖公网） |

### 1.7 当前部署方式的局限（务必向演示/评审说明）

| # | 局限 | 影响 | 缓解/后续 |
| --- | --- | --- | --- |
| 1 | **临时隧道（Cloudflare Quick Tunnel）** | 域名随机、进程/回收后变化；**本轮已真实失效一次** | 演示前检查（§1.6）；失效按 §1.5 重建；长期需永久部署（Render/Docker，需平台账号） |
| 2 | 依赖演示机常开联网 | 休眠/断网/关机 → 公网不可用 | 演示前预热；保留本机离线演示方案 |
| 3 | 地址变化需更新 `api-config.js` | 未同步时公网前端连旧地址失败 | 只改 `DEPLOYED_API_BASE` 一处并推送；临时可用 `?api=` 覆盖 |
| 4 | 单 worker + 内存会话 | 重启清空进行中对局（预期）；无法水平扩容 | 中期按单实例演示；扩容需共享会话存储 |
| 5 | 限流/容量计数在进程内 | 多 worker/多实例配额不共享 | 当前单 worker；隧道后已开 `TRUST_PROXY_HEADERS=1` 按真实 IP 限流 |
| 6 | C 组 SQLite 需持久卷 | 当前为演示机本地文件，机器故障可能丢失未备份数据 | 正式部署配置持久卷 + 定期备份（C 组方案负责） |
| 7 | 导出令牌未配置 | `/api/research/export.csv` 返回 503 | **预期安全行为**；正式导出前由 C 组按合规流程注入 `ARK_RESEARCH_EXPORT_TOKEN`（禁止入库/前端/URL） |
| 8 | 无自有证书/固定域名 | 依赖 Cloudflare 提供 TLS | 永久部署方案中由平台/反代提供 |
| 9 | 线上 GitHub Pages 未更新 | `main` 未合入统一前端，线上站点仍请求访问者本机 | 合并 PR #6/A/C 分支后重新验收（§4） |

---

## 2. 一键复跑与分步命令

### 2.1 前置条件

- 工作区检出 `integration/midterm-abc` @ `7988d8b`（或包含第三轮证据的更新提交）；
- 本机 8000（公网后端）、8001（联合验收后端）、5500（静态前端）已运行，隧道地址有效；
- 后端 venv 与 Node 可用（脚本会使用 `theater-module/anti-fraud-game/.venv` 与本机/内置 Node）。

### 2.2 一键复跑

```powershell
cd C:\Users\12839\Desktop\dachuang\fanzha-ark
pwsh -NoProfile -ExecutionPolicy Bypass -File scripts/run_round3_acceptance.ps1
```

脚本依次执行 7 步（与 `docs/evidence/round3/` 证据一一对应）：① `pytest tests -v`；② 前端单测（`tests/ark-progress.test.cjs` + `tests/research-client.test.cjs`）；③ 知识库 × C 组数据链路（28 项）；④ 联合 UI（本机 8001）；⑤ 公网 HTTPS（14 项，地址取 `runtime/public_url.txt`）；⑥ 公网四模块 E2E（78 项）；⑦ 联合 UI（公网地址，前端重连）。

> ⚠️ 复跑会把同名证据写入 `docs/evidence/round3/` 并覆盖时间戳。**若需保留本轮（2026-12-06 21:52–21:58）证据原文，请先另存副本**，复跑后以新生成文件为准。

### 2.3 分步命令（对应证据文件）

```powershell
cd C:\Users\12839\Desktop\dachuang\fanzha-ark
$PY  = "theater-module\anti-fraud-game\.venv\Scripts\python.exe"
$OUT = "docs\evidence\round3"
$API = (Get-Content runtime/public_url.txt -Raw).Trim()   # 或写死当前公网地址
$env:PYTHONIOENCODING = "utf-8"

# 1) 后端回归（对应 pytest_output.txt）
Push-Location theater-module\anti-fraud-game
& "..\..\$PY" -m pytest tests -v 2>&1 | Out-File -FilePath "..\..\$OUT\pytest_output.txt" -Encoding utf8
Pop-Location

# 2) 前端单测（对应 frontend_unit_tests.txt）
node --test tests\ark-progress.test.cjs  *> $OUT\frontend_unit_tests.txt
node --test tests\research-client.test.cjs *>> $OUT\frontend_unit_tests.txt

# 3) 知识库 × C 组数据链路 28 项（对应 knowledge_data_integration.*）
& $PY scripts\knowledge_data_integration_check.py

# 4) 联合 UI 本机 36 项（对应 joint_ui_check_local.*）
& $PY scripts\joint_ui_check.py --api-base http://127.0.0.1:8001 `
    --screenshots docs/screenshots/round3 `
    --report $OUT\joint_ui_check_local.md --report-json $OUT\joint_ui_check_local.json

# 5) 公网 HTTPS 14 项（对应 public_https_verification.*）
& $PY scripts\verify_public.py --base-url $API `
    --output $OUT\public_https_verification.md --output-json $OUT\public_https_verification.json

# 6) 公网四模块 E2E 78 项（对应 e2e_public.*）
& $PY scripts\e2e_full_flow.py --base-url $API `
    --output $OUT\e2e_public.md --output-json $OUT\e2e_public.json

# 7) 联合 UI 公网 36 项（对应 public_frontend_check.*）
& $PY scripts\joint_ui_check.py --api-base $API `
    --screenshots docs/screenshots/round3 `
    --report $OUT\public_frontend_check.md --report-json $OUT\public_frontend_check.json

# 版本状态核查（对应 version_status.*；需 GitHub 凭据读取 PR 状态）
& $PY scripts\check_version_status.py
```

> 说明：证据文件中的公网地址以生成时 `runtime/public_url.txt` 为准；隧道地址变化后复跑，新证据会记录新地址，这是正常的。

---

## 3. 证据索引（覆盖第三轮全部证据 + 第一/二轮关键证据）

> 代码版本口径：**第三轮**证据生成时工作区为 `integration/midterm-abc`（快照 HEAD `05e61ac` + 第三轮未提交改动，随后提交 `40c2422`/`7988d8b`）；**第二轮**为集成分支 `9cedbac`；**第一轮**为 B 组第一轮分支/`main` 阶段。时间均为本机 2026-12-06（UTC+8）。

### 3.1 第三轮证据（`docs/evidence/round3/`）

| 证据 | 测试时间 | 代码版本 | 环境 | 命令/操作 | 实际结果 | 失败情况 |
| --- | --- | --- | --- | --- | --- | --- |
| `tunnel_failure_recovery.md` / `.json` | 21:50:28 | 集成分支工作区（`05e61ac`+第三轮改动） | 公网旧→新隧道 + 本机 8000 | 旧地址探测 → 停旧隧道 → 重建 → 健康/接口复验；`scripts/make_tunnel_recovery_evidence.py` 归档 | 旧地址 ConnectTimeout；新地址 200（after 1.0 s）；接口 9/5/6/10 + notice `midterm-v1` | 无（旧地址失效为事件本身） |
| `pytest_output.txt` | 第三轮复跑批次（文件未写入时间，约 21:52 前） | 集成分支工作区 | 本机 venv（Python 3.10.11 / pytest 9.2.0） | `pytest tests -v` | `collected 80 items` / `80 passed, 2 warnings in 2.19s` | 0 |
| `frontend_unit_tests.txt` | 同上批次（文件未写入时间） | 集成分支工作区 | 本机 Node `--test` | `node --test tests\ark-progress.test.cjs` + `tests\research-client.test.cjs` | 两套件 3+1=4 pass、0 fail | 0 |
| `knowledge_data_integration.md` / `.json` | 21:52:33 | 集成分支工作区 | 集成分支本地 8011 真实 Uvicorn + SQLite + 真实重启 | `knowledge_data_integration_check.py` | 28/28，3.4 s；重启 1040.7 ms；CSV 318=318 无重复 | 0 |
| `joint_ui_check_local.md` / `.json` | 21:52:34 | 集成分支工作区 | 集成分支本地 5500 + 8001 | `joint_ui_check.py --api-base http://127.0.0.1:8001` | 36/36；12 请求全发 8001、回环 0、JS 错误 0 | 0 |
| `public_https_verification.md` / `.json` | 21:52:55 | 集成分支工作区 | 公网新地址 | `verify_public.py --base-url <新地址>` | 14/14；TLS 1.3；`env=production`；`/docs` 等 404 | 0 |
| `e2e_public.md` / `.json` | 21:57:45 | 集成分支工作区 | 公网新地址 | `e2e_full_flow.py --base-url <新地址>` | 78/78；271.08 s；剧场 24/实战营 19/海龟汤 14/知识库 13/通用 8 | 0 |
| `public_frontend_check.md` / `.json` | 21:57:46 | 集成分支工作区 | 公网新地址 + 5500 | `joint_ui_check.py --api-base <新地址>` | 36/36；11 请求全发新地址、回环 0、JS 错误 0 | 0 |
| `version_status.md` / `.json` | 21:58:55 | 本机 git 工作区（HEAD `05e61ac`） | 本机 git + GitHub API | `check_version_status.py` | 分支/diff/PR 快照 | 无（快照早于最终 2 提交，需注意口径） |
| `docs/screenshots/round3/` | 21:52–21:58 | 集成分支工作区 | 本机浏览器 | 联合 UI 脚本自动截图 | `joint_knowledge_consent.png`、`joint_knowledge_result.png`、`round3_index_profile.png` | 0 |

### 3.2 第一/二轮关键证据（`docs/evidence/`、`docs/audit/`）

| 证据 | 测试时间 | 代码版本 | 环境 | 命令/操作 | 实际结果 | 失败情况 |
| --- | --- | --- | --- | --- | --- | --- |
| `stability.md` / `.json` | 12:13:07 | 第一轮 B 组代码 | 本机独立进程 8100–8103 | `stability_check.py` | 28/28；34.1 s；冷启动 1355 ms、重启 1303 ms、并发 120/120 | 0 |
| `e2e_local.md` / `.json` | 12:13:40 | 第一轮 B 组代码 | 本机 8000 | `e2e_full_flow.py` | 78/78；24.7 s | 0 |
| `public_https_verification.md` / `.json` | 14:09:27 | 第二轮集成 `9cedbac` | 公网（旧地址） | `verify_public.py --base-url <旧地址>` | 14/14 | 0（旧地址已于第三轮失效） |
| `e2e_public.md` / `.json` | 14:12:15 | 第二轮集成 `9cedbac` | 公网（旧地址） | `e2e_full_flow.py --base-url <旧地址>` | 78/78；158.0 s | 0（旧地址已于第三轮失效） |
| `deployment_recovery_drill.md` / `.json` | 14:07:33–14:09:29 | 第二轮集成 `9cedbac` | 公网（旧地址）+ 本机 8000 | 真实停服/重启/隧道重建演练 | 停服 1.04 s 后 502；重启本机 0.09 s、公网 0.89 s 恢复；演练隧道 200 | 0 |
| `knowledge_data_integration.md` / `.json` | 14:02:50 | 第二轮集成 `9cedbac` | 8011 真实进程 + SQLite + 重启 | `knowledge_data_integration_check.py` | 28/28；3.2 s | 0 |
| `joint_ui_check.md` / `.json` | 14:19:19 | 第二轮集成 `9cedbac` | 本地 5500 + 8001 | `joint_ui_check.py` | 31/31 | 0 |
| `public_reconnect_check.md` / `.json` | 14:08:13 | 第二轮集成 `9cedbac` | 公网（旧地址）+ 5500 | `joint_ui_check.py --api-base <旧地址>` | 31/31 | 0（旧地址已于第三轮失效） |
| `pages_live_verification.md` / `.json` | 12:30:06 | 第一轮 `main` 含 B 组版本的窗口 | GitHub Pages 线上 + 旧地址 | `verify_pages_live.py` | 25/25 | 0（该窗口已过，需合并后重验） |
| `pytest_output.txt` | 第二轮 14:0x | 第二轮集成 `9cedbac` | 本机 venv | `pytest -q` | `80 passed, 2 warnings in 1.89s` | 0 |
| `frontend_unit_tests.txt` | 第二轮 | 第二轮集成 `9cedbac` | 本机 Node `--test` | 两个测试文件 | 4 pass、0 fail | 0 |
| `runtime_snapshot.md` | 12:29:47 | 第一轮 | 公网旧地址 + 本机 | 人工快照 | 健康 200、`env=production`、会话计数 | 0（旧地址已失效） |
| `docs/audit/ui_e2e_report.md` | 12:23:23 | 第一轮 | 5500 + 公网旧地址（`?api=`） | `ui_e2e_playwright.py` | 四模块 4/4 + 首页 2/2；35 个 `/api/` 请求全部走公网域名、回环 0 | 0（旧地址已失效） |
| `docs/audit/frontend_protocol.md`、`security_findings.md`、`theater_graph.md` | 第一轮 | 第一轮基线 | 静态审计/扫描 | 审计脚本与人工复核 | 问题清单（含已修复/未修复项） | 见各报告 |

> 说明：`e2e_public.*`、`public_https_verification.*` 等证据文件在复跑时会被覆盖，**`docs/evidence/` 下无轮次目录的是第一/二轮归档，`docs/evidence/round3/` 是第三轮归档**；引用时以文件名与目录区分轮次。

---

## 4. 版本冻结建议

### 4.1 候选冻结版本

| 项目 | 建议值 |
| --- | --- |
| 中期检查候选验收版本 | **`integration/midterm-abc` @ `7988d8b`**（含 `main c31d21d` + A 组 `bbf0e53` + C 组 `46f95b3` + B 组第三轮；已推送 `origin/integration/midterm-abc`） |
| B 组交付分支 | `b-group/backend-deploy` @ `a826f76`（已推送；PR #6 源分支） |
| 冻结方式建议 | 由主协调者确认后，以集成分支当前 HEAD 作为“中期候选冻结版本”记录在案（标签/记录方式由仓库管理者决定）；**B 组未执行任何合并、变基或强制推送** |

### 4.2 PR #6 是否具备合并条件

- `version_status` 快照（21:58:55）：PR #6 open、非 Draft、`mergeable=True (clean)`、14 提交/90 文件（head `eead9f9`）；
- 快照后本轮 2 个提交（`f6180e0`、`a826f76`）已推送至 `origin/b-group/backend-deploy`，**PR #6 会随推送自动更新**；
- 建议：**评审通过后合并**；合并前必须复核 PR #6 页面（提交数/文件数/可合并状态以 PR 页面为准），合并动作由主协调者/评审人执行，B 组不擅自合并 `main`；
- 注意：PR #6 只含 B 组代码与文档，合入 `main` 后线上 Pages 仍不会自动具备统一前端（`api-config.js`/`research-client.js`）——还需 A、C 分支或集成分支进入 `main`（见 4.3）。

### 4.3 A 组 PR #5 与 C 组分支

| 事项 | 当前状态 | 建议 |
| --- | --- | --- |
| A 组 PR #5 | Draft；`mergeable=False (dirty)`；3 提交/18 文件；head `bbf0e53`、base `ec85032`（落后 `main c31d21d`） | 由 A 组负责人决定：rebase 到最新 `main` 后重开评审，或与集成分支的 A 组内容对齐后合并；**该决策不属 B 组** |
| C 组分支 | `origin/feature/c-group-data` @ `46f95b3`；**无 PR** | 由 C 组/主协调者决定：是否单独开 PR 合入 `main`，或随集成分支整体合并；合规/正式采集条件由 C 组确认 |
| 集成分支合并方案 | `integration/midterm-abc` 包含三方最新提交，测试通过 | 若采用“整体合并集成分支”方案，需主协调者/评审人发起并评审；若采用“分别合并 PR #6 + A + C”方案，注意 A PR #5 的 dirty 状态与顺序 |

### 4.4 合并后必须重跑的公网验收

`main` 包含统一前端后，GitHub Pages 会重新构建；**必须**重新执行：

1. 更新 `main` 上的 `api-config.js`：`DEPLOYED_API_BASE` 为**当时有效的**隧道地址（地址会变，合并前先核对 `runtime/public_url.txt`）；
2. `scripts/verify_pages_live.py` 线上 Pages 默认配置验收（第一轮曾 25/25，窗口已过，需重跑）；
3. `scripts/verify_public.py --base-url <当前隧道地址>`（14 项）；
4. `scripts/e2e_full_flow.py --base-url <当前隧道地址>`（78 项）；
5. `scripts/joint_ui_check.py --api-base <当前隧道地址>`（36 项）；
6. 复核 `/api/health`、四模块列表 9/5/6/10、`/docs` 等 404、CORS。

### 4.5 临时隧道是否足够中期演示

- **可以用于中期演示，但有条件**：真实公网 HTTPS 可用、验收 14/14；但隧道已在约 7 小时后被 Cloudflare 回收一次（2026-12-06 21:50 前），存在演示当天再次失效的风险；
- 建议：演示前按 §1.6 检查；保留本机离线演示方案（5500 + 8000，不依赖公网）；如需更稳，优先推进永久部署（Render/Docker 配置已备，需平台账号）或使用固定域名隧道（需账号）；
- **不建议**把临时隧道地址作为答辩材料中的“永久地址”。

### 4.6 遗留问题分级

| 级别 | 事项 | 说明 |
| --- | --- | --- |
| **不影响中期** | 临时隧道地址形态、单 worker/内存会话、线上 Pages 待合并更新、导出令牌未配置（503 预期）、本机浏览器无法访问外部 CDN（测试限制）、部分证据在 GBK 控制台显示乱码（文件本身 UTF-8） | 均已在文档中如实说明，不阻塞中期检查“可运行、可演示、可核验” |
| **答辩前必须处理** | ① PR #6/A 组 PR #5/C 组分支的合并决策与线上 Pages 重新验收；② 合并后把 `main` 的 `api-config.js` 指向当时有效隧道地址并重跑 §4.4；③ 演示机常开与隧道失效预案（§1.5/§1.6）；④ 若答辩材料引用“研究数据采集”，必须由 C 组确认合规与 formal 条件，且不得把测试数据表述为真实用户数据；⑤ 其他文档中旧地址（`docs/API_REFERENCE.md`、`docs/B_GROUP_REPORT.md`、`docs/audit/*`）的加注/更新决策 | 需主协调者/各组负责人排期 |
| **可延后** | 永久部署（固定域名、持久卷、备份）、会话鉴权 ticket、多 worker/共享限流、CDN 依赖与前端体验类 P3 项 | 不阻塞中期；列为下一阶段工作 |

---

## 5. 给 A/C/D 组的交接清单

### 5.1 给 A 组

1. 确认 `api-config.js` 作为唯一地址来源的加载顺序承诺（页面 `<script>` 中 `api-config.js` 必须先于模块 `api.js`、`shared/ark-api-config.js`、`research-client.js`）；
2. 确认首页个人档案字段语义（count / coverage / accuracy 的定义与展示口径）——B 组仅做技术验证；
3. 确认遗留 P3 项处理决定（422 提示、非 Chrome 提示、结算后会话清理 P3-7、实战营过期引导 P3-8 等）；
4. 处理 PR #5（Draft，dirty）：rebase 到最新 `main` 或按评审意见更新；
5. 公网验收证据：本地/公网联合 UI 36/36（[joint_ui_check_local.md](evidence/round3/joint_ui_check_local.md)、[public_frontend_check.md](evidence/round3/public_frontend_check.md)），可直接引用数字，但请勿表述为 A 组规范签署。

### 5.2 给 C 组

1. 确认研究数据字段、CSV 字段/编码（UTF-8 BOM）、同意文案版本 `midterm-v1`、撤回/删除语义与保留期限；
2. 确认 `formal` 正式采集条件（合规确认、独立数据库、导出授权）与持久卷/备份方案；
3. 确认导出令牌（`ARK_RESEARCH_EXPORT_TOKEN`）注入流程；当前未配置、公开环境导出 503 属预期安全行为；
4. 决定 C 组分支（`origin/feature/c-group-data` @ `46f95b3`）是否单独开 PR/如何合入 `main`；
5. 技术证据：知识库 × C 组数据链路 28/28（[knowledge_data_integration.md](evidence/round3/knowledge_data_integration.md)）；数据均为测试合成数据，不是真实参与者数据。

### 5.3 给 D 组（答辩/材料）

1. 可直接引用数字：`pytest 80/80`、前端单测 `4/4`、知识库链路 `28/28`、联合 UI 本地/公网各 `36/36`、公网 HTTPS `14/14`、公网 E2E `78/78`、稳定性 `28/28`（第二轮）、故障恢复 1.04 s/0.89 s（第二轮）；所有数字均可在 `docs/evidence/` 对应文件核验；
2. 必须同时说明：上述为**技术验收**，未开展真实用户测试、无真实参与者数据、未启用 formal 采集；数据为合成测试数据；
3. 公网地址为临时隧道且已更换一次：材料中如需写地址，请标注“演示时以页面/`runtime/public_url.txt` 为准”，不要写死旧地址；
4. 截图可用：`docs/screenshots/round3/joint_knowledge_consent.png`、`joint_knowledge_result.png`、`round3_index_profile.png`（本机浏览器，CDN 受限环境的渲染差异已说明）。

---

## 6. 需主协调者补记/决策事项

1. **PR #6 当前状态复核与合并**：按 PR 页面确认最新提交数/可合并状态；决定评审与合并时间（B 组不合并 `main`）。
2. **A 组 PR #5（Draft/dirty）与 C 组分支（无 PR）的合并方案**：决定 rebase/重提/整体合并集成分支等路径与顺序。
3. **线上 GitHub Pages 重新验收**：`main` 合入统一前端后，更新 `api-config.js` 地址并重跑 `verify_pages_live.py` + 公网验收（§4.4）。
4. **中期候选冻结版本的记录方式**（标签/记录/GitHub Release 等）与答辩材料引用口径。
5. **演示保障**：演示机常开、演示前 30 分钟检查、隧道失效应急预案责任人。
6. **其他文档旧地址的处置**：`docs/API_REFERENCE.md`、`docs/B_GROUP_REPORT.md`、`docs/audit/*` 中仍含旧公网地址（历史记录，未修改），是否加注“已于第三轮失效”由主协调者安排；本轮仅允许更新 8 个文件。
7. **`docs/evidence/round3/version_status.*` 口径说明**：该快照生成于 21:58:55（HEAD `05e61ac`），早于第三轮最终 2 个提交；引用时应以 `git log` 与 [JOINT_ACCEPTANCE.md](JOINT_ACCEPTANCE.md) §1 为准。若需把快照更新到最终 HEAD，需主协调者决定是否由脚本重跑并覆盖证据（本轮未改动证据文件）。
8. **C 组数据合规声明**：若中期/答辩材料出现“收集研究数据”表述，需 C/D 组确认合规前提，避免把合成测试数据误述为真实用户数据。

---

## 7. 安全与合规注意事项（交接必读）

1. **不得写入任何真实令牌**：`ARK_RESEARCH_EXPORT_TOKEN` 当前未配置；任何文档/前端/URL/截图都不得出现真实令牌（本轮交接文档未写任何令牌值）。
2. **导出 503 属预期**：公开环境未配置令牌时 `/api/research/export.csv` 返回 503，是安全默认行为，不是故障。
3. **不把测试数据当真实数据**：SQLite 中的匿名 UUID、事件、CSV 均为验收脚本生成的合成测试数据；`dataset=development`。
4. **旧地址不要写进新材料**：旧公网地址是已失效的历史记录；新文档使用新地址并注明“临时、以演示时为准”。
5. **不修改证据文件与截图**：`docs/evidence/`、`docs/screenshots/` 是验收原始记录，修改会使验收不可核验；历史证据中的旧地址保留原样。

---

> 交接确认：接手人可按 §1.6 完成演示前检查、按 §2 复跑验收；本文与 [JOINT_ACCEPTANCE.md](JOINT_ACCEPTANCE.md) 的数字均可回溯到 `docs/evidence/` 原始文件。本文未执行任何服务重启、源码修改或 Git 提交。
