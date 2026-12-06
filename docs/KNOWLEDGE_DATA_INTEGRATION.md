# 《反诈方舟》知识库 × C 组研究数据链路说明（第二轮联合验收）

- 文档版本：v1.0，2026-12-06
- 代码基线：集成分支 `integration/midterm-abc`，HEAD `9cedbac`（统一接线 `ff12be7` 后追加 A 组兼容层修复；最新以 `git log` 为准）
- 验收环境：真实 Uvicorn 进程（`127.0.0.1:8011`，`APP_ENV=production`）+ 真实 SQLite（`runtime/joint_knowledge_data.sqlite3`）+ 真实进程重启；另一个验收窗口为公网集成分支实例（`ARK_RESEARCH_DB=runtime/public_research.sqlite3`）
- 联合验收结果：**知识库数据链路 28/28 通过**（3.2 s）；浏览器联合 UI **31/31**；公网恢复后前端重连 **31/31**；后端回归 `pytest 80/80`
- 相关文档：[C_GROUP_DATA.md](../C_GROUP_DATA.md)（C 组协议与合规边界原文）、[API_INTEGRATION.md](API_INTEGRATION.md)（三组统一 API 配置）、[B_GROUP_DEPLOYMENT.md](B_GROUP_DEPLOYMENT.md)（部署与 `ARK_RESEARCH_*` 当前取值）、[B_GROUP_REPORT.md](B_GROUP_REPORT.md) §7.4、§13

> 一句话结论：知识库原有功能（列表/详情/搜索/抽题/交卷/评分）保持不变；第二轮在"抽题→交卷"链路中加入**服务端 `quiz_id` 会话**，使知识库训练也能在用户知情同意后产生 `started/completed` 事件并落入 C 组 SQLite。后端进程重启后研究记录、个人档案与 CSV 导出完全一致（无重复、无错误关联），未同意/拒绝/撤回均不写入或删除记录。

---

## 1. 原有知识库功能（保持不变）

集成后知识库对学习者可见的功能与第一轮一致，未改页面交互与题库内容：

| 功能 | 接口/实现 | 集成后状态 |
| --- | --- | --- |
| 主题列表（10 个主题卡片） | `GET /api/knowledge/topics` + `knowledge-module/js/kb-main.js` | 正常；第一轮已修复列表补 `summary` 字段（审计 P2-1），使"按摘要搜索"可用 |
| 主题详情（套路拆解/典型话术/识别信号/防骗法则/案例复盘） | `GET /api/knowledge/topics/{topic_id}` | 正常（验收：详情小节数=6） |
| 抽题（5/10 题，可按主题筛选，不含答案） | `GET /api/knowledge/quiz` | 正常；**新增返回 `quiz_id`**（见 §2） |
| 交卷判分（正确率/评级/逐题复盘） | `POST /api/knowledge/quiz/submit` | 正常（服务端判分；验收：5 题全对 accuracy=100、评级"反诈专家"） |
| 旧客户端兼容 | 不带 `quiz_id` 的抽题/交卷 | 仍可普通练习（200），但不形成研究记录（故意设计） |

> B 组在知识库中的改动只有两处：① 第一轮修复列表 `summary`（搜索）与 GET 预检问题；② 第二轮为抽题/交卷增加服务端 `quiz_id` 会话与 C 组埋点。**题库内容与前端判分/展示逻辑未改**。

---

## 2. 新增：服务端 `quiz_id` 抽题会话与训练事件

### 2.1 为什么需要服务端会话

C 组协议要求"训练事件只能由服务端在真实业务接口内记录，客户端不得自行上报得分"。知识库原来是无状态判分（前端提交答案、服务端返回结果），服务端无法区分"真实抽题后交卷"与"伪造提交"。第二轮在 `knowledge/router.py` 增加最小服务端会话：

```python
# Temporary quiz challenge metadata only; never stores submitted answers or identity.
_quizzes = {}
QUIZ_TTL = 1800        # 30 分钟
MAX_QUIZZES = 2000     # 内存上限，超出淘汰最旧
```

