# C组数据接口与验收（V2 · 开发测试）
负责人：万瀚涵。对应《分工.md》V1.4 的 C1–C5。本版本为中期功能验收，不代表正式研究已经获批。

## 1. 启动与部署

使用原 FastAPI 服务。Python 3.12+，从仓库根目录：
```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install fastapi uvicorn httpx pytest
cd theater-module/anti-fraud-game
../../.venv/bin/python -m uvicorn api:app --port 8000
```
另开终端在根目录执行 `python3 -m http.server 5500 --bind 127.0.0.1`，访问 http://127.0.0.1:5500/。
A/B 组部署时统一配置真实 HTTPS API origin，支持 A 组的 window.ArkApiBase 或 window.ARK_API_BASE_URL；未配置公网研究服务时，研究记录不发送。公网不得继续依赖 127.0.0.1。

- ARK_RESEARCH_DB：SQLite 路径；默认 ~/.local/share/fanzha-ark/{development,formal}.sqlite3。数据库必须置于静态目录之外，并使用持久卷、限制权限（数据库文件 0600）。严禁将数据库、导出或令牌提交 Git。
- ARK_RESEARCH_MODE：默认 development；合规审查、正式文案与 A/B/D 联调前不得设置 formal。两环境独立数据库、独立同意状态，不复用开发库。
- ARK_RESEARCH_EXPORT_TOKEN：服务端高强度随机令牌，未配置则禁止导出。仅通过 Authorization 请求头传递，禁止写在网页、URL、Git 或日志中。
- B 组正式部署需使用单个 worker（原游戏会话和知识抽题挑战存内存），配置允许的 CORS origin、HTTPS、必要限流、无敏感信息的日志、数据保留期限与恢复方案。重启恢复的是学习数据，不保证恢复未完成游戏。

## 2. 匿名身份、知情同意与退出

浏览器生成随机 UUID v4，localStorage 持久保存。个人接口使用 X-Anonymous-ID 请求头；它是访问凭据和假名化标识，不是经过身份验证的自然人 ID，不应公开或导出。浏览器清除存储后无法恢复关联。
默认未同意；拒绝不影响教育功能。仅在明确同意后，四个训练 API 请求携带标识；服务器每次写入重新验证同意状态。撤回删除当前环境的参与者、会话关联及全部记录；网络失败时客户端保留暂停标志，刷新与其他标签页也停止发送，待用户重试确认删除。已导出的数据需由研究团队按合规流程处理；汇总数据无法保证追回。最终联系渠道、保留期限、D4 正式文案待负责人确认。

## 3. A/B组接口约定

| 方法 | 路径 | 用途 |
|---|---|---|
| GET | /api/research/notice | 研究说明、版本、环境 |
| GET | /api/research/consent | 当前同意 |
| PUT | /api/research/consent | {"accepted":true,"version":"midterm-v1"}；false 撤回并删除 |
| GET | /api/research/profile | 个人档案实际研究数据 |
| POST | /api/research/assessment | 版本化教育性自查、服务端计分（仅 development 保存） |
| GET | /api/research/export.csv?dataset_name=development | 授权 CSV；默认 formal |
| POST | /api/research/events | 已禁用，返回 403，不可伪造训练记录 |

四模块事件由实际后端 API 产生，而非客户端自行上报。开始时服务器关联当前同意的 UUID 与实际游戏会话；完成/退出必须匹配该参与者及已开始的实际会话。每局仅一个终态，重复事件不累计。游戏 ID 的哈希仅作内部关联，导出使用随机 run_id。知识库 GET /api/knowledge/quiz 增加 quiz_id；POST /api/knowledge/quiz/submit 提交 quiz_id 和 answers，服务器校验抽题集合、重复题、选项范围、有效期及一次性交卷，再计算正确数；旧客户端不带 quiz_id 可练习但不记录完成。DELETE /api/knowledge/quiz/{quiz_id} 标记主动退出；关闭页面不伪造终态。真实流程不等于防机器人作弊，正式测试需控制测试环境及访问频率。

A组在每个训练页 API 封装中合并 `...ArkResearch.headers()` 到请求头（C分支已接入）；不要继续调用旧 observe/start/end 或自行发送得分。A组独立分支的 ArkProgress 为本地练习记录，未同意时仍可展示本地记录（需明确标识本地来源）；已同意时从服务器 profile 展示研究记录，不能把两者相加。

A组现有六题教育性自查（origin/dot/ark-midterm-a, 79302b5 之后的版本）接线示例：保持 A 组现有题目/选项顺序，答案索引 0–2；服务端只存得分，不存作答明细。前端若用户同意，提交：
```js
const answers = questions.map((_, i) => Number(data.get('q' + i)));
const result = await ArkResearch.assessment(answers, crypto.randomUUID());
const profile = await ArkResearch.profile();
```
服务器仅支持 instrument=ark-self-check-v1（答案键与 A 组当前六题一致），返回 correct、total、score（0–100）、recorded。正式环境默认不保存该自查结果，等待 D3 依据/授权及 A 组最终版本，不将教育性自查误称人格诊断。

profile.training_count 为四个训练模块完成次数总和，不含自查；modules 含 started/completed/aborted、correct/total/accuracy；accuracy 是知识自测正确题数之和/总题数之和，无客观题记录为 null；latest_assessment 为最新自查 score/occurred_at，未记录则 null。学习进度可按有完成记录的模块数/4 展示。

## 4. D组 CSV 与质量说明

UTF-8 BOM。字段 participant_id（研究假名，非访问凭据）、run_id（研究局次号，非游戏 ID）、module、event_type、date_utc（UTC 日期粒度）、dataset、correct、total、score。缺失值表示不适用/未记录。按 participant_id + run_id + module + dataset 去重配对开始和终态；终态缺失单列，不能一律视作主动退出或完成；知识自测使用 correct/total，其他模块不伪造正确率。样本数是去重研究假名数，不可直接宣称自然人人数。正式/开发数据不能混合。
导出需团队授权。拒绝请求 403、未配置令牌 503。真实 CSV 不提交仓库；测试示例仅使用临时合成数据。

## 5. 验收命令

```sh
cd theater-module/anti-fraud-game
../../.venv/bin/python -m pytest -q
cd ../..
node --test tests/research-client.test.cjs
.venv/bin/python -m pip install playwright
.venv/bin/python tests/browser_research_smoke.py
```
浏览器测试使用本机 Chrome 无头模式、临时数据库、临时本地服务与合成数据；需要 Chrome 或环境变量 PLAYWRIGHT_CHROMIUM_EXECUTABLE。部署、A 分支最终合并、D3/D4 文案与正式采集须团队共同验收。

### 2026-12-06 本地验收结果
- Python 后端回归：62 项全部通过（原有模块及 C 组真实 API 流程）。
- Node 客户端回归：1 项通过（刷新 UUID、撤回失败后跨页面暂停、同意后才发送标识）。
- Chrome 无头 + Uvicorn：四模块 API 封装完整执行、个人档案、教育自查、实际服务进程重启、授权导出及撤回后继续学习全部通过。
- 初次浏览器测试发现折叠隐私面板定位问题及 CDN 失败时遮罩拦截隐私入口；已修复并复测通过。
- 测试导出样例：tests/fixtures/synthetic-research-example.csv（由隔离测试实际产生，全部 development，1 个合成参与者、5 局、10 条事件，非真实用户研究记录）。
- 质量检查：` .venv/bin/python tests/audit_research_csv.py tests/fixtures/synthetic-research-example.csv`；无重复、非法、缺少开始、缺少终态或多个终态，正式数据 0 条。正式研究 CSV 需另行授权、不得入库。
