# 反诈方舟｜C 组数据接口与联调交付（2026-12-07 · V3）
负责人：万瀚涵。依据 12 月 7 日小组任务通知；本轮为中期开发测试，不是正式研究启动许可。D3 已通过，保留原六题反诈情境自测，不新增量表，得分仅用于当次答题反馈。

## 1. 接入约定和运行环境

- 后端原 FastAPI，所有路径以下均相对于 B 组实际 API origin（不含尾部 /）。本地示例 http://127.0.0.1:8000；正式前端必须使用 B 组确认的 HTTPS API。
- JSON 请求使用 Content-Type: application/json；个人接口使用 X-Anonymous-ID: 浏览器随机生成的小写 UUID v4（本地持久化）。它是访问凭据/假名化标识，不是实名或经过身份认证的用户 ID，不得出现在 URL、截图、共享日志或研究导出中。清除浏览器存储后无法恢复关联。
- CORS 需允许实际前端 origin、GET/PUT/POST/DELETE/OPTIONS、Content-Type、X-Anonymous-ID；导出仅由授权人员使用 Authorization，禁止嵌入网页。
- 环境：ARK_RESEARCH_MODE 默认 development；正式研究未获授权前禁止 formal。ARK_RESEARCH_DB 指向静态目录外的独立 SQLite 文件；开发与正式使用不同文件、不同同意状态，不得复用。数据库文件权限 0600；部署需持久卷、访问限制、备份及恢复方案。
- ARK_RESEARCH_EXPORT_TOKEN 由服务端安全配置；默认不可导出。B 组部署使用单 worker（现有游戏会话和知识挑战在内存），重启恢复学习数据，不保证未完成会话恢复。

本地启动（仓库根目录；仅使用临时开发数据库，不接触真实研究库）：
```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install fastapi uvicorn httpx pytest
export ARK_RESEARCH_MODE=development
export ARK_RESEARCH_DB="$(mktemp -d)/research.sqlite3"
cd theater-module/anti-fraud-game
../../.venv/bin/python -m uvicorn api:app --host 127.0.0.1 --port 8000
```
另开终端从根目录运行 python3 -m http.server 5500 --bind 127.0.0.1，访问 http://127.0.0.1:5500/。ABC 联调分支由 B 组维护根目录 api-config.js，优先使用 window.ARK_API_CONFIG.baseUrl；C 分支兼容 window.ArkApiBase 和 window.ARK_API_BASE_URL。

## 2. 接口说明（12 月 7 日交付）

| 方法 | 路径 | 身份头 | 正常结果 |
| --- | --- | --- | --- |
| GET | /api/research/notice | 无需 | 200：同意文案、版本、环境 |
| GET | /api/research/consent | 必须 | 200：当前同意状态 |
| PUT | /api/research/consent | 必须 | 200：同意或撤回后的状态 |
| GET | /api/research/profile | 必须 | 200：当前环境档案；未同意/撤回返回空档案 |
| POST | /api/research/assessment | 无需；兼容旧调用 | 200：仅反馈，recorded=false |
| GET | /api/research/export.csv?dataset_name=development | Bearer 导出令牌 | 200：授权 CSV |
| POST | /api/research/events | 不供前端调用 | 合法请求返回 403，不可客户端伪造事件 |

### 2.1 知情同意：GET /notice、GET /consent、PUT /consent

GET /notice 示例：
```json
{"version":"midterm-v1","text":"研究说明全文（以服务器返回为准）","dataset":"development"}
```
| 字段 | 类型 | 含义 |
| --- | --- | --- |
| version | string | 同意文案版本，当前 midterm-v1 |
| text | string | 研究目的、最小记录范围、拒绝和撤回说明 |
| dataset | string | development 或 formal |

GET /consent 无请求体，默认返回 {"accepted":false,"version":"midterm-v1"}。只有当前数据库、当前版本和当前环境内明确同意才返回 true。