### 2.2 三个接口的行为

| 接口 | 行为 |
| --- | --- |
| `GET /api/knowledge/quiz?count=5&topic_id=` | 从题库抽题（不含答案/解析）→ 生成 `quiz_id`（UUID4）→ 在内存登记"本次抽到的题目集合与每题选项数"与过期时间 → 若请求带 `X-Anonymous-ID` 且用户已同意，服务端记录 `knowledge/started` 事件 → 返回 `{questions, quiz_id}` |
| `POST /api/knowledge/quiz/submit` | 带 `quiz_id` 时校验：会话存在未过期、作答题目集合与抽题集合一致、选项范围合法；重复交卷或过期返回 **409**；校验通过后判分，并从内存移除会话，记录 `knowledge/completed` 事件（含 `correct/total`）。不带 `quiz_id`（旧客户端）仍可判分，但**不记录事件** |
| `DELETE /api/knowledge/quiz/{quiz_id}` | 前端重新抽题前主动退出上一场 → 记录 `knowledge/aborted`（无得分），不产生"completed" |

> 前端接线：`knowledge-module/js/api.js` 的 `getQuiz()` 保存返回的 `quiz_id` 并在重新抽题前 `DELETE` 旧会话；`submitQuiz()` 把 `{answers, quiz_id}` 一起提交。旧页面/旧客户端不传 `quiz_id` 时行为与集成前一致（可练习，不记录）。

### 2.3 事件口径（与 C 组协议一致）

| 模块标识 | started 时机 | completed 时机 | aborted 时机 | 得分字段 |
| --- | --- | --- | --- | --- |
| `knowledge` | 成功抽题并返回 `quiz_id`（已同意） | 交卷判分成功 | 主动退出测验（`DELETE /quiz/{id}`） | `correct`/`total`（客观题正确数/总题数） |
| `theater` | `POST /api/game/start` | 节点响应 `is_ending=true` | `DELETE /api/game/{id}` | 不记客观分 |
| `battle` | `POST /api/battle/start` | 对战结束（`is_over`） | `abort` / `DELETE` | 不记客观分 |
| `soup` | `POST /api/soup/start` | 揭晓（reveal） | `DELETE` | 不记客观分 |
| `assessment` | 教育性自查开始（仅 development） | 自查完成 | — | `score`（仅自查） |

> `assessment` 为 A 组版本化教育性自查（`ark-self-check-v1`），不是经过验证的人格量表；正式研究前保持关闭（仅 `development` 保存）。

---

## 3. 数据记录流程（端到端）

```text
浏览器生成/复用随机 UUID v4（localStorage）         ← 不采集姓名、学号、联系方式、自由对话
        │
        ▼
GET /api/research/notice          → 研究说明、协议版本 midterm-v1、数据集 development
PUT /api/research/consent {accepted:true, version:"midterm-v1"}
        │  （仅明确同意后，后续训练请求才带 X-Anonymous-ID；
        │    服务器每次写入重新校验同意状态，不是"一次同意永久信任"）
        ▼
GET /api/knowledge/quiz           → 服务端抽题 + 生成 quiz_id
        │  （已同意 → track_training('knowledge', quiz_id, 'started')）
        ▼
POST /api/knowledge/quiz/submit {answers, quiz_id}
        │  （服务端判分 → track_training('knowledge', quiz_id, 'completed',
        │     correct=答对数, total=总题数)）
        ▼
C 组 SQLite：participants / server_runs / events（dataset=development）
        │
        ▼
GET /api/research/profile         → 个人档案（started/completed/correct/total/accuracy/training_count）
GET /api/research/export.csv      → 授权导出（UTF-8 BOM；未配置令牌 → 503）
```

关键设计：

