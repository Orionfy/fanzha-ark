# 12月8日联调交接与12月9日联合验收准备 — 工作总结文档

- 编写单位：B 组（后端、部署与联调）
- 文档时间：2026-12-07（12月8日交付材料）
- 文档版本：v1.0
- 关联分支：`handover/1208`（交接材料提交 `92cfaeb`；本总结文档为后续提交）
- 数据采集状态：**正式研究数据采集继续关闭**；仅使用开发/合成测试数据
- 结论：**12月8日四项核心交接内容（HTTPS API、CORS 白名单、启动/检查/恢复说明、部署版本记录）已完成并附真实验证证据；12月9日四模块联合验收记录表已就绪。**

---

## 1. 本轮完成情况摘要

| 优先级 | 任务 | 状态 | 主要结果 |
| --- | --- | --- | --- |
| P0 | 重新核实实际运行状态 | ✅ 完成 | 分支/标签/PR/进程/隧道/数据库/运行版本全部实测核实 |
| P1 | 有效 HTTPS API | ✅ 完成 | 临时隧道地址重新验证有效；health/ready/四模块/CORS/证书均通过 |
| P2 | 前端域名白名单 | ✅ 完成 | 严格白名单 3 条 Origin；未授权来源实测拒绝；无通配符 |
| P3 | A/B/C 前端集成兼容性 | ✅ 完成 | PR #9/#8 合并不冲突；A 测试 6 项、C 测试 5 项、候选树浏览器 21/21 |
| P4 | 12月8日交接包 | ✅ 完成 | 交接说明 + 验收表 + 证据 + PR 评论已发布 |
| P5 | 12月9日联合验收准备 | ✅ 完成 | 四模块验收记录表（每模块 10 字段 + 知识库额外检查项） |

**未执行**：合并 main、合并任何 PR、强推、改写历史、修改 A/C 组代码或 C 数据协议、启用正式研究采集。

---

## 2. P0 基线核实结果

| 项目 | 实测状态 |
| --- | --- |
| 当前工作分支 | `handover/1208`（代码基线 `334adbb` + 交接文档） |
| RC1 标签 | `rc1-midterm-20261207` → `fda81df`（存在、未变） |
| RC1.1 标签 | `rc1.1-reliability-20261207` → `334adbb` |
| B 组分支 | `b-group/backend-deploy` @ `334adbb` |
| 集成分支 | `integration/midterm-abc` @ `334adbb` |
| main | `c31d21d`（未改动） |
| PR #6（B） | open、clean、head `334adbb` |
| PR #7（Pages 修复） | open、clean、head `c40f3bc`、base main（未合并） |
| PR #8（C） | open、clean、head `6db034f`、base 集成分支（未合并） |
| PR #9（A） | open、clean、head `d1af1ee`、base 集成分支（未合并） |
| 后端进程 | 8000 端口运行，`APP_ENV=production`，API `1.0.0` |
| 后端实际运行版本 | commit `334adbb`（已重启使运行版本与仓库一致） |
| 数据库 | `runtime/demo/data/research.sqlite3`（开发数据） |
| 公网隧道 | cloudflared 进程存活；地址见下节 |

---

## 3. HTTPS API 交付（P1）

| 项目 | 值 |
| --- | --- |
| **API Base URL** | **https://class-accidents-proof-careful.trycloudflare.com** |
| 健康检查 | `GET /api/health` → 200（`status=ok`、`env=production`、`version=1.0.0`） |
| 就绪检查 | `GET /api/health/ready` → 200（`status=ready`、`research_db=ok`） |
| 四模块接口 | `/api/scenarios` 9、`/api/battle/scenarios` 5、`/api/soup/puzzles` 6、`/api/knowledge/topics` 10（均 200） |
| 研究接口 | `/api/research/notice` 200（`dataset=development`） |
| TLS | TLSv1.3；证书签发者 Google Trust Services WE1；有效期至 2027-03-03；HTTP 自动 301→HTTPS |
| 后端版本 | commit `334adbb`，API `1.0.0`，`APP_ENV=production` |
| 检测时间 | 2026-12-07 13:22–14:40（UTC+8） |
| **部署性质** | **Cloudflare 快速临时隧道，非永久部署**；地址可能变化，运行机需开机联网 |

