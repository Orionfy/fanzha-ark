# 《反诈方舟》A/B/C 跨组联合验收记录（第三轮 · 中期检查候选版本）

- 文档版本：v1.0，2026-12-06（第三轮：联合验收、版本冻结与中期材料）
- 编写单位：B 组（后端开发与部署）；本文由 B 组整理，**不代替 A/C/D 组的业务、规范与验收确认**
- 记录时间：2026-12-06 21:50–22:06（UTC+8，以 `docs/evidence/round3/` 各证据文件生成时间为准）
- 候选验收版本：集成分支 `integration/midterm-abc` @ `7988d8b`（含第三轮代码/证据提交）
- 联合验收对象：A 组前端 × B 组后端与部署 × C 组研究数据链路（同一进程、同一公网地址）
- 证据目录：`docs/evidence/round3/`（本轮原始输出）、`docs/evidence/`（第一/二轮归档）、`docs/audit/`（第一轮审计与浏览器报告）、`docs/screenshots/round3/`（本轮截图）
- 配套文档：[MIDTERM_HANDOVER.md](MIDTERM_HANDOVER.md)（中期技术交接说明）、[B_GROUP_DEPLOYMENT.md](B_GROUP_DEPLOYMENT.md)（部署与故障恢复）、[API_INTEGRATION.md](API_INTEGRATION.md)（统一 API 配置）、[KNOWLEDGE_DATA_INTEGRATION.md](KNOWLEDGE_DATA_INTEGRATION.md)（知识库 × C 组数据链路）、[B_GROUP_ACCEPTANCE.md](B_GROUP_ACCEPTANCE.md)（B 组阶段成果）、[TEST_REPORT.md](TEST_REPORT.md)（测试记录）

> **文档提交后最终远端状态（2026-12-06 22:15）：** 集成分支 `integration/midterm-abc` = `d2ca245`、B 组分支 `b-group/backend-deploy` = `826c54c`、`main` 保持 `c31d21d`；与 `7988d8b`/`a826f76` 相比仅新增本记录与交接文档提交，**不改变被测代码与测试结果**。PR #6 最终状态以 PR 页面为准（当前 17 提交 / 114 文件、`mergeable=True (clean)`）。

> 一句话结论：集成分支 `integration/midterm-abc` @ `7988d8b` 在真实公网环境（重建后的新隧道地址）完成第三轮复跑——后端回归 `pytest 80/80`、前端单测 `4/4`、知识库 × C 组数据链路 `28/28`、联合 UI 本地 `36/36`、公网 HTTPS `14/14`、公网四模块 E2E `78/78`、公网联合 UI `36/36`；期间发生**真实隧道被 Cloudflare 回收事件**，已按流程重建新隧道并复验通过。本文同时明确：A 组业务/UI 规范、C 组数据规范与正式采集条件**尚未获得跨组书面确认**，相关内容一律标注“待跨组确认”。

---

## 1. 候选验收版本与版本状态

### 1.1 分支与提交（2026-12-06 22:00 前后核实）

| ref | 提交 | 提交信息 / 说明（真实 git） |
| --- | --- | --- |
| `main` | `c31d21d` | `Release approved Ark V11 frontend`（2026-12-06 13:38:59，`local main` 与 `origin/main` 一致，落后 0） |
| `origin/b-group/backend-deploy`（B 组 PR #6 源分支） | `a826f76` | `test(round3): 第三轮联合验收证据（版本核查/回归/知识库/联合UI/公网）`；`git ls-remote` 实测远端即 `a826f76`，`git rev-list --count main..a826f76` = 16 |
| `integration/midterm-abc`（联合验收候选版本） | `7988d8b` | 同上提交信息的集成分支版本；`git ls-remote` 实测远端即 `7988d8b`，`git rev-list --count main..7988d8b` = 31 |
| `origin/dot/ark-midterm-a`（A 组） | `bbf0e53` | `style: streamline homepage and prioritize training entry`（2026-12-05 20:24:14）；对应 PR #5（Draft） |
| `origin/feature/c-group-data`（C 组） | `46f95b3` | `feat: complete consent-gated research data and validation`（2026-12-06 10:07:30）；**无 PR** |