1. **事件只由服务端记录**：前端不再调用旧 `/api/research/events`（该接口固定 403），避免伪造训练/得分数据；
2. **同意是写入门槛**：`track_training()` 每次写入都在事务内验 `participants.consent=1` 且协议版本/数据集匹配；未同意直接返回不写；
3. **拒绝仍可训练**：拒绝/未同意只影响研究记录，不影响抽题、判分、评级、结果页；
4. **撤回即删除**：`PUT /consent {accepted:false}` 删除 `participants` 行，`server_runs`/`events` 通过外键 `ON DELETE CASCADE` 一并删除；
5. **数据错误不影响学习**：SQLite/IO 异常只记 warning，训练接口照常返回（"Research storage unavailable; training continues"）。

---

## 4. 字段与三张表

C 组研究库共三张表（`research.py` 建表语句，`PRAGMA foreign_keys=ON`）：

| 表 | 用途 | 关键字段 |
| --- | --- | --- |
| `participants` | 匿名参与者与同意状态 | `id`（UUID v4 主键）、`export_id`（导出用随机假名，唯一）、`consent`（0/1）、`version`（`midterm-v1`）、`consent_dataset`、`updated_at` |
| `server_runs` | 服务端真实训练局次关联 | `module`、`source_key`（真实业务 ID 的 SHA-256 哈希，仅内部关联）、`participant_id`（FK）、`run_id`（导出用随机 UUID，唯一）、`dataset`；主键 `(module, source_key, dataset)` |
| `events` | 训练事件 | `participant_id`（FK）、`event_id`、`run_id`、`module`、`event_type`（`started/completed/aborted`）、`occurred_at`（UTC）、`dataset`、`correct`、`total`、`score`；主键 `(participant_id, event_id)`，唯一约束 `(participant_id, dataset, module, run_id, event_type)` |

字段约束（服务端校验）：

- `correct` 与 `total` 必须同时提供；`correct ≤ total`；仅 `completed` 可带得分；仅 `knowledge` 模块可使用客观正确率；
- `total` 上限 1000、`score` 0–100；
- `X-Anonymous-ID` 必须是合法 UUID v4（否则 400）；
- 导出 CSV 字段：`participant_id, run_id, module, event_type, date_utc, dataset, correct, total, score`（`participant_id`/`run_id` 均为随机假名，不含游戏 ID）。

---

## 5. 知情同意的三种分支

| 用户选择 | 训练功能 | 研究记录 |
| --- | --- | --- |
| 未同意（默认） | 完全可用（抽题/交卷/判分/评级） | 不写任何记录；请求不带 `X-Anonymous-ID`；服务端即使收到标识也会再次拒绝（同意校验） |
| 拒绝 | 完全可用 | 不写记录；前端本地标记"已暂停采集"，刷新/多标签页也停止发送，直到用户重试确认删除 |
| 同意 | 完全可用 | 写入 `participants` 与训练事件；档案/导出可读取 |
| 同意后撤回 | 完全可用 | 删除该匿名标识的 `participants` 行及其全部 `server_runs`/`events`；档案不再读取到历史记录 |

验收证据（28/28 明细中的知情同意 7 项）：新匿名标识默认未同意；未同意时研究库 `participants/server_runs/events` 均为 0 且抽题/交卷正常；同意后知识库产生 started/completed；撤回后快照归零；拒绝同意用户可正常完成答题且无任何研究记录。

> 撤回语义与 C 组协议一致：删除"当前环境（development）的参与者、会话关联与全部记录"；已导出/汇总的数据需研究团队按合规流程处理，前端文案与协议中均有说明。

---

## 6. 持久化方案与部署参数