验证证据：`docs/evidence/handover1208/verify.md`（29/29 PASS）、`public_https_verification.md`（14/14 PASS）。

---

## 4. 前端域名白名单（P2）

12月8日运行实例切换为**严格白名单**（关闭本地任意端口正则，仅显式来源）：

| 允许的 Origin | 用途 | 实测结果 |
| --- | --- | --- |
| `https://orionfy.github.io` | 正式 GitHub Pages | 允许（ACAO 原样返回） |
| `http://127.0.0.1:5500` | 本地联调前端 | 允许 |
| `http://localhost:5500` | 本地联调前端（localhost） | 允许 |

已实测拒绝：`https://evil.example`、`http://127.0.0.1:9999`、`http://192.168.1.50:5500`；未使用 `*` 通配符；JSON POST 预检通过。

**概念区分：**
- 页面 URL：`https://orionfy.github.io/fanzha-ark/`（浏览器地址栏）；
- HTTP 请求 Origin：页面源（受 CORS 白名单校验）；
- API Base URL：后端地址（当前临时隧道地址，配置于根目录 `api-config.js`）。

前端配置唯一来源：仓库根目录 **`api-config.js`**（`DEPLOYED_API_BASE`）；四模块均读取统一配置，无硬编码 `127.0.0.1:8000`。验证方式：DevTools Network 查看 `/api/` 请求域名，或控制台执行 `window.ARK_API_CONFIG.baseUrl`。

> 如 A/C 组本地端口不是 5500，需要 B 组将该 Origin 临时加入 `CORS_ORIGINS` 并重启后端。

---

## 5. 启动、检查与恢复说明（P4，复用第四轮脚本）

| 操作 | 命令 | 正常输出/说明 |
| --- | --- | --- |
| 启动 | `powershell -File scripts/start_demo.ps1` | 检查环境/端口→启动 production 后端→等待健康检查；PID/日志写入 `runtime/demo/` |
| 检查 | `powershell -File scripts/check_demo.ps1` | 环境/进程/端口/健康/**就绪**/版本/数据/四模块/隧道；退出码 0/1/2/3 |
| 自动验收 | `powershell -File scripts/run_demo_acceptance.ps1` | PASS/FAIL/SKIP + JSON/MD 报告；失败退出非零 |
| 停止 | `powershell -File scripts/stop_demo.ps1` | 仅停本脚本启动的进程树，保留数据与日志 |

- 数据：`runtime/demo/data/research.sqlite3`（开发数据）；备份/恢复：`scripts/backup_demo.ps1` / `restore_demo.ps1`（恢复前需停止）；
- 隧道：独立进程；失效时按文档重建并更新 `api-config.js`，隧道失效不等于后端故障；
- 异常：端口占用会明确报错且不误杀；健康超时查看 `runtime/demo/logs/backend-8000.err.log`。

---

## 6. PR #7 / #8 / #9 兼容性分析（P3）

> B 组仅做技术验证与合并模拟（临时 worktree，不提交、不推送、不合并）；业务结论由 A/C 组确认。

| 验证项 | 结果 |
| --- | --- |
| PR #9 + 集成分支合并 | 无冲突（4 文件）；A 前端测试 **6 项通过**（5+1） |
| A 组 6 道情境题 | 数量 6、内容与基线**完全一致** |
| A 组即时反馈 | 浏览器答完 6 题显示“答对 6/6 题” |
| A 组本地/服务端档案分离 | 自测不写本地 assessment、不向服务端提交 assessment；本地档案与服务端研究档案分离验证通过 |
| PR #8 + 集成分支合并 | 无冲突（5 文件）；C 后端测试 **5 项通过** |
| C 组 assessment 语义（PR #8） | `recorded=false`、`latest_assessment=None`，与 A 组“仅反馈”设计一致 |
| PR #9 + PR #8 同时合并（候选树） | 无冲突；候选树真实浏览器验证 **21/21 PASS** |
| PR #7 与 #8/#9 | 改动文件无重叠；但与集成分支已有统一配置在 9 个前端文件上重叠 |

**PR #7 合并建议（需负责人决策）：**
1. 仅修正式 Pages：单独评审合并 PR #7 到 main；
2. 以集成分支发布：先合 PR #8/#9 到集成分支，再由集成分支发布，**不建议再合并 PR #7**（9 文件冲突，以集成分支版本为准）。