第三轮两个提交（`40c2422` 隧道失效重建与验收脚本、`7988d8b` 第三轮证据）在集成分支上位于 `05e61ac` 之后；B 组分支上对应提交为 `f6180e0`、`a826f76`。二者均已推送远端（`git ls-remote` 实测）。

### 1.2 版本状态核查摘要（引用 `docs/evidence/round3/version_status.*`）

`version_status.json` 的核查快照时间为 **2026-12-06T21:58:55+08:00**，当时工作区 HEAD 为 `05e61ac` 且存在第三轮未提交文件；随后本轮证据/脚本于 21:59:18–21:59:19 提交为 `40c2422`、`7988d8b`，因此**当前真实 HEAD 以本文 1.1 与 `git log` 为准**，快照中的 HEAD 与 diff 计数不代表最终值。

| 对比（快照，`main` → 目标） | 快照值（21:58:55） | 当前 `git` 实测补充 |
| --- | --- | --- |
| `main` → `integration/midterm-abc` | 29 提交；101 文件；+20532 / −508 | 31 提交；123 文件；+23957 / −508（`git diff --shortstat main 7988d8b`） |
| `main` → `b-group/backend-deploy` | 14 提交；90 文件；+19144 / −58 | 16 提交；112 文件；+22569 / −58（`git diff --shortstat main a826f76`） |
| `main` → A 组分支 | 3 提交；18 文件；+348 / −839 | —（未变化） |
| `main` → C 组分支 | 1 提交；36 文件；+1417 / −975 | —（未变化） |

包含关系（快照实测，均以 merge-base 判定）：集成分支包含 `main` 顶、A 组 `bbf0e53` 顶、C 组 `46f95b3` 顶，三者均为 `True`；`main` **未包含** B 组分支（`False`）；`local main` 落后 `origin/main` 为 0。本轮**未执行任何合并、变基或强制推送**。

| PR | 快照状态（21:58:55） | 说明 |
| --- | --- | --- |
| **PR #6**（`b-group/backend-deploy` → `main`） | open、非 Draft、`mergeable=True (clean)`、14 提交 / 90 文件、head `eead9f9` | 快照后本轮 2 个提交已推送至 `a826f76`，PR #6 会随推送自动更新；**最终提交数、文件数与可合并状态以 PR 页面为准**（<https://github.com/Orionfy/fanzha-ark/pull/6>） |
| **PR #5**（A 组 `dot/ark-midterm-a` → `main`） | **Draft**、`mergeable=False (dirty)`、3 提交 / 18 文件、head `bbf0e53`、base `ec85032` | base 落后于当前 `main c31d21d`，需 A 组/评审人决定 rebase 或重新提交，见第 6 节 |
| C 组分支 PR | **无** | `origin/feature/c-group-data` 已合入集成分支，但尚未对 `main` 开 PR，需 C 组/主协调者决策 |

> 时效性声明：PR 的提交数、可合并状态、head SHA 会随推送变化。本文中的 PR 数据是 `version_status` 快照 + `git ls-remote` 的组合，**不得作为合并当刻的依据**；写材料/合并前必须复核 PR 页面与最新 `git log`。

---

## 2. 联合验收范围与方法