| 项目 | 方案/当前值 | 说明 |
| --- | --- | --- |
| 数据库 | SQLite（`ARK_RESEARCH_DB`） | 默认 `~/.local/share/fanzha-ark/{development,formal}.sqlite3`；本轮公网部署为 `runtime/public_research.sqlite3` |
| 数据集隔离 | `ARK_RESEARCH_MODE=development`（默认）/ `formal` | development 与 formal 必须使用**独立数据库、独立同意状态**；`formal` 仅在合规审查通过后启用，当前**未启用** |
| 导出授权 | `ARK_RESEARCH_EXPORT_TOKEN` | 仅通过环境变量注入；未配置时导出返回 **503（预期安全行为）**；错误令牌 403 |
| 数据库位置 | 必须在静态网站公开目录之外，权限 0600 | 正式部署需持久卷 + 定期备份（C 组数据方案负责） |
| 单 worker | 当前部署单 worker | 知识库 `quiz_id` 会话与训练内存会话一样存在进程内存；多 worker 会因会话不共享而 409/404，故**保持单 worker** |
| 数据库快照 | `docs/evidence/knowledge_data_integration.json` 内含重启前后 SQLite 快照 | 不含真实用户数据，仅开发测试合成数据 |

---

## 7. 重启恢复测试（核心证据 28/28）

完整记录：[docs/evidence/knowledge_data_integration.md](evidence/knowledge_data_integration.md) / [.json](evidence/knowledge_data_integration.json)；脚本：`scripts/knowledge_data_integration_check.py`（可重复执行，自动清理测试数据库）。

- 被测方式：真实 Uvicorn 进程（8011，production）+ 真实 SQLite + **真实进程重启**；检查项 **28 项全部通过**，总耗时 3.2 s。
- 测试分组：启动 1、原有功能 2、知情同意 7、知识库 2、数据写入 5、异常处理 2、授权导出 2、重启恢复 4、跨模块埋点 1、兼容性 2。

### 7.1 关键结论

| 结论 | 证据（摘自 28/28 明细） |
| --- | --- |
| 同意后知识库答题生成 started/completed 并落库 | `knowledge={'started':1,'completed':1,'aborted':0,'correct':5,'total':5,'accuracy':1.0}`；SQLite `events=2`，`event_rows=[('knowledge','started',None,None,None,'development'), ('knowledge','completed',5,5,None,'development')]`，`duplicate_groups=0` |
| 服务端判分与档案统计正确 | 全对 accuracy=100、评级"反诈专家"；档案 5/5、训练次数 1 |
| 重启后档案保留且一致 | before 与 after 的 `started/completed/correct/total/accuracy` 完全相同（1/1/5/5/1.0） |
| 重启后 CSV 导出一致、无重复 | 重启前 `before_len=318`，重启后 `after_len=318`；`events=2` 无重复 |
| 同一 `quiz_id` 重复交卷被拒绝 | HTTP 409 |
| 旧事件写入接口被禁止 | `POST /api/research/events` → **403**（事件仅由服务端记录） |
| 授权导出 | 无令牌 403、错误令牌 403；正确令牌返回 UTF-8 BOM CSV（2 行测试数据） |
| 未同意/拒绝无记录 | 未同意：snapshot 全 0；拒绝同意仍可答完且 snapshot 全 0 |
| 撤回删除记录 | 撤回后 snapshot 全 0，档案读不到历史记录 |
| 跨模块埋点 | 实战营 started/completed 同样由服务端记录 |
| 旧客户端兼容 | 无 `X-Anonymous-ID` 仍可抽题/交卷（200）；不传 `quiz_id` 仍可普通练习（200） |

### 7.2 重启时间线与 SQLite 快照

```text
2026-12-06T14:02:48 stopped
2026-12-06T14:02:49 restarted
重启耗时：1029.6 ms
```

重启前后 SQLite 快照（`participants=1, server_runs=1, events=2` 且 `duplicate_groups=0`，事件行完全一致）：

```json
{
  "before_restart": {
    "participants": 1, "server_runs": 1, "events": 2,
    "event_rows": [["knowledge","started",null,null,null,"development"],
                   ["knowledge","completed",5,5,null,"development"]],
    "duplicate_groups": 0
  },
  "after_restart": {
    "participants": 1, "server_runs": 1, "events": 2,
    "event_rows": [["knowledge","started",null,null,null,"development"],
                   ["knowledge","completed",5,5,null,"development"]],
    "duplicate_groups": 0
  }
}
```

### 7.3 浏览器 UI 证据（真实 Chrome）