PUT /consent 请求：
```json
{"accepted":true,"version":"midterm-v1"}
```
| 字段 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| accepted | boolean | 是 | true=明确同意；false=拒绝或撤回，不接受字符串 |
| version | string | 是 | 必须为 midterm-v1；不允许额外字段 |

成功 200：{"accepted":true,"version":"midterm-v1"}。同意后仅后续实际训练事件可记录；不追溯同意前活动。拒绝不会阻断学习。重复同意不产生重复参与者。

### 2.2 撤回：PUT /consent

请求 {"accepted":false,"version":"midterm-v1"}，成功 200：{"accepted":false,"version":"midterm-v1"}。同一接口负责拒绝与撤回，无独立 DELETE 路由。服务端事务删除参与者、会话关联和事件；再次 GET /consent 返回 false，GET /profile 返回空档案；重复撤回仍成功。撤回后的训练仍可正常进行但不新增研究事件。客户端立即暂停身份头发送；网络失败保留 pending 状态，跨页面和刷新后仍暂停，提示用户重试，不得显示删除成功。已导出的资料与已汇总结果不保证自动追回，需团队按研究流程处理。

### 2.3 个人档案：GET /profile

无需请求体，只读当前 UUID 对应的已同意记录。以下示例为完成 1 次知识库训练、5 题答对 4 题的预期返回（非实测个人数据）：

```json
{
  "dataset":"development",
  "modules":{
    "theater":{"started":0,"completed":0,"aborted":0,"correct":0,"total":0,"accuracy":null},
    "battle":{"started":0,"completed":0,"aborted":0,"correct":0,"total":0,"accuracy":null},
    "soup":{"started":0,"completed":0,"aborted":0,"correct":0,"total":0,"accuracy":null},
    "knowledge":{"started":1,"completed":1,"aborted":0,"correct":4,"total":5,"accuracy":0.8},
    "assessment":{"started":0,"completed":0,"aborted":0,"correct":0,"total":0,"accuracy":null}
  },
  "training_count":1,"accuracy":0.8,"correct":4,"total":5,"latest_assessment":null
}
```

| 字段 | 类型 | 计算/预期 |
| --- | --- | --- |
| dataset | string | 当前环境，开发测试标明 development |
| modules | object | theater=反诈剧场，battle=话术对抗，soup=反诈海龟汤，knowledge=知识库；assessment 为兼容旧接口的空占位，不是第五训练模块 |
| started/completed/aborted | integer | 各模块实际开始/完成/主动退出次数；每局至多一个终态 |
| correct/total | integer | 有客观题的知识库实际正确数/总题数；无记录时均为 0 |
| accuracy | number/null | 正确数/总题数，0–1；无答题记录为 null，前端显示 — 而不是 0% |
| training_count | integer | 四模块 completed 总和，不含自测 |
| latest_assessment | null | 旧字段兼容；本轮始终 null，不作为档案指标 |

覆盖率由完成次数大于 0 的四模块数量 / 4 派生。首次访问、拒绝、撤回、陌生 UUID 均返回相同结构的零值档案而非 404；客户端不得把本地练习记录与服务端研究统计相加。

### 2.4 反诈情境自测（D3 保持不变）

原六题与答案依据不改；优先前端直接反馈，不发送答案或成绩。兼容 POST /assessment，输入 instrument="ark-self-check-v1"、attempt_id=UUID v4、answers=长度为 6 的整数数组（每项 0/1/2）。例如答案 [1,0,2,0,1,0] 返回：
```json
{"instrument":"ark-self-check-v1","correct":5,"total":6,"score":83.33,"recorded":false}
```
两个环境、无论是否同意均不创建自测事件，不写入个人档案或导出；重复调用仍仅返回反馈。旧开发自测记录从 profile 和 export 排除；未擅自删除既有数据库或处理既有导出，需负责人按测试数据清理流程确认。A 组需同步停止将情境自测成绩持久化至 ArkProgress 本地档案（保留原题和当次反馈）；此项为 12 月 9 日联合验收条件，不属于 D3 改题。