| 环境类别 | 含义 | 本轮覆盖 |
| --- | --- | --- |
| 本地单元/回归测试 | 本机 venv / Node 直接运行，不依赖已部署实例 | `pytest 80/80`、前端单测 `4/4` |
| 集成分支测试 | 工作区检出 `integration/midterm-abc` @ `7988d8b`，本地起真实进程：`127.0.0.1:8000`（公网回源后端，生产模式；本机直连亦用于确认后端健康）、`127.0.0.1:8011`（知识库数据链路专用）、`127.0.0.1:8001`（联合验收后端）、`127.0.0.1:5500`（静态前端） | 知识库 × C 组数据链路 `28/28`、联合 UI 本地 `36/36`；隧道失效时以本机 8000 健康检查判定后端正常 |
| 公网测试 | 通过重建后的新 Cloudflare 快速隧道 `https://decide-representative-sussex-finding.trycloudflare.com` 访问同一后端（回源 `127.0.0.1:8000` 本地进程，不是独立云服务器） | 公网 HTTPS `14/14`、公网四模块 E2E `78/78`、公网联合 UI `36/36` |
| 合成数据测试 | 测试过程自建的 SQLite 数据库（`runtime/joint_knowledge_data.sqlite3`、`runtime/joint_ui.sqlite3`、公网 `runtime/public_research.sqlite3`）与仓库内本地题库（知识库 10 主题 / 30 题），数据由验收脚本生成并自动清理或仅作测试记录 | 知识库链路、联合 UI、公网 UI 的同意/事件/导出/重启恢复 |

证据可复跑：一键脚本 `scripts/run_round3_acceptance.ps1`；分步命令见 [MIDTERM_HANDOVER.md](MIDTERM_HANDOVER.md) §2，每份证据的时间/版本/环境/结果见同文 §3，第三轮测试明细见 [TEST_REPORT.md](TEST_REPORT.md) §14。

---

## 3. B 组验收（技术项，B 组自验）

| 验收项 | 实测结果 | 环境 | 证据 |
| --- | --- | --- | --- |
| 后端真实启动 | 集成后端启动成功，耗时 **1037 ms**（1/1） | 集成分支本地 8011 | [knowledge_data_integration.md](evidence/round3/knowledge_data_integration.md) |
| 公网 API 可用 | `GET /api/health` HTTP 200，`env=production`、`version=1.0.0`（uptime 27905 s） | 公网新地址 | [public_https_verification.md](evidence/round3/public_https_verification.md) |
| HTTPS / TLS / 生产模式 / CORS | **14/14 通过**；TLSv1.3、`TLS_AES_256_GCM_SHA384`、证书 CN=`trycloudflare.com`、WE1、有效期至 2027-03-03；HTTP→HTTPS 301 | 公网新地址 | 同上 |
| production 关闭调试接口 | `/docs`、`/redoc`、`/openapi.json`、`/api/games` 均 **404**（4/4） | 公网新地址 | 同上 |
| 四模块 API 完整性 | 公网 E2E **78/78 通过**：剧场 24、实战营 19、海龟汤 14、知识库 13、通用/部署 8；总耗时 271.1 s；剧场 9/9 场景完整通关 | 公网新地址 | [e2e_public.md](evidence/round3/e2e_public.md) |
| 停服错误反馈与恢复（第二轮真实演练） | 停服后 **1.04 s** 公网返回 **502**；重启后本机 **0.09 s**、公网 **0.89 s** 恢复 200（隧道无需重建） | 第二轮公网（旧地址，已于第三轮失效） | [deployment_recovery_drill.md](evidence/deployment_recovery_drill.md) |
| 隧道失效与重建（第三轮真实事件） | 旧地址约 7 小时后被 Cloudflare 回收（DNS 不存在 / HTTP 530 / SSL 握手超时）；本机后端仍 200 → 判定隧道失效；重建新隧道后健康检查 **约 1.0 s** 恢复 200，四模块接口 9/5/6/10 + `/api/research/notice`=`midterm-v1` | 第三轮公网（旧→新地址） | [tunnel_failure_recovery.md](evidence/round3/tunnel_failure_recovery.md) / `.json` |
| 后端会话与稳定性（第二轮归档） | 稳定性 **28/28**：冷启动 1355 ms、重启 1303 ms、并发 120/120、TTL/限流/容量全通过、重启后旧会话 404 | 本机独立 8100–8103 | [stability.md](evidence/stability.md) |

---

## 4. A 组验收（B 组技术验证；A 组业务/UI 规范确认**待 A 组**）

> 本节只证明“A 组前端在集成分支 + 统一 API 配置下技术上可运行、请求指向正确”，**不代表 A 组完成其业务/UI 验收签署**；A 组相关事项见第 6 节。