- [`docs/evidence/joint_ui_check.md`](evidence/joint_ui_check.md)（31/31，集成后端 8001）：知识库列表 10、详情小节 6、自测交卷并展示结果页、知情同意面板可用、同意后 `knowledge started/completed` 写入研究库、档案正确率与训练次数可读；
- [`docs/evidence/public_reconnect_check.md`](evidence/public_reconnect_check.md)（31/31，公网恢复后）：同一套断言在公网 HTTPS 后端上全部通过；
- 截图：
  - ![研究数据同意面板](screenshots/joint_knowledge_consent.png)
  - ![知识库自测结果页](screenshots/joint_knowledge_result.png)

> 浏览器测试在封闭网络执行，CDN 由浏览器层注入最小 Bootstrap 兜底（不改仓库代码，不影响业务断言），详见 [API_INTEGRATION.md](API_INTEGRATION.md) §8.1。

---

## 8. 边界与限制

| # | 边界 | 说明 / 责任 |
| --- | --- | --- |
| 1 | `quiz_id` 会话在**内存**，TTL 30 分钟 | 进程重启后未交卷的抽题会话丢失（交卷返回 409，需重新抽题），与训练内存会话一致；已完成的 `started` 事件保留（可作为"未完成局次"单列，C 组协议已考虑） |
| 2 | **单 worker** | 知识库会话与训练会话均在进程内；多 worker 需要共享会话存储（C 组/B 组共同评估，中期不启用） |
| 3 | **formal 模式未启用** | 当前为 `development`；正式采集需 D3/D4 合规确认、正式文案与独立数据库，B 组不擅自开启 |
| 4 | 导出令牌未配置 | 公网部署 `ARK_RESEARCH_EXPORT_TOKEN` 未配置 → `/api/research/export.csv` 返回 503，属**预期安全行为**，不是故障 |
| 5 | B 组不重复建设持久化 | 研究数据存储/导出/合规由 C 组负责；B 组只做部署、路由挂载、安全继承与环境变量注入 |
| 6 | 教育性自查 `assessment` | 不是经过验证的人格量表；正式研究前保持关闭（仅 development 保存） |
| 7 | 研究数据 ≠ 对局存档 | 后端重启清空的是**对局内存会话**（预期）；C 组 SQLite 中的研究学习数据在重启后完整保留，两者不要混淆 |

---

## 9. 验收结论（本轮任务三）

| 验收要求 | 结论 | 证据 |
| --- | --- | --- |
| 原有知识库功能保持不变 | ✅ 列表/详情/搜索/抽题/交卷/评分全部正常 | 28/28 明细"原有功能/知识库"组；联合 UI 31/31 |
| 知识库训练可写入 C 组研究数据 | ✅ 服务端 `quiz_id` 会话 + started/completed 事件落 SQLite | `knowledge_data_integration.md` §数据写入 |
| 知情同意/拒绝/撤回逻辑正确 | ✅ 未同意/拒绝不写；撤回删除 | 同上"知情同意"7 项 |
| 重启后可恢复、无重复 | ✅ 档案/CSV/SQLite 一致，重启耗时 1029.6 ms | 同上"重启恢复"4 项 + SQLite 快照 |
| 旧客户端兼容 | ✅ 无 `quiz_id`/无标识仍可练习，不形成记录 | 同上"兼容性"2 项 |
| 未伪造训练数据 | ✅ 旧事件接口 403，事件只由业务接口产生 | 同上"异常处理" |
| 浏览器真实可用 | ✅ 31/31（集成后端）与 31/31（公网重连） | `joint_ui_check.md`、`public_reconnect_check.md` |

> 复现命令：`theater-module/anti-fraud-game/.venv/Scripts/python.exe scripts/knowledge_data_integration_check.py`（自动清理测试库）；浏览器检查：`scripts/joint_ui_check.py --help`（需静态服务 5500 与集成后端，本机无外部 CDN，脚本会注入最小 Bootstrap 兜底）。