### 2.5 错误与降级

| HTTP | 情况 | 前端行为 |
| --- | --- | --- |
| 400 | UUID 格式非法 | 不记录，检查身份标识 |
| 422 | 必需头/字段缺失、类型错误、版本不支持、额外字段、无效答案 | 修正请求；不自动当作同意 |
| 403 | 客户端直接上报事件（合法载荷）或导出未获授权 | 禁止伪造、禁止绕过 |
| 503 | 导出令牌未配置；联调分支另有数据库不可用等故障响应 | 展示服务不可用，不虚构数据 |
| 网络/超时/CORS | 请求无法确认 | 学习继续；不声称同意/撤回成功；暂停研究采集并重试 |

FastAPI 业务错误通常以 {"detail":"原因"} 返回，参数校验 detail 为错误数组；B 组中间件可能附加请求 ID 等字段。前端依据 HTTP 状态及业务字段处理，不依赖固定中文字符串。

## 3. 四训练模块及数据最小化

四模块事件只能由真实后端训练接口产生；服务器每次写入在事务中重新校验同意和会话关联。完成/退出须匹配已开始的实际会话；重复终态不重复计数。关闭页面不伪造主动退出。没有姓名、学号、手机号、自由对话、作答明细或实际游戏 ID 写入研究事件。
- A 组在各训练 API 请求合并 ...ArkResearch.headers()；未同意返回空头。保留本地练习功能并标明来源，不允许自行发送训练成绩。
- 知识库 GET /api/knowledge/quiz 返回 quiz_id；POST /api/knowledge/quiz/submit 使用 quiz_id 和 answers，服务器核验题集合、选项、有效期、重复题和一次性交卷，计算正确数；旧客户端不带 quiz_id 可练习但不记录完成。DELETE /api/knowledge/quiz/{quiz_id} 为主动退出。
- 剧场、话术对抗、海龟汤只记录真实开始、完成和退出；不推算正确率。真实流程不等于防作弊；正式测试仍需控制频率与环境。

## 4. D 组导出约定与测试数据隔离

GET /api/research/export.csv?dataset_name=development；Authorization: Bearer <服务端授权令牌>。dataset_name 仅 development/formal（默认 formal）；UTF-8 BOM。列 participant_id（研究假名，非访问凭据）、run_id（随机局次号）、module、event_type、date_utc（UTC 日期）、dataset、correct、total、score（兼容，情境自测不再导出）。空值为不适用。按 participant_id + run_id + module + dataset 匹配开始与终态；缺终态独立统计，不能当作主动退出。样本为去重研究假名，不等于自然人人数。
开发测试使用合成身份、临时 SQLite 和 development 标识；不得混入正式数据。未授权导出 403，未配置令牌 503。真实数据库、导出、令牌、访问凭据不进入 Git。本仓库测试样例明确为合成开发记录，不属于研究样本。正式研究启动需文案、授权、保留期限、退出联系渠道、部署与 A/B/D 联合验收。

## 5. 12 月 7 日本地测试结果（真实运行）

环境：macOS 27.0.1 (26A434)，Python 3.12.15，Node v22.18.0；本地 C 分支基于 46f95b3 加本次修改，FastAPI/Uvicorn + Chrome 无头 + 临时数据库。
```sh
cd theater-module/anti-fraud-game
../../.venv/bin/python -m pytest -q
cd ../..
node --test tests/research-client.test.cjs
.venv/bin/python tests/browser_research_smoke.py
.venv/bin/python tests/audit_research_csv.py tests/fixtures/synthetic-research-example.csv
```
- 后端 63 passed（7 个既有依赖/接口弃用警告）；客户端 1 passed。
- Chrome + 实际 Uvicorn：同意/UUID 刷新、四模块完成、真实档案、自测只反馈、服务重启恢复、授权导出、撤回删除及撤回后继续学习全部通过。
- 临时合成开发 CSV 实际 1 个研究假名、4 局、8 条事件；正式 0、重复 0、非法 0、缺开始 0、缺终态 0、多终态 0。
- 测试样例 tests/fixtures/synthetic-research-example.csv 已按新规则重新生成。12 月 6 日旧样例含自测记录，已由新样例替换。
- 本次 C 分支测试不等于最新 ABC 集成或公网验收；12 月 9 日按下节记录实际结果。