| 验收项 | 实测结果 | 环境 | 证据 |
| --- | --- | --- | --- |
| 统一 API 三别名 | 四个模块均满足 `ARK_API_CONFIG.baseUrl`、`ArkApiBase`、`ARK_API_BASE_URL` 三别名同值；首页统一配置生效（`baseUrl`/`ArkApiBase` 及进度、档案入口） | 本地 5500+8001；公网 5500+新地址 | [joint_ui_check_local.md](evidence/round3/joint_ui_check_local.md)、[public_frontend_check.md](evidence/round3/public_frontend_check.md) |
| 四模块页面可访问 | 剧场 9 / 实战营 5 / 海龟汤 6 / 知识库 10 条列表数据正常加载 | 同上 | 同上 |
| 无未捕获 JS 错误 | 四模块 `pageerror=[]`、`console error=[]` | 同上 | 同上 |
| 个人档案展示 | 首页档案展示正常：`count=0`、`coverage=0/4`、`accuracy=—`（本机无训练记录时的默认值） | 本地 5500+8001；公网 5500+新地址 | 同上 |
| 零 `127.0.0.1` 回环 | 本地：12 个 `/api/` 请求全部发往 `127.0.0.1:8001`；公网：11 个请求全部发往新地址；**发往 `127.0.0.1:8000` 的请求均为 0** | 同上 | 同上 |
| 浏览器检查总数 | 本地 **36/36**、公网 **36/36** | 同上 | 同上 |

**待 A 组确认**：首页个人档案字段语义（count / coverage / accuracy 的定义与展示口径）、UI/交互规范的最终确认、A 组遗留 P3 项（422 错误提示、非 Chrome 提示、结算后会话清理、实战营过期引导等）的处理决定，以及 PR #5 的 rebase/合并方案。

---

## 5. C 组验收（B 组技术验证；C 组数据规范/同意文案/正式采集条件确认**待 C 组**）

> 本节只证明“C 组研究数据链路在集成分支上按当前实现技术可用”，**不代表 C 组完成数据规范、同意文案、合规与正式采集条件确认**；相关事项见第 6 节。所有研究记录均为测试中生成的匿名 UUID 与合成作答，**不是真实用户数据**。

| 验收项 | 实测结果 | 证据 |
| --- | --- | --- |
| 知识库数据链路总项 | **28/28 通过**（失败 0，总耗时 3.4 s；重启耗时 1040.7 ms） | [knowledge_data_integration.md](evidence/round3/knowledge_data_integration.md) / `.json` |
| 匿名 UUID 刷新稳定 | 刷新前后匿名 UUID 相同（浏览器实测 `before=after`） | [joint_ui_check_local.md](evidence/round3/joint_ui_check_local.md)、[public_frontend_check.md](evidence/round3/public_frontend_check.md) |
| 知情同意生效 | 面板可加载、同意成功后显示“已同意”；`PUT /api/research/consent` 200；刷新后同意状态保持 `accepted=true, version=midterm-v1` | 同上 |
| 同意后事件记录 | 知识库 `started/completed` 两条事件写入 SQLite（`events=2`，`duplicate_groups=0`），服务端判分与档案统计一致 | knowledge_data_integration（数据写入 5 项） |
| 拒绝不写 | 未同意/拒绝同意的标识在服务端无任何参与者/事件记录，且仍可正常练习 | 同上（知情同意 7 项） |
| 撤回删除 | 撤回同意后该匿名标识的全部研究记录被删除，档案不可再读到历史研究记录 | 同上 |
| CSV 导出 | 正确令牌导出 UTF-8 BOM CSV（2 行、字段符合协议）；无令牌/错误令牌被拒绝（403）；**公网演示环境未配置 `ARK_RESEARCH_EXPORT_TOKEN`，`/api/research/export.csv` 返回 503 属预期安全行为** | 同上（授权导出 2 项）+ 部署环境变量说明 |
| 重启数据保留 | 后端进程真实重启后档案、事件、CSV 导出完全一致（`before=after`、CSV 318=318、`events=2` 无重复） | 同上（重启恢复 4 项 + SQLite 快照） |
| 事件不可伪造 / 旧客户端兼容 | 旧事件写入接口 403；重复交卷 409；无 `quiz_id`/无匿名标识的旧客户端仍可练习但不形成研究记录 | 同上（异常处理/兼容性） |
| 浏览器真实链路 | 本地 36/36、公网 36/36；知识库自测 + 同意面板 + 结果页 + 档案读取均通过 | 同上两份联合 UI 证据；截图 `docs/screenshots/round3/joint_knowledge_consent.png`、`joint_knowledge_result.png` |