**依赖：** 当前运行后端 `334adbb` 未包含 PR #8 的 `research.py`；若 12月9日按 PR #8 语义验收，需在合并后由 B 组重启后端并复验。

详细报告：`docs/evidence/handover1208/pr_compatibility.md`。

---

## 7. 协作交付与发布记录

| 交付物 | 位置/链接 |
| --- | --- |
| 交接包分支 | `handover/1208` @ `92cfaeb`（远端已推送） |
| 交接说明 | `docs/HANDOVER_1208.md` |
| 12月9日验收表 | `docs/JOINT_ACCEPTANCE_1209.md` |
| 验证证据 | `docs/evidence/handover1208/`（HTTPS/CORS/统一配置 29/29、公网 14/14、候选树浏览器 21/21、截图） |
| 可复跑脚本 | `scripts/handover_1208_verify.py`、`scripts/handover_1208_browser_check.py` |
| PR 评论（交接+兼容性） | [PR #8](https://github.com/Orionfy/fanzha-ark/pull/8#issuecomment-7472754170)、[PR #9](https://github.com/Orionfy/fanzha-ark/pull/9#issuecomment-7472754464)、[PR #7](https://github.com/Orionfy/fanzha-ark/pull/7#issuecomment-7472754751) |

### 部署版本记录（严格区分环境）

| 对象 | 版本 |
| --- | --- |
| B 组分支 | `b-group/backend-deploy` @ `334adbb` |
| 后端实际运行 | commit `334adbb`，API `1.0.0`，`APP_ENV=production`，端口 8000 |
| 集成分支 | `integration/midterm-abc` @ `334adbb` |
| RC1 冻结 | 标签 `rc1-midterm-20261207` → `fda81df` |
| RC1.1 标签 | `rc1.1-reliability-20261207` → `334adbb` |
| 正式 Pages 当前版本 | main `c31d21d` 构建（旧版，尚无 `api-config.js`，**未更新**） |
| Pages 候选版本 | PR #7 `release/pages-api-config-rc1` @ `c40f3bc`（未合并） |
| 交接文档提交 | `handover/1208` @ `92cfaeb` |

---

## 8. 12月9日联合验收准备（P5）

已准备 `docs/JOINT_ACCEPTANCE_1209.md`，包含：
- 四模块（闯关剧场 / 话术实战营 / 反诈海龟汤 / 反诈知识库）逐项记录表：测试时间、前端版本、后端 commit、API 地址、操作步骤、预期结果、实际结果、截图/录屏、问题与责任组、是否通过；
- 知识库额外检查：答题功能、即时反馈、知情同意流程、服务端研究记录、个人档案读取；明确本地练习档案与服务端研究档案分离、正式采集关闭；
- B 组开场预检清单与当日故障处理记录表。

**分工：** B 组负责后端/API/日志/故障处理与技术证据；A 组确认前端 UI 与行为；C 组确认数据协议/同意/研究记录；B 组不代替 A/C 下业务结论。

---

## 9. 已知限制与阻塞

1. **正式 Pages 仍为旧版**（main `c31d21d`，`api-config.js` 404）；PR #7 未合并，需负责人授权；12月9日联调请使用本地 5500 或候选树；
2. **临时隧道非永久部署**，地址变化需更新 `api-config.js` 并通知 A/C；
3. PR #8 的后端语义（assessment 不写入）尚未部署到当前运行实例；若采用该语义需重启后端；
4. 当前运行实例 CORS 仅放行 3 条 Origin，额外本地端口需 B 组临时加入并重启；
5. 本轮未合并 main、未合并任何 PR、未强推、未改写历史；12月9日验收结论以当日 A/B/C 联合记录为准。

---

## 10. 12月9日最小行动清单（B 组）

1. 开场前运行 `scripts/check_demo.ps1`，确认后端 health/ready 与四模块正常；
2. 确认公网地址与 `api-config.js` 一致，TLS 有效；
3. 协助 A/C 组使用本地前端（5500）或候选树联调；如需 PR #8 语义，先合并/重启；
4. 按 `docs/JOINT_ACCEPTANCE_1209.md` 记录每模块结果、截图/录屏、时间、版本；
5. 记录服务端日志与故障处理；验收后补充最终记录并提交交接分支。