## 6. 12 月 9 日联调检查表（待实测，禁止预填通过）

远端核对基准：main=c31d21d，integration/midterm-abc=334adbb（12 月 7 日获取）。B 组 docs/RC1.md 记录临时 Cloudflare 隧道、Pages 最小修复 PR #7 尚未合并、正式研究未开启。当前 main 不含完整 C 组功能；不得把旧 RC1 截图当作本次修改后的验收证据。12 月 7 日 10:51（UTC+8）只读公网探测：旧临时隧道 https://class-accidents-proof-careful.trycloudflare.com/api/health 返回 HTTP 200；正式 Pages https://orionfy.github.io/fanzha-ark/api-config.js 返回 HTTP 404。仅证明探测时健康端点可达、Pages 配置仍缺失，未验证公网 C 组新版接口、CORS 或实际写入。B 组 12 月 8 日应确认最终 HTTPS origin、允许的前端域名、启动方法、部署分支及 development 隔离库。A 组需对齐服务端档案/本地档案来源，并取消自测成绩持久化；D 组只使用授权后的合格研究数据，D3 不改题。

每项保存截图或录屏（遮盖 UUID、令牌、个人信息）；记录实际时间、前后端 commit/tag、API origin、前端 URL、OS/浏览器/Python、dataset、预期与实际 HTTP/界面结果及截图路径。仅使用合成测试身份。

| 编号 | 操作 | 预期 | 12/9 实际与证据 |
| --- | --- | --- | --- |
| C01 | 新身份访问 notice/consent/profile | development、false、空档案 | 待联调 |
| C02 | 未同意运行四模块 | 正常学习，研究事件 0 | 待联调 |
| C03 | 明确同意并刷新/跨页 | true，身份稳定 | 待联调 |
| C04 | 四模块各完成一次 | 各 completed=1，training_count=4 | 待联调 |
| C05 | 知识库交卷、重放、退出 | 正确率正确、无重复终态 | 待联调 |
| C06 | 原 D3 情境自测 | 当次反馈；无本地/服务器成绩持久化，latest_assessment=null | 待联调（A/C） |
| C07 | 重启后端再查询档案 | 已完成记录恢复 | 待联调（B/C） |
| C08 | 撤回并刷新、继续学习 | accepted=false，档案清空，无新研究事件 | 待联调 |
| C09 | 模拟撤回请求断网 | 暂停采集、提示待重试；联网成功后确认删除 | 待联调 |
| C10 | 授权/未授权导出及环境核对 | development 有效，formal 不混入，未授权拒绝 | 待联调（B/C/D） |
| C11 | 无效 UUID/版本/其他 UUID | 400/422 或空档案，无越权数据 | 待联调 |
| C12 | 公网 HTTPS + CORS | 健康检查、请求预检、同意与档案真实调用 | 待联调（A/B/C） |

如公网不通，记录实际错误（DNS/TLS/HTTP/CORS/超时）、请求时间、运行版本和本地复现结果，明确负责人，不将其写成已通过。未通过或尚未验证的项目单列阻塞。

## 7. 跨组通知（可直接转发）

C 组 12 月 7 日已交同意、撤回、个人档案接口说明，明确字段、返回示例及错误处理；本地四模块联测通过，测试记录均 development。情境自测只返回反馈，不再写入服务器研究数据。请 B 组 8 日确认最终 HTTPS API、前端 CORS origin、启动方法和实际部署版本；A 组保留原 D3 题目和反馈，取消自测成绩的本地档案持久化，区分本地练习与服务端研究档案。9 日按 C01–C12 保存截图/录屏并注明版本、环境及实际结果，正式研究采集暂不开启。