**待 C 组确认**：研究数据字段与 CSV 字段/编码规范、知情同意文案版本（`midterm-v1`）与措辞、撤回/删除语义与保留期限、`formal` 正式采集的合规条件与独立数据库、导出令牌注入流程与持久卷/备份方案，以及 C 组分支对 `main` 的 PR/合并方式。

---

## 6. 未获跨组确认事项清单（不得写“已通过”）

| # | 事项 | 归属 | 当前状态 |
| --- | --- | --- | --- |
| 1 | A 组首页个人档案字段语义与 UI/交互规范最终确认 | A 组 | **待跨组确认**（B 组仅做技术验证 36/36） |
| 2 | A 组遗留 P3 项处理决定（422 提示、非 Chrome 提示、结算后会话清理 P3-7、实战营过期引导 P3-8 等） | A 组 | **待跨组确认**（见 `docs/B_GROUP_ACCEPTANCE.md` §7.5） |
| 3 | A 组 PR #5（Draft，`mergeable=False (dirty)`）的 rebase/重提/合并方案 | A 组 + 主协调者 | **待跨组确认** |
| 4 | C 组研究数据字段、同意文案、撤回/删除语义、保留期限 | C 组 | **待跨组确认** |
| 5 | C 组 `formal` 正式采集条件（合规确认、独立数据库、导出授权） | C 组 / D 组 | **未启用**；当前 `dataset=development` |
| 6 | C 组研究数据持久卷、备份与 `ARK_RESEARCH_EXPORT_TOKEN` 注入流程 | C 组 / 部署人 | **待跨组确认**；当前未配置令牌，导出 503 属预期 |
| 7 | C 组分支对 `main` 的 PR 与合并方式 | C 组 + 主协调者 | **无 PR**（分支已合入集成分支） |
| 8 | 版本冻结/合并顺序与线上 GitHub Pages 重新验收安排 | 主协调者 / 评审人 | **待决策**（建议见 [MIDTERM_HANDOVER.md](MIDTERM_HANDOVER.md) §5） |
| 9 | 中期演示是否以临时隧道形态交付、演示机常开保障 | 主协调者 / 演示负责人 | **待决策**（隧道已发生一次真实失效，存在再次失效风险） |
| 10 | 其他文档中历史公网地址的处置（`docs/API_REFERENCE.md`、`docs/B_GROUP_REPORT.md`、`docs/audit/*` 仍含旧地址） | 主协调者 | **待决策**：旧地址为历史记录，证据文件未修改；是否加注说明由主协调者安排 |

---

## 7. 测试环境与数据性质声明（严格区分）

| 声明项 | 实际情况 |
| --- | --- |
| 本地测试 | `pytest 80/80`（本机 venv，Python 3.10.11、pytest 9.2.0）、前端 Node `--test` 4/4；不依赖部署实例 |
| 集成分支测试 | 代码为 `integration/midterm-abc` @ `7988d8b`；知识库链路使用本地 8011 真实 Uvicorn + 真实 SQLite + 真实进程重启；联合 UI 使用本地 5500 静态服务 + 8001 集成后端；公网回源后端为本地 8000 进程（同一集成分支代码，本机直连可验证） |
| 公网测试 | 目标为重建后的新隧道地址；后端进程以 production 模式运行在 `127.0.0.1:8000`，由隧道回源；不是独立云服务器，公网与本地不是两个版本 |
| 合成数据测试 | SQLite 中的参与者/事件/CSV 均为验收脚本以匿名 UUID 生成的测试数据；知识库题库为仓库本地数据（10 主题 / 30 题）；测试库可重复执行并自动清理 |
| 真实用户测试 | **未开展**；**无真实参与者数据** |
| 正式采集 | **未启用** `formal` 采集（`dataset=development`）；未配置导出令牌（导出 503 为预期安全行为） |
| 浏览器环境 | 本机 Chrome（Playwright headless，1280×900）；本机无法访问外部 CDN，脚本在浏览器层注入最小 Bootstrap 兜底，**未修改仓库前端代码**（限制说明见各证据 §8.1） |

> 结论口径：以上均为**技术验收**证据，可用于中期检查“可运行、可演示、可核验”；**不得表述为真实用户测试或正式研究数据采集**。

---

## 8. 联合验收结论（技术层面）

1. **可运行**：集成分支 `7988d8b` 在本机与公网均可完整运行四模块 + C 组研究数据接口；公网 HTTPS 14/14、E2E 78/78。
2. **可演示**：真实公网可通过新隧道地址访问；`pytest 80/80`、前端单测 4/4、知识库链路 28/28、联合 UI 本地/公网各 36/36。
3. **可恢复**：第二轮完成真实停服/重启演练（1.04 s→502、0.89 s 恢复）；第三轮发生**真实隧道失效**并按文档重建恢复（约 1.0 s 恢复 200），恢复流程经真实事件验证。
4. **边界清晰**：A 组业务/UI 规范、C 组数据规范与正式采集条件尚未获跨组确认，本文均已标注“待跨组确认”，不以技术验证代替他组确认。
5. **版本可冻结（建议）**：以 `integration/midterm-abc` @ `7988d8b` 作为中期检查候选冻结版本；PR #6 的合并、A 组 PR #5 处理、C 组分支 PR 与线上 Pages 重验需主协调者决策，详见 [MIDTERM_HANDOVER.md](MIDTERM_HANDOVER.md) §5。

---

## 9. 证据索引（本轮）

| 证据 | 时间（UTC+8） | 结果 |
| --- | --- | --- |
| [tunnel_failure_recovery.md](evidence/round3/tunnel_failure_recovery.md) / `.json` | 21:50:28 | 旧隧道失效（ConnectTimeout）→ 新隧道健康 200（约 1.0 s）→ 接口复验 |
| [knowledge_data_integration.md](evidence/round3/knowledge_data_integration.md) / `.json` | 21:52:33 | 28/28，3.4 s |
| [joint_ui_check_local.md](evidence/round3/joint_ui_check_local.md) / `.json` | 21:52:34 | 36/36（5500 + 8001） |
| [public_https_verification.md](evidence/round3/public_https_verification.md) / `.json` | 21:52:55 | 14/14（新地址） |
| [e2e_public.md](evidence/round3/e2e_public.md) / `.json` | 21:57:45 | 78/78，271.1 s |
| [public_frontend_check.md](evidence/round3/public_frontend_check.md) / `.json` | 21:57:46 | 36/36（新地址） |
| [version_status.md](evidence/round3/version_status.md) / `.json` | 21:58:55 | 分支/diff/PR 快照（快照早于最终 2 提交） |
| [pytest_output.txt](evidence/round3/pytest_output.txt)、[frontend_unit_tests.txt](evidence/round3/frontend_unit_tests.txt) | 第三轮复跑批次（输出文件未写入时间） | 80/80、4/4 |

完整证据索引（含时间/版本/环境/命令/失败情况）见 [MIDTERM_HANDOVER.md](MIDTERM_HANDOVER.md) §3；第三轮测试明细见 [TEST_REPORT.md](TEST_REPORT.md) §14。

---

> 声明：本文所有数字均来自 `docs/evidence/round3/`、`docs/evidence/`、`docs/audit/` 原始证据文件或真实 `git` 输出；未修改任何源码、证据文件或截图；未执行 `git commit`、未合并分支、未重启任何服务。未获 A/C/D 组确认的事项均标注“待跨组确认”。
