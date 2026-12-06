# 《反诈方舟》B2/B3/B4 测试报告（B 组）

- 文档版本：v1.2，2026-12-06（v1.0 第一轮 B2/B3/B4；v1.1 追加第二轮联合验收测试，见第 13 节；v1.2 追加第三轮复跑测试与真实隧道失效恢复记录，见第 14 节）
- 测试对象：`theater-module/anti-fraud-game/`（FastAPI 后端，四模块接口）与四个前端模块页面
- 测试范围：**B2 四大模块联调**、**B3 稳定性测试**、**B4 部署安全**（含 B1 公网 HTTPS 验收与浏览器 UI 验收）；**第二轮：服务稳定性、API 统一与跨组联合验收**（第 13 节）；**第三轮：联合验收复跑与真实隧道失效恢复**（第 14 节）
- 证据目录：`docs/evidence/`（第一/二轮脚本输出归档）、`docs/evidence/round3/`（第三轮）、`docs/screenshots/`（真实浏览器截图）、`docs/audit/ui_e2e_report.md`（第一轮浏览器验收详细报告）
- 相关文档：[B_GROUP_ACCEPTANCE.md](B_GROUP_ACCEPTANCE.md)、[DEPLOYMENT.md](DEPLOYMENT.md)、[API_REFERENCE.md](API_REFERENCE.md)、第二轮新增 [B_GROUP_DEPLOYMENT.md](B_GROUP_DEPLOYMENT.md)、[API_INTEGRATION.md](API_INTEGRATION.md)、[KNOWLEDGE_DATA_INTEGRATION.md](KNOWLEDGE_DATA_INTEGRATION.md)、第三轮新增 [JOINT_ACCEPTANCE.md](JOINT_ACCEPTANCE.md)、[MIDTERM_HANDOVER.md](MIDTERM_HANDOVER.md)

> 本报告只记录**实际执行过**的测试与真实结果；截图与原始请求/响应片段均可按第 2 节/第 14 节命令复跑。所有测试均未修改业务数据，创建的临时会话已通过 `DELETE` 清理（TTL 兜底）。**第三轮起须严格区分本地测试、集成分支测试、公网测试与合成数据测试，不得把本地结果写成公网验收（见 §14.11）。**

---

## 1. 测试环境

| 项目 | 实际值 |
| --- | --- |
| 测试日期 | 2026-12-06（本机时间，UTC+8） |
| 操作系统 | Windows（`platform win32`） |
| Python | 3.10.11（`theater-module/anti-fraud-game/.venv`） |
| 运行依赖 | fastapi 0.162.5、uvicorn 0.54.0、pydantic 2.14.4、starlette 1.7.0、httpx 0.29.0 |
| 测试依赖 | pytest 9.2.0、anyio 4.16.0、playwright（本机 Chrome） |
| 后端实例（本机） | `http://127.0.0.1:8000`，`APP_ENV=production`（`/api/health` 返回 `env=production`） |
| 后端实例（公网） | <https://decide-representative-sussex-finding.trycloudflare.com>（Cloudflare 快速隧道，TLS 1.3；2026-12-06 约 21:50 重建）；**旧地址 <https://searches-alleged-stay-zshops.trycloudflare.com> 已于第三轮失效**，第一/二轮证据保留旧地址为历史记录 |
| 前端静态服务 | `http://127.0.0.1:5500`（`python -m http.server 5500`） |
| 浏览器 | 本机 Chrome（Playwright `channel="chrome"`，headless，viewport 1280×900） |
| 数据库/外部服务 | 无（后端纯内存会话，无持久化依赖） |

---

## 2. 测试脚本与执行命令

所有测试脚本位于 `scripts/`，默认输出到 `runtime/`（本地运行产物，已被 `.gitignore` 忽略）；本报告引用的归档副本位于 `docs/evidence/`。

| 脚本 | 覆盖任务 | 作用 | 执行命令（在仓库根目录可复现） |
| --- | --- | --- | --- |
| `scripts/e2e_full_flow.py` | B2 | 四模块真实 HTTP 全流程联调（78 项断言，白盒校验业务结果） | `cd theater-module\anti-fraud-game` 后 `.\.venv\Scripts\python.exe ..\..\scripts\e2e_full_flow.py`（公网加 `--base-url https://...`） |
| `scripts/stability_check.py` | B3 | 稳定性测试（自建 8100–8103 独立 uvicorn 子进程，28 项） | `.\.venv\Scripts\python.exe ..\..\scripts\stability_check.py` |
| `scripts/verify_public.py` | B1/B4 | 公网 HTTPS/TLS/生产模式/CORS 验收（14 项） | `.\.venv\Scripts\python.exe ..\..\scripts\verify_public.py --base-url https://<公网地址>` |
| `scripts/ui_e2e_playwright.py` | B2/B4 | 真实浏览器 UI 端到端验收（四模块 + 截图） | 见第 6 节命令 |
| `pytest` 套件 | 回归 | 后台单元/API 回归（第一轮 76 项；第二轮起含 C 组用例共 80 项） | `.\.venv\Scripts\python.exe -m pytest -q` |
| `scripts/run_round3_acceptance.ps1` | 第三轮 | 一键复跑 7 步验收（pytest/前端单测/知识库/联合 UI 本地/公网 HTTPS/公网 E2E/公网联合 UI），证据写入 `docs/evidence/round3/` | `pwsh -NoProfile -ExecutionPolicy Bypass -File scripts/run_round3_acceptance.ps1` |

联调脚本特点：不做 mock、不直接调用内部函数；通过真实 HTTP 驱动，并可只读导入 `knowledge.data.QUIZ_BANK`、`soup.puzzles.PUZZLES` 作为白盒标准答案核对判分与线索命中；每局结束清理并复查 404。

---

## 3. 结果总览

> 下表为第一轮 B2/B3/B4 结果；第二轮测试汇总见第 13 节，**第三轮复跑结果见第 14 节**（公网证据基于重建后的新隧道地址）。

| 测试项 | 任务归属 | 检查项 | 通过 | 失败 | 证据 |
| --- | --- | --- | --- | --- | --- |
| 四模块端到端联调（本机） | B2 | 78 | **78** | 0 | [`evidence/e2e_local.md`](evidence/e2e_local.md) |
| 四模块端到端联调（公网 HTTPS） | B2 | 78 | **78** | 0 | [`evidence/e2e_public.md`](evidence/e2e_public.md) |
| 公网 HTTPS 部署验收 | B1/B4 | 14 | **14** | 0 | [`evidence/public_https_verification.md`](evidence/public_https_verification.md) |
| 稳定性测试 | B3 | 28 | **28** | 0 | [`evidence/stability.md`](evidence/stability.md) |
| 安全加固回归测试 | B4 | 11 | **11** | 0 | [`evidence/pytest_output.txt`](evidence/pytest_output.txt) |
| 密钥/凭证扫描 | B4 | 工作区 87 文件 + 54 提交 | **0 命中** | — | `docs/audit/security_findings.md` §1 |
| 浏览器 UI 验收（四模块 + 附加首页） | B2/B4 | 4 模块 48 步断言 + 首页 2 步 | **四模块 4/4、首页 2/2 通过** | 0 | [`docs/audit/ui_e2e_report.md`](../docs/audit/ui_e2e_report.md)、`docs/screenshots/` |
| 线上 GitHub Pages 默认配置验收 | B1 | 25 | **25** | 0 | [`evidence/pages_live_verification.md`](evidence/pages_live_verification.md) |
| 剧场节点图审计 | B2 | 9 场景 / 450 节点 | **9/9 真实通关，不可达节点 0** | 0 | `docs/audit/theater_graph.md` |
| 全量 pytest 回归 | 回归 | 76 | **76** | 0 | [`evidence/pytest_output.txt`](evidence/pytest_output.txt) |

---

## 4. B2 四大模块联调记录

### 4.1 执行概况

| 项目 | 本机联调 | 公网联调 |
| --- | --- | --- |
| 执行时间 | 2026-12-06T12:13:40+08:00 | 2026-12-06T12:16:58+08:00 |
| 目标后端 | `http://127.0.0.1:8000`（production） | `https://searches-alleged-stay-zshops.trycloudflare.com` |
| 检查项 / 通过 / 失败 | 78 / 78 / 0 | 78 / 78 / 0 |
| 总耗时 | 24.7 秒 | 197.6 秒（公网 RTT 更大） |
| 分模块 | 剧场 24、实战营 19、海龟汤 14、知识库 13、通用/部署 8 | 同左 |

每次执行都会创建真实会话并在结束后 `DELETE`，复查清理后返回 404；跨公网执行同样全部通过，说明协议、CORS、HTTPS 链路均正常。

### 4.2 闯关剧场（24/24）

| 检查类别 | 检查项 | 真实结果 |
| --- | --- | --- |
| 列表 | 场景列表加载；字段完整 | 期望 9 实际 9；字段齐全 |
| 完整通关 | 场景 1、2、3、4、5、6、7、8、9 各完整通关一次 | 9/9 通过：如场景 1 步数 14 / 到达节点 17「理赔诈骗结局：小额被骗」；场景 2 步数 28 / 到达节点 65「身败名裂」；场景 5 步数 29 / 到达节点 63；场景 8 步数 9 / 到达节点 `5_end`「识破换脸」；场景 9 步数 5 / 到达节点 `11_end`「体面退坑」 |
| 清理 | 每个场景结束后会话已清理 | 9/9 均返回 404 `{"detail":"游戏不存在"}` |
| 异常分支 | 非法推进/非法选项/不存在游戏/报警分支 | 非法推进 400、非法选项 400、不存在游戏 404、报警分支 200 且 `node_id=police_alert` |
| 节点图审计（独立） | 9 场景 450 节点可达性 | 不可达节点 0；88 个 ending 节点全部可达（对应 44 条被引用结局数据）；9 场景真实 HTTP 通关 9/9（`docs/audit/theater_graph.md` §4.2） |

**关键请求/响应证据**（完整片段见 [`evidence/e2e_local.md`](evidence/e2e_local.md) 第 47–132 行）：

```text
[PASS] 场景 1「理赔诈骗」完整通关
  请求: POST /api/game/start body={"name": "验收员", "gender": "1", "identity": "2", "scenario_id": "1"} → 推进至节点 17
  耗时: 16.3 ms
  响应: {"game_id":"7b191638-...","steps":14,"path_sample":["0","0-1","choice:1",...],
         "ending":{"title":"理赔诈骗结局：小额被骗","category":"bad","achievement":"贪小便宜吃大亏"}}
[PASS] 场景 1 结束后会话已清理
  请求: GET /api/game/7b191638-ccc8-4679-b3e6-a2386eb550db/node
  响应: "{\"detail\":\"游戏不存在\"}"
```

### 4.3 话术实战营（19/19）

| 检查类别 | 检查项 | 真实结果 |
| --- | --- | --- |
| 列表 | 剧本列表加载/字段完整 | 期望 5 实际 5；`rounds=7×5` |
| 完整对战 | 剧本 1–5 各完整对战（7 轮回复） | 5/5 通过：回合 `[1,2,3,4,5,6,7,7]`，结果 `win_expose`、评级 A「识诈达人」、成就"防线无损" |
| 清理 | 每个剧本结束后会话已清理 | 5/5 返回 404 `{"detail":"对战不存在"}` |
| 分支 | 报警制胜 `win_alarm` | 评级 S「反诈卫士」25 分 |
| 分支 | 敏感信息泄露检测 | `intent=comply`、`hp_delta=-40`、`scanner` 命中"身份冒充"+"信息泄露"（high） |
| 分支 | 主动中止 `give_up` | 评级 C「止损意识」 |
| 异常 | 非法剧本 id / 空回复 / 超长回复 / 不存在对战 | 400 / 422 / 422（响应长度 163 字节，不回显输入）/ 404 |

**关键请求/响应证据**（完整片段见 [`evidence/e2e_local.md`](evidence/e2e_local.md) 第 158–215 行）：

```text
[PASS] 剧本 1「刷单返利话术」完整对战
  请求: POST /api/battle/start body={"scenario_id": "1", "player_name": "验收员"} + 7 次 reply
  响应: {"battle_id":"12f3665c-...","rounds_seen":[1,2,3,4,5,6,7,7],
         "result":{"type":"win_expose","title":"火眼金睛·识局脱身","rating":"A","rating_label":"识诈达人","score":7,
                   "summary":["全程零顺从，骗子始终找不到收割机会。",...],"lessons":[...],"achievement":"防线无损"}}
[PASS] 超长回复返回 422 且不回显输入
  响应: "{\"detail\":[{\"loc\":[\"body\",\"text\"],\"msg\":\"String should have at most 500 characters\",\"type\":\"string_too_long\"}],\"request_id\":\"...\"}"
```

### 4.4 反诈海龟汤（14/14）

| 检查类别 | 检查项 | 真实结果 |
| --- | --- | --- |
| 列表 | 谜题列表加载/字段完整 | 期望 6 实际 6；每题 `total_clues=10` |
| 开始 | 汤面/线索进度初始化 | `total_clues=10`、`surface_lines=5`、`revealed_count=0` |
| 提问 | 命中线索 / 无关 / 重复 | 4 个命中问题依次点亮 c1–c4；无关返回 `irrelevant`；重复返回 `repeat` |
| 提示 | 3 条提示计数递增 / 用尽后行为 | `remaining=[2,1,0]`；第 4 次返回 `exhausted=true` 且不报错 |
| 揭晓 | 汤底 + 最终评级 | C「见习警员」33 分、揭示 4/10 |
| 收尾 | 揭晓后提问 / 退出清理 / 清理后再请求 | 400 / 200 / 404 |
| 异常 | 非法谜题 id / 空提问 | 400 / 422 |

**关键请求/响应证据**（完整片段见 [`evidence/e2e_local.md`](evidence/e2e_local.md) 第 236–280 行）：

```text
[PASS] 揭晓汤底 + 最终评级
  请求: POST /api/soup/f85f7c6a-.../reveal
  响应: {"session_id":"f85f7c6a-...","puzzle_id":"1","puzzle_name":"消失的退款",
         "revealed_count":4,"total_clues":10,"ask_count":6,"hints_used":3,"is_over":true,
         "result":{"rating":"C","rating_label":"见习警员","score":33,"revealed_count":4,"total_clues":10,
                   "missed_clues":[...],"lessons":[...]}}
[PASS] 揭晓后提问被拒绝（400）
  响应: "{\"detail\":\"本局已揭晓汤底，请重新开始\"}"
```

### 4.5 反诈知识库（13/13）

| 检查类别 | 检查项 | 真实结果 |
| --- | --- | --- |
| 列表 | 知识库列表加载/字段完整（含前端搜索用 `summary`） | 期望 10 实际 10；`summary` 已返回（B 组修复原缺失） |
| 详情 | 诈骗类型详情完整 / 不存在主题 | tactics=6、signals=5 等齐全；不存在 → 404 |
| 抽题 | 抽 5 道不泄露答案 / 抽 10 道不重复 / 按主题抽题 | 5 题字段合法且无答案字段；10 题去重后 10；按主题 3 题 |
| 判分 | 全对 100 分 / 全错 0 分 / 3 对 1 错 1 未答 | 100「反诈专家」/ 0「防诈新兵」/ 60「初窥门径」 |
| 异常 | 未知题目 / 非法题量 / 超长答题列表 | 400 / 422（`count>20`）/ 422（100 条） |

**关键请求/响应证据**（完整片段见 [`evidence/e2e_local.md`](evidence/e2e_local.md) 第 300–341 行）：

```text
[PASS] 答案提交与判分（全对 100 分）
  响应: {"total":5,"correct_count":5,"accuracy":100,"rating":"反诈专家","review":[...]}
[PASS] 混合作答与未作答判分
  响应: {"total":5,"correct_count":3,"accuracy":60,"rating":"初窥门径","review":[...]}
[PASS] 超长答题列表被限制（422）
  响应: "{\"detail\":[{\"loc\":[\"body\",\"answers\"],\"msg\":\"List should have at most 20 items after validation, not 100\",\"type\":\"too_long\"}],\"request_id\":\"...\"}"
```

### 4.6 通用/部署（8/8）

| 检查项 | 真实结果 |
| --- | --- |
| 健康检查 `/api/health` | 200，`env=production`，sessions 计数正常 |
| CORS 预检放行 GitHub Pages | 200，`ACAO=https://orionfy.github.io` |
| CORS 拒绝未知来源 | 响应不含 `ACAO` |
| 未知路由 | 404 且为 JSON |
| 非法 JSON 请求体 | 422（非 500） |
| 非法 Unicode 代理项 | 422（非 500） |
| 超大请求体 | 413 |
| 响应带 `X-Request-ID` | 36 位 UUID |

### 4.7 B2 结论

四模块在**本机与公网 HTTPS** 两种环境下各 78/78 全部通过：核心流程从开始到结局/结算完整跑通，业务结果（结局、评级、评分、判分）正确，异常分支与清理行为符合预期。公网联调 197.6 秒完成，说明隧道链路稳定、CORS 配置正确。B2 无阻塞缺陷遗留。

---

## 5. B1/B4 公网部署验收（14/14）

执行脚本：`scripts/verify_public.py --base-url https://searches-alleged-stay-zshops.trycloudflare.com`；时间 2026-12-06T12:11:41+08:00；结果 **14/14 通过**。完整记录：[`evidence/public_https_verification.md`](evidence/public_https_verification.md)。

| # | 检查项 | 结果 | 证据 |
| --- | --- | --- | --- |
| 1 | TLS 证书握手成功（开启证书校验） | ✅ | TLSv1.3 / TLS_AES_256_GCM_SHA384 / CN=trycloudflare.com / 签发者 WE1 / 至 2027-03-03 |
| 2 | HTTPS 健康检查 200 | ✅ | `{"status":"ok","service":"fanzha-ark-api","version":"1.0.0","env":"production",...}` |
| 3 | 生产模式运行 | ✅ | `env=production` |
| 4 | `/api/scenarios` 返回 9 条 | ✅ | 200，条数=9 |
| 5 | `/api/battle/scenarios` 返回 5 条 | ✅ | 200，条数=5 |
| 6 | `/api/soup/puzzles` 返回 6 条 | ✅ | 200，条数=6 |
| 7 | `/api/knowledge/topics` 返回 10 条 | ✅ | 200，条数=10 |
| 8 | 生产模式关闭 `/docs` | ✅ | 404 |
| 9 | 生产模式关闭 `/redoc` | ✅ | 404 |
| 10 | 生产模式关闭 `/openapi.json` | ✅ | 404 |
| 11 | 生产模式关闭 `/api/games` | ✅ | 404 |
| 12 | CORS 放行 GitHub Pages 来源 | ✅ | `ACAO=https://orionfy.github.io` |
| 13 | CORS 拒绝未知来源 | ✅ | `ACAO=None` |
| 14 | HTTP 自动跳转 HTTPS | ✅ | 301 → `https://.../api/health` |

补充只读复核（2026-12-06 12:19，编写文档期间）：公网 `/api/health` 仍为 200、`env=production`；`/docs`、`/redoc`、`/openapi.json`、`/api/games` 仍为 404。

---

## 6. 浏览器 UI 验收

详细报告：[`docs/audit/ui_e2e_report.md`](../docs/audit/ui_e2e_report.md)；脚本：`scripts/ui_e2e_playwright.py`（本机 Chrome，headless，1280×900，真实 DOM 点击，不直接调用 API）。

执行命令：

```powershell
cd fanzha-ark
$env:PYTHONIOENCODING="utf-8"
.\theater-module\anti-fraud-game\.venv\Scripts\python.exe scripts\ui_e2e_playwright.py `
    --base-url http://127.0.0.1:5500 `
    --api-base https://searches-alleged-stay-zshops.trycloudflare.com `
    --screenshots docs/screenshots `
    --report docs/audit/ui_e2e_report.md
```

### 6.1 四模块结果

| 模块 | 结论 | 断言 | 耗时 | 截图 |
| --- | --- | --- | --- | --- |
| 闯关剧场 | 通过 | 10/10 步断言 | 73.0 s | [`screenshots/theater.png`](screenshots/theater.png) |
| 话术实战营 | 通过 | 14/14 步断言 | 16.0 s | [`screenshots/battle.png`](screenshots/battle.png) |
| 反诈海龟汤 | 通过 | 9/9 步断言 | 10.3 s | [`screenshots/soup.png`](screenshots/soup.png) |
| 反诈知识库 | 通过 | 15/15 步断言 | 10.7 s | [`screenshots/knowledge.png`](screenshots/knowledge.png) |
| 首页（附加项） | 通过 | 2/2 步断言（静态页渲染，无 API 依赖） | — | [`screenshots/landing.png`](screenshots/landing.png) |

**总体结论：四模块 4/4 通过；附加首页 2/2 通过；失败 0。** 截图与断言的逐条明细以 `docs/audit/ui_e2e_report.md` 最新版为准（浏览器测试员已统一截图尺寸并修订首页条目）。

### 6.2 公网 API 域名核验（B1 关键项）

在真实浏览器中监听 `page.on("request")`，统计所有 `/api/` 请求：

| 模块 | `/api/` 请求数 | 实际请求域名 | 是否发往 127.0.0.1:8000 |
| --- | --- | --- | --- |
| 闯关剧场 | 16 | searches-alleged-stay-zshops.trycloudflare.com | 否 |
| 话术实战营 | 9 | 同上 | 否 |
| 反诈海龟汤 | 6 | 同上 | 否 |
| 反诈知识库 | 4 | 同上 | 否 |
| **合计** | **35** | 全部公网域名 | **0 个发往本机** |

前端 API base 来源均为 `source=query`（页面 URL 带 `?api=<公网地址>`）；页面通过根目录 `api-config.js` 解析该地址，证明 `api-config.js` 机制在真实浏览器中生效。

### 6.3 浏览器控制台与网络异常

- 四模块均无 API 相关 console 错误、无未捕获 JS 异常（pageerror）、无 HTTP≥400 的 `/api/` 请求、无 API 请求失败。
- 剧场与实战营各有 1 条非 API 静态资源加载失败（Unsplash 封面图 `requestfailed`），不影响业务流程与断言；属外部图片 CDN 波动。
- 首页为纯静态落地页，不调用后端 API，浏览器渲染正常；`api-config.js` 仅由四个游戏模块页面加载，这是设计上的预期行为（首页无 API 依赖）。

### 6.4 截图

![闯关剧场结局页](screenshots/theater.png)

![话术实战营结算页](screenshots/battle.png)

![反诈海龟汤汤底揭晓页](screenshots/soup.png)

![反诈知识库自测结果页](screenshots/knowledge.png)

附加：首页为纯静态聚合落地页，无 API 依赖，渲染正常（2/2 步断言通过）：[`screenshots/landing.png`](screenshots/landing.png)。

### 6.5 说明与限制

- 为缩短验收时间，闯关剧场在运行时把打字机速度调整为 1ms/字（默认 30ms/字）、自动推进等待 50ms（默认 800ms）；battle/knowledge context 使用 `prefers-reduced-motion: reduce`。**未修改任何前端源码**，流程仍由真实 DOM 点击与真实后端 API 完成。
- 截图由 Chromium 真实渲染生成，脚本会校验 PNG 头与宽度，避免空白图被当证据。
- 四模块验收后演示实例会短暂残留内存会话（前端结算/返回首页不主动 DELETE，见 `docs/audit/frontend_protocol.md` P3-7），由 30 分钟 TTL 自动回收；不影响验收结论，重启后端可立即清空。

### 6.6 线上 GitHub Pages 默认配置验收（25/25，B1 收口）

6.1–6.5 用 `?api=<公网地址>` 显式指定后端；本节验证**线上站点默认配置**（答辩同学直接打开线上网址、不附加任何参数）即可连上公网后端。

- 线上站点：`https://orionfy.github.io/fanzha-ark/`（`main` 分支 GitHub Pages）；验收时 `main` 曾包含新前端版本，为遵循 PR 评审流程随后回退到基线，**PR #6 合并后线上自动恢复最新版本**；本节证据为当时的真实运行结果。
- 脚本：`scripts/verify_pages_live.py`（Playwright + 本机 Chrome，真实浏览器）
- 执行命令：

```powershell
cd fanzha-ark
$env:PYTHONIOENCODING="utf-8"
.\theater-module\anti-fraud-game\.venv\Scripts\python.exe scripts\verify_pages_live.py `
    --output docs/evidence/pages_live_verification.md `
    --output-json docs/evidence/pages_live_verification.json
```

真实结果（2026-12-06 12:30，线上 `api-config.js` 读取到的默认后端即当前公网隧道地址）：

| 检查项（每模块 5 项） | 闯关剧场 | 话术实战营 | 反诈海龟汤 | 反诈知识库 |
| --- | --- | --- | --- | --- |
| API base 为公网默认地址（`source=deployed`，非 `?api=`） | 通过 | 通过 | 通过 | 通过 |
| 列表数据来自公网后端 | 9/9 场景 | 5/5 剧本 | 6/6 谜题 | 10/10 主题 |
| `/api/` 请求全部发往公网域名且无失败 | 通过 | 通过 | 通过 | 通过 |
| 无未捕获 JS 报错 | 通过 | 通过 | 通过 | 通过 |
| 无非 favicon 静态资源 4xx | 通过 | 通过 | 通过 | 通过 |

- **合计 25/25 通过，0 失败**；证据 [`evidence/pages_live_verification.md`](evidence/pages_live_verification.md)、`evidence/pages_live_verification.json`；
- 每模块线上页面截图：`docs/screenshots/pages_live_{theater,battle,soup,knowledge}.png`；
- 已知轻微问题：线上站点未提供 `favicon.ico`，浏览器控制台会有一条 favicon 404（不影响页面与 API），属 A 组前端资源项，记录在本文第 11 节。

---

## 7. B3 稳定性测试明细（28/28）

执行时间 2026-12-06T12:13:07+08:00，28 项通过、0 失败、34.1 秒。测试方式：脚本**自建独立 uvicorn 子进程**（8100–8103 端口，`APP_ENV=production`），不依赖演示实例 8000。证据：[`evidence/stability.md`](evidence/stability.md)。

### 7.1 启动 / 并发 / 非法请求 / 隔离 / 重启（17 项）

| # | 检查项 | 结果 | 实测证据 |
| --- | --- | --- | --- |
| 1 | 后端冷启动成功（`/api/health` 200） | ✅ | 启动耗时 1355 ms |
| 2 | 并发重复请求 120 次全部 200 | ✅ | 200 数量 120/120，状态码分布 `[200]` |
| 3 | 非法请求全部得到 4xx（无 5xx/无崩溃） | ✅ | 坏 JSON=422、缺字段=422、非法场景=400、非法 Unicode=422、超长回复=422、超大 body=413、不存在路由=404、错误方法=405、不存在会话=404 |
| 4 | 非法请求后服务仍健康 | ✅ | health=200 |
| 5 | 剧场 3 局并行状态隔离 | ✅ | `1e765e76:1:0-1`、`52a71455:2:1`、`464c4f71:3:1` |
| 6 | 结束一局不影响其它局 | ✅ | 其余两局状态码 `[200, 200]` |
| 7 | 实战营 2 局并行状态隔离 | ✅ | `rounds=[2, 2]`、`scenarios=['1','2']` |
| 8 | 海龟汤 2 局并行状态隔离 | ✅ | `puzzles=['1','2']`、`ask_counts=[1,1]` |
| 9 | 同一局 8 个并发选择：无 5xx、状态可读 | ✅ | 状态码 `[200,400,400,400,400,400,400,400]`，当前节点 `0-2` |
| 10 | 后端停止后端口释放 | ✅ | 8100 已无监听 |
| 11 | 后端不可用时请求得到明确连接失败（预期） | ✅ | 连接被拒绝，符合预期 |
| 12 | 服务重启后恢复（`/api/health` 200） | ✅ | 重启耗时 1303 ms |
| 13 | 重启后内存会话已清空（预期行为） | ✅ | `sessions={'theater':0,'battle':0,'soup':0}` |
| 14 | 重启后旧会话返回 404（前端提示重开，不串台） | ✅ | 旧剧场=404、旧对战=404 |
| 15 | 重启后新开局正常 | ✅ | `node=0` |
| 16 | 服务端日志不含玩家姓名与自由文本 | ✅ | 姓名泄露=False、自由文本泄露=False（日志仅记录方法/路径/状态码） |
| 17 | 日志记录请求路径与状态码（可排障） | ✅ | access log 正常 |

### 7.2 会话 TTL 清理（4 项）

| # | 检查项 | 结果 | 实测证据 |
| --- | --- | --- | --- |
| 18 | 创建 3 类会话后计数正确 | ✅ | `sessions={'theater':1,'battle':1,'soup':1}` |
| 19 | 活跃会话在 TTL 内不被回收 | ✅ | 计数保持 `{1,1,1}` |
| 20 | 闲置超过 TTL 后会话被后台任务回收 | ✅ | 计数变为 `{0,0,0}` |
| 21 | 被回收会话的后续请求返回 404 | ✅ | 状态码 `[404,404,404]` |

### 7.3 限流（5 项）

| # | 检查项 | 结果 | 实测证据 |
| --- | --- | --- | --- |
| 22 | 超过突发额度返回 429 | ✅ | 状态码序列 `[200,200,200,429,429,429,429,429]` |
| 23 | 429 响应带 `Retry-After` | ✅ | `status=429 Retry-After=10` |
| 24 | 健康检查不受限流影响 | ✅ | `status=200` |
| 25 | 创建会话入口单独限流 | ✅ | 建局状态码 `[200,200,200,429]` |
| 26 | 等待后限流自动恢复 | ✅ | `status=200` |

### 7.4 容量闸门（2 项）

| # | 检查项 | 结果 | 实测证据 |
| --- | --- | --- | --- |
| 27 | 达到会话上限后建局返回 503（内存保护） | ✅ | 503 `{"detail":"在线训练人数较多，服务器繁忙，请稍后再试"}` |
| 28 | 释放会话后可继续建局 | ✅ | `status=200` |

**旁证**：`docs/audit/theater_graph.md` 的 9 场景真实通关审计共发起 116 次 HTTP 调用，因限流收到 429 后按 `Retry-After` 退避完成，未出现 5xx，证明限流在真实使用中生效且不破坏业务（审计员未参与重启/改配置）。

### 7.5 B3 结论

启动、重启、故障恢复、并发、隔离、TTL、限流、容量、日志隐私 28 项全部通过；冷启动 1355ms、重启 1303ms，服务不可用时前端能得到明确连接失败并在恢复后自动回到 200。**B3 达标**，启动与恢复操作说明见 [DEPLOYMENT.md](DEPLOYMENT.md)。

---

## 8. B4 安全检查明细

### 8.1 安全加固回归测试（11/11）

执行：`cd theater-module/anti-fraud-game` 后 `.\.venv\Scripts\python.exe -m pytest tests/test_security_hardening.py -q`（全量输出见 [`evidence/pytest_output.txt`](evidence/pytest_output.txt)）。

| # | 测试用例 | 断言要点 | 结果 |
| --- | --- | --- | --- |
| 1 | `test_health_returns_ok_and_version` | `/api/health` 200，`status=ok`、`service=fanzha-ark-api`、sessions 为 dict | ✅ |
| 2 | `test_security_headers_and_request_id_present` | `nosniff`、`DENY`、`no-store`、`X-Request-ID` 长度 36 | ✅ |
| 3 | `test_cors_allows_project_site_origin` | `Origin: https://orionfy.github.io` → `ACAO` 同值 | ✅ |
| 4 | `test_cors_rejects_unknown_origin` | 未知来源响应不含 `ACAO` | ✅ |
| 5 | `test_cors_preflight_allows_localhost_dev_port` | 本机 5500 预检 200/204 且 `ACAO` 正确 | ✅ |
| 6 | `test_oversized_body_rejected_with_413` | 70KB body → 413 | ✅ |
| 7 | `test_validation_error_does_not_echo_input_or_internal_fields` | 501 字回复 → 422，响应不含原文、`input`、`ctx` | ✅ |
| 8 | `test_lone_surrogate_text_is_rejected_instead_of_500` | `\ud800` 姓名 → 422（原为 500） | ✅ |
| 9 | `test_knowledge_answers_list_has_upper_bound` | 100 条答案 → 422 | ✅ |
| 10 | `test_invalid_json_body_returns_422_not_500` | 坏 JSON → 422 | ✅ |
| 11 | `test_debug_games_endpoint_enabled_in_development` | development 下 `/api/games` 可用（生产关闭由公网验收覆盖） | ✅ |

### 8.2 B4 四项要求对照

| B4 要求 | 实测证据 | 结论 |
| --- | --- | --- |
| **密钥不入库** | 工作区 87 个文本文件 + 全部 54 个提交 diff 扫描 0 命中；无 `.env`/私钥/云凭证/token；remote URL 无内嵌口令；`.env` 已被 `.gitignore` 忽略，`.env.example` 仅占位值（`docs/audit/security_findings.md` §1） | ✅ |
| **输入校验** | 422 不回显输入；玩家自由文本入口（剧场姓名/选项、实战营昵称/回复、海龟汤提问）拒绝非法 Unicode 代理项；回复 ≤500 字、提问 ≤200 字、昵称 ≤10 字、答题列表 ≤20 条、`qid` ≤64、抽题 `count` 1–20（第 8.1 节 + 源码） | ✅ |
| **请求限制** | 64KB body → 413；普通 600/min、建局 30/min → 429 + `Retry-After`；会话 2000 上限 → 503；`/api/health` 豁免（7.3/7.4 节） | ✅ |
| **错误响应与日志** | 400/404/405/413/422/429/500/503 统一 JSON；500 不含堆栈（含 `request_id`）；日志不记录姓名/自由文本/请求体（第 7.1 节 #16、#17 + 8.1 节） | ✅ |

### 8.3 公网部署安全（生产收敛）

- `env=production`；`/docs`、`/redoc`、`/openapi.json`、`/api/games` 公网均 404（第 5 节 #8–#11）。
- CORS 白名单：仅放行 GitHub Pages 与本机开发端口，未知来源不可读（第 5 节 #12–#13、8.1 节 #3–#5）。
- TLS 1.3 证书校验通过（第 5 节 #1）。

### 8.4 已知安全边界（非本次可关闭）

| 项 | 说明 | 判定 |
| --- | --- | --- |
| 会话无鉴权/无所有权校验（IDOR） | 匿名玩法设计；会话 ID 为 uuid4 不可枚举；production 已关闭 `/api/games`；对局仅含昵称与进度 | 当前阶段**可接受风险**，边界见 [B_GROUP_ACCEPTANCE.md](B_GROUP_ACCEPTANCE.md) 5.3/7.2 |
| 输入校验未穷尽所有字段 | 玩家自由文本入口已统一校验；知识库 `qid` 等字段仅限长，异常路径理论残留 | 低风险，建议后续统一加固 |
| 限流为单进程状态 | 多 worker/多实例不共享；反代后真实 IP 依赖 `TRUST_PROXY_HEADERS=1` | 部署限制，见 [DEPLOYMENT.md](DEPLOYMENT.md) 第 9 节 |
| 依赖未哈希锁定、cloudflared 未校验哈希、Docker 以 root 运行 | 供应链细节 | 正式上线前加固（P3） |

---

## 9. 全量回归测试（第一轮 76 passed；第二轮复跑 80 passed，见第 13 节）

执行：`cd theater-module/anti-fraud-game` 后 `.\.venv\Scripts\python.exe -m pytest`；输出见 [`evidence/pytest_output.txt`](evidence/pytest_output.txt)：

```text
platform win32 -- Python 3.10.11, pytest-9.2.0, pluggy-1.7.0
collected 76 items
...
======================= 76 passed, 2 warnings in 1.04s ========================
```

| 测试文件 | 覆盖内容 | 用例数 |
| --- | --- | --- |
| `tests/test_battle.py` | 实战营意图识别、评分、状态机、终局叙事、回合元数据 | 41 |
| `tests/test_knowledge.py` | 知识库数据完整性、抽题不泄题、判分评级边界 | 14 |
| `tests/test_security_hardening.py` | B4 安全加固（第 8.1 节 11 项） | 11 |
| `tests/test_soup.py` | 海龟汤谜题/线索/提示/揭晓流程 | 7 |
| `tests/test_theater_api.py` | 剧场报警守卫与分支 | 3 |
| **合计** | — | **76** |

> 2 条 warning 均为第三方库弃用提示（fastapi telemetry 的 opentelemetry 弃用、starlette testclient 的 httpx 提示），与业务无关。

---

## 10. 证据文件清单

| 证据文件 | 生成时间（本机 UTC+8） | 生成方式 | 内容 |
| --- | --- | --- | --- |
| [`evidence/public_https_verification.md`](evidence/public_https_verification.md) / `.json` | 2026-12-06 12:11:52 | `scripts/verify_public.py` | 公网 HTTPS/TLS/生产模式/CORS 14 项 |
| [`evidence/pytest_output.txt`](evidence/pytest_output.txt) | 2026-12-06（第一轮 12:12；第二轮归档更新至 14:12） | `pytest` | 全量 pytest 输出（第一轮 76 passed；第二轮起 80 passed，见第 13 节） |
| [`evidence/openapi.json`](evidence/openapi.json) | 2026-12-06 12:12:02 | 本地 development 模式导出 | 23 条路由与模型 schema（含调试路由） |
| [`evidence/stability.md`](evidence/stability.md) / `.json` | 2026-12-06 12:13:07 | `scripts/stability_check.py` | 稳定性 28 项明细 |
| [`evidence/e2e_local.md`](evidence/e2e_local.md) / `.json` | 2026-12-06 12:13:40 | `scripts/e2e_full_flow.py` | 本机四模块 78 项与真实请求/响应 |
| [`evidence/e2e_public.md`](evidence/e2e_public.md) / `.json` | 2026-12-06 12:16:58 | `scripts/e2e_full_flow.py --base-url ...` | 公网四模块 78 项与真实请求/响应 |
| `docs/screenshots/theater.png`、`battle.png`、`soup.png`、`knowledge.png`、`landing.png` | 2026-12-06 12:17–12:23（统一尺寸后重跑，以最新文件为准） | `scripts/ui_e2e_playwright.py` | 四模块真实浏览器完整流程截图 + 首页静态页截图（附加项） |
| [`docs/audit/ui_e2e_report.md`](../docs/audit/ui_e2e_report.md) | 2026-12-06 12:18 起（浏览器测试员持续修订） | `scripts/ui_e2e_playwright.py` | 浏览器 UI 验收详细报告（DOM 断言、网络监听） |
| [`docs/audit/security_findings.md`](../docs/audit/security_findings.md) | 2026-12-06 12:03 | 安全审计（真实探测） | 安全风险清单（P0/P1/P2/P3）与复测结果 |
| [`docs/audit/frontend_protocol.md`](../docs/audit/frontend_protocol.md) | 2026-12-06 12:04 | 协议一致性审计 | 前端/后端字段与错误分支问题清单 |
| [`docs/audit/theater_graph.md`](../docs/audit/theater_graph.md) | 2026-12-06 12:08 | 节点图审计脚本 `docs/audit/theater_walk.py` | 9 场景 450 节点可达性与 9/9 通关验证 |
| [`evidence/pages_live_verification.md`](evidence/pages_live_verification.md) / `.json` | 2026-12-06 12:30 | `scripts/verify_pages_live.py` | 线上 GitHub Pages 默认配置 25 项验收 |
| `docs/screenshots/pages_live_{theater,battle,soup,knowledge}.png` | 2026-12-06 12:30 | 同上 | 线上站点四模块列表页真实浏览器截图 |

---

## 11. 已知问题与限制

| # | 问题 | 影响 | 状态/处理 |
| --- | --- | --- | --- |
| 1 | 公网为 Cloudflare 快速隧道，地址随隧道重启变化 | 隧道重启后前端需同步地址 | 已知限制；操作见 [DEPLOYMENT.md](DEPLOYMENT.md) 7.2；永久部署需平台账号（未执行） |
| 2 | 演示机需常开联网 | 机器休眠/断网则公网不可用 | 演示前预热；答辩准备本地备用演示 |
| 3 | 内存会话不持久，重启清空 | 重启后旧对局 404（前端提示重开） | 预期行为；持久化由 C 组负责 |
| 4 | 前端结算后不主动 DELETE 会话（审计 P3-7） | 演示实例短暂残留内存会话 | 30 分钟 TTL 自动回收；重启可清空 |
| 5 | 会话无鉴权（IDOR） | 持有会话 ID 可操作对局 | 当前可接受风险；uuid4 + production 关闭 `/api/games` 缓解；见 8.4 |
| 6 | 知识库 `qid` 等字段未做可编码性校验 | 极端输入可能触发 500 异常路径 | 低风险残留，后续统一加固 |
| 7 | 48/92 条结局文案未被节点引用、场景 9 报警死配置 | 玩家无法解锁部分结局文案 | 历史业务数据遗留，B 组未改；交内容负责人（见验收报告 7.4） |
| 8 | 非 API 静态资源（Unsplash 封面）偶尔 requestfailed | 封闭网络下图片不显示，不影响流程 | 外部 CDN 波动，验收时已记录 |
| 9 | 浏览器 UI 报告仍在持续修订（截图尺寸统一、首页附加项已修正为通过 2/2） | 报告数字以最新 `docs/audit/ui_e2e_report.md` 为准 | 四模块结论 4/4、首页附加 2/2 与 35 个公网请求已确认可直接采用 |
| 10 | 限流/容量为单进程计数；`TRUST_PROXY_HEADERS` 未在证据中记录当前实例取值 | 多 worker 或未开该开关时，限流按单一 IP 共享 | 部署检查项，见 [DEPLOYMENT.md](DEPLOYMENT.md) 第 5、9 节 |
| 11 | 线上 GitHub Pages 无 `favicon.ico`，浏览器控制台有一条 favicon 404 | 无功能影响（自动请求，页面/API 均正常） | 已知轻微问题，属 A 组前端资源；线上验收已单独区分该 404，不计为失败 |

---

## 12. 结论

- **B2 达标**：四大模块在本机与公网 HTTPS 各 78/78 项通过，剧场 9/9 场景完整通关，真实浏览器四模块 4/4 通过、35 个 API 请求全部指向公网域名。
- **B1 达标（临时隧道形态）**：公网 HTTPS 验收 14/14；前端改动已推送 `b-group/backend-deploy` 并创建 PR #6，线上 GitHub Pages 用默认配置（`source=deployed`，无 `?api=`）打开四模块页面 25/25 通过（验收时 `main` 含该版本，PR 合并后线上恢复最新），全部 `/api/` 请求指向公网 HTTPS 后端。
- **B3 达标**：稳定性 28/28 项通过，启动/重启/故障恢复/TTL/限流/容量/隔离/日志隐私均有实测记录，启动与恢复说明见 [DEPLOYMENT.md](DEPLOYMENT.md)。
- **B4 达标**：密钥扫描 0 命中；请求限制（413/429/503）、输入校验（422 不回显、非法字符拒绝）、错误处理（统一 JSON、500 不泄露堆栈）、生产收敛（docs/调试接口关闭、CORS 白名单）均经真实探测或回归测试验证。
- **遗留事项**：永久公网部署（需平台账号）、会话鉴权（可接受风险）、48/92 结局接线与场景 9 报警配置（业务数据）、部分前端体验问题（A 组）——均已如实记录在 [B_GROUP_ACCEPTANCE.md](B_GROUP_ACCEPTANCE.md) 第 7 节。

> 复现提示：本报告所有测试可重复执行；若隧道地址已变化，请先按 [DEPLOYMENT.md](DEPLOYMENT.md) 获取新地址，再运行第 2 节命令重新生成证据。

---

## 13. 第二轮联合验收测试（2026-12-06）

> **历史章节说明**：本章为第二轮（下午）测试记录，公网地址为第二轮的旧隧道地址，**该地址已于第三轮约 21:50 失效并重建**（第三轮记录见第 14 节）。本章数字保留当时真实结果，未改写。

> 第二轮在集成分支 `integration/midterm-abc`（HEAD `9cedbac`：统一接线 `ff12be7` 后追加 A 组兼容层修复与前端单测证据；已合并 main/A/C 组分支并完成 API 统一）上执行，覆盖"公网服务故障恢复 + A/B/C API 统一 + 知识库 × C 组数据链路 + 浏览器联合验收"。所有数字来自 `docs/evidence/` 原始证据文件或本轮实测输出。

### 13.1 测试环境与方法

| 项目 | 第二轮实际值 |
| --- | --- |
| 被测代码 | `integration/midterm-abc` @ `9cedbac`（2026-12-06 14:12:49；统一接线 `ff12be7` 后追加 A 组兼容层修复；最新以 `git log` 为准） |
| 公网后端 | <https://searches-alleged-stay-zshops.trycloudflare.com>（集成代码 B+C，`APP_ENV=production`，单 worker） |
| 集成后端（本机验收） | `http://127.0.0.1:8001`（B+C 同进程 + 真实 SQLite） |
| 前端静态服务 | `http://127.0.0.1:5500`（集成分支工作区） |
| C 组数据库 | 真实 SQLite：测试用 `runtime/joint_knowledge_data.sqlite3`；公网部署为 `runtime/public_research.sqlite3` |
| 浏览器 | 本机 Chrome（Playwright headless，1280×900） |
| 本机网络限制 | 无法访问外部 CDN（jsdelivr/Google Fonts/Unsplash）；浏览器测试在浏览器层注入最小 Bootstrap 兜底，**未改仓库前端代码**，不影响业务断言（详见 13.5） |
| 服务可用性 | 8000 公网后端、8001 集成后端、5500 静态服务均在运行；故障恢复演练为真实停止/重启 8000 进程 |

### 13.2 结果总览

| 测试项 | 检查项 | 通过 | 失败 | 证据 |
| --- | --- | --- | --- | --- |
| 后端回归测试（含 C 组用例） | 80 | **80** | 0 | 本轮实测（B 76 + C 4），归档 [`evidence/pytest_output.txt`](evidence/pytest_output.txt)（`collected 80 items` / `80 passed`）；提交 `ff12be7` 记录 80/80 |
| 前端单元测试（Node `--test`） | 4 | **4** | 0 | [`evidence/frontend_unit_tests.txt`](evidence/frontend_unit_tests.txt)（`tests/ark-progress.test.cjs` 3 项 + `tests/research-client.test.cjs` 1 项；集成提交 `9cedbac` 归档） |
| 知识库 × C 组数据链路（真实进程 + SQLite + 重启） | 28 | **28** | 0 | [`evidence/knowledge_data_integration.md`](evidence/knowledge_data_integration.md) / `.json` |
| 浏览器联合 UI（A 前端 × B 后端 × C 研究数据） | 31 | **31** | 0 | [`evidence/joint_ui_check.md`](evidence/joint_ui_check.md) / `.json` |
| 公网恢复后前端重新连接 | 31 | **31** | 0 | [`evidence/public_reconnect_check.md`](evidence/public_reconnect_check.md) / `.json` |
| 公网 HTTPS / TLS / 生产模式 / CORS | 14 | **14** | 0 | [`evidence/public_https_verification.md`](evidence/public_https_verification.md) / `.json` |
| 公网四模块端到端联调 | 78 | **78** | 0 | [`evidence/e2e_public.md`](evidence/e2e_public.md) / `.json`（以最新文件为准） |
| 故障恢复演练 | 1 轮真实停服/重启 + 1 轮隧道重建 | **通过** | 0 | [`evidence/deployment_recovery_drill.md`](evidence/deployment_recovery_drill.md) / `.json` |

### 13.3 后端回归测试 80/80（B 76 + C 4）

- 执行：`cd theater-module/anti-fraud-game` 后 `.\.venv\Scripts\python.exe -m pytest -q`；
- 本轮实测输出：`80 passed, 2 warnings in 1.88s`（2 条 warning 均为第三方库弃用提示，与业务无关）；
- 组成：第一轮 76 项（`test_battle.py` 41、`test_knowledge.py` 14、`test_security_hardening.py` 11、`test_soup.py` 7、`test_theater_api.py` 3）+ C 组合并后新增 `tests/test_research.py` **4 项**：

| C 组新增用例 | 覆盖内容 |
| --- | --- |
| `test_consent_persistence_export_and_withdrawal` | 同意持久化、导出、撤回删除、旧事件接口 403、档案隔离 |
| `test_all_four_modules_server_tracking` | 四模块训练事件由服务端记录 |
| `test_invalid_quiz_and_wrong_identity` | 非法 quiz_id / 错误匿名标识处理 |
| `test_assessment_survives_fresh_process` | 教育性自查在新进程后仍可读取 |

> 归档：第二轮 80 项实测输出已更新到 [`evidence/pytest_output.txt`](evidence/pytest_output.txt)（`collected 80 items`、`80 passed, 2 warnings in 1.89s`，其中含 `tests/test_research.py` 4 项）。第一轮该文件曾记录 C 组用例合并前的 `76 passed`；集成分支提交 `ff12be7` 的提交信息明确记录 "全部测试：pytest 80/80 通过"，与本轮实测一致。

### 13.4 知识库 × C 组数据链路 28/28

- 执行：`.\.venv\Scripts\python.exe scripts\knowledge_data_integration_check.py`（真实 Uvicorn 8011 + 真实 SQLite + 真实进程重启，自动清理测试库）；
- 结果：**28 项全部通过，失败 0，总耗时 3.2 s**；
- 分组：启动 1、原有功能 2、知情同意 7、知识库 2、数据写入 5、异常处理 2、授权导出 2、重启恢复 4、跨模块埋点 1、兼容性 2；
- 关键实测：同意后知识库产生 `started/completed` 两条事件（correct=5、total=5）；重启后档案与 CSV 完全一致（CSV 318=318、events=2 无重复）；未同意/拒绝无记录；撤回删除记录；旧事件接口 403；重复交卷 409；旧客户端兼容 200。

> 完整明细与 SQLite 快照见 [KNOWLEDGE_DATA_INTEGRATION.md](KNOWLEDGE_DATA_INTEGRATION.md) §7。

### 13.5 浏览器联合 UI 31/31（A × B × C）

- 执行：`scripts/joint_ui_check.py`（静态服务 5500 + 集成后端 8001；API 通过 `?api=` 指向 8001 属测试手段）；
- 结果：**31/31 通过**，四模块列表 9/5/6/10；**三别名配置一致**（`ARK_API_CONFIG.baseUrl`、`ArkApiBase`、`ARK_API_BASE_URL` 同值）；页面 `/api/` 请求共 12 个（每模块 3 个）**全部发往集成后端**，发往 `127.0.0.1:8000` 的回环请求 **0**；`pageerror=[]`、`console error=[]`；
- 知识库链路：列表 10、详情小节 6、自测交卷并展示结果页、研究数据面板同意成功、`PUT /api/research/consent` 200、档案正确率/训练次数可读；
- 截图：`docs/screenshots/joint_knowledge_consent.png`、`docs/screenshots/joint_knowledge_result.png`；
- **测试环境限制（如实说明）**：本机无法访问外部 CDN（`cdn.jsdelivr.net`、Google Fonts、Unsplash），脚本在浏览器层注入最小 Bootstrap 兜底（`d-none`/`hidden` 等工具类与 Collapse/Modal 空实现），**未修改仓库前端代码**，线上有网络的用户仍加载真实资源；该限制不影响本轮所有业务断言（API 域名、数据条数、判分、研究数据写入）。

### 13.6 公网恢复后前端重连 31/31

- 执行：故障恢复后，用真实浏览器加载集成分支前端并把 API 指向**恢复后的公网地址**（`scripts/joint_ui_check.py --api-base https://...`）；
- 结果：**31/31 通过**；四模块列表 9/5/6/10；12 个 `/api/` 请求全部发往公网隧道地址、回环 0；研究数据同意/写入/档案读取正常；
- 结论：后端重启后，前端刷新即可重连（无缓存/地址变更问题），统一配置在 HTTPS 公网环境下同样生效。

### 13.7 公网服务故障恢复演练

| 阶段 | 实测 |
| --- | --- |
| 停服 → 公网不可用 | 约 **1.04 s** 后公网 `/api/health` 返回 **502**（源站不可达），本机 8000 无监听 |
| 重启后端 | `start_backend.ps1 -AppEnv production -TrustProxyHeaders` |
| 恢复耗时 | 本机 **0.09 s**、公网 **0.89 s** 恢复 200；**隧道无需重建** |
| 恢复后接口复验 | 四模块列表 200（9/5/6/10）+ `/api/research/notice` 200（`midterm-v1`）；CORS 正确；`/docs` 404 |
| 隧道重建演练 | 第二条隧道新地址 200，原隧道同时 200（未中断现有服务），演练后恢复生产地址记录 |
| 恢复后前端重连 | 31/31 通过（见 13.6） |

> 完整记录：[`evidence/deployment_recovery_drill.md`](evidence/deployment_recovery_drill.md)；操作手册：[B_GROUP_DEPLOYMENT.md](B_GROUP_DEPLOYMENT.md) §3–§6。

### 13.8 公网 HTTPS 14/14（集成分支版本复验）

- 2026-12-06 14:09:27 对集成分支运行实例复验：**14/14 通过**；TLSv1.3 / `TLS_AES_256_GCM_SHA384`；健康检查 `env=production`；四模块列表 9/5/6/10；`/docs`、`/redoc`、`/openapi.json`、`/api/games` 均 404；CORS 放行 GitHub Pages、拒绝未知来源；HTTP 301 跳 HTTPS。

### 13.9 公网四模块端到端 78/78（集成分支版本复验）

- 2026-12-06 14:12:15 对集成分支公网实例复跑：**78/78 通过**（剧场 24、实战营 19、海龟汤 14、知识库 13、通用/部署 8），总耗时 158.0 s；剧场 9/9 场景完整通关；知识库抽题/判分接口正常。
- 证据：[`evidence/e2e_public.md`](evidence/e2e_public.md) / `.json`（文件会因复跑覆盖，**以最新文件为准**）。

### 13.10 第二轮新增证据文件与复现命令

| 证据 | 生成方式 |
| --- | --- |
| [`evidence/deployment_recovery_drill.md`](evidence/deployment_recovery_drill.md) / `.json` | 真实停服/重启探测 + `scripts/make_recovery_evidence.py` 归档 |
| [`evidence/joint_ui_check.md`](evidence/joint_ui_check.md) / `.json` | `scripts/joint_ui_check.py`（5500 静态服务 + 8001 集成后端） |
| [`evidence/public_reconnect_check.md`](evidence/public_reconnect_check.md) / `.json` | 同上脚本，指向恢复后的公网地址 |
| [`evidence/knowledge_data_integration.md`](evidence/knowledge_data_integration.md) / `.json` | `scripts/knowledge_data_integration_check.py`（8011 真实进程 + SQLite + 重启） |
| `evidence/public_https_verification.*`、`evidence/e2e_public.*` | `scripts/verify_public.py`、`scripts/e2e_full_flow.py`（集成分支复跑） |

```powershell
cd C:\Users\12839\Desktop\dachuang\fanzha-ark

# 后端回归（80）
cd theater-module\anti-fraud-game
.\.venv\Scripts\python.exe -m pytest -q
cd ..\..

# 知识库 × C 组数据链路（28）
.\theater-module\anti-fraud-game\.venv\Scripts\python.exe scripts\knowledge_data_integration_check.py

# 浏览器联合 UI（31）与公网重连（31）
.\theater-module\anti-fraud-game\.venv\Scripts\python.exe scripts\joint_ui_check.py --help

# 公网 HTTPS（14）与公网 E2E（78）
.\theater-module\anti-fraud-game\.venv\Scripts\python.exe scripts\verify_public.py --base-url https://<公网地址>
.\theater-module\anti-fraud-game\.venv\Scripts\python.exe scripts\e2e_full_flow.py --base-url https://<公网地址>
```

### 13.11 第二轮已知限制与状态说明

| # | 事项 | 说明 |
| --- | --- | --- |
| 1 | 小样本/演示规模 | 所有数字为中期验收规模（单实例、合成测试数据），不代表正式研究样本量或生产负载能力 |
| 2 | 线上 GitHub Pages 状态 | 线上站点由 `main` 构建；当前 `origin/main`=`c31d21d` **尚未包含** `api-config.js`/`research-client.js`，公网打开四模块仍请求访问者本机 `127.0.0.1:8000`。需 PR #6 与集成分支合并方案合入 main 后重新执行线上 Pages 验收（此前 25/25 为 `main` 曾短暂包含 B 组版本的窗口）。以 PR 页面/最新 `git log` 为准 |
| 3 | 临时隧道地址 | 域名随 `cloudflared` 进程重启变化，证据中的公网地址仅对当前隧道进程有效 |
| 4 | 单 worker 限制 | 限流/容量/内存会话/知识库 quiz 会话均在进程内；多 worker 需共享存储（中期不启用） |
| 5 | formal 模式未启用 | C 组研究数据为 `development`；正式采集需合规确认与独立数据库 |
| 6 | 导出未配置 | 公网部署未配置 `ARK_RESEARCH_EXPORT_TOKEN`，`/api/research/export.csv` 返回 503 属预期安全行为 |
| 7 | 证据文件编码显示 | `docs/evidence/` 下部分由 PowerShell 重定向生成的 `.md` 在 GBK 控制台直接 `Get-Content` 可能显示乱码，但文件本身为 UTF-8（浏览器/Markdown 阅读器正常）；引用时以文件内容为准 |

---

## 14. 第三轮复跑测试（2026-12-06 晚，重建后的新公网地址）

> 第三轮在集成分支 `integration/midterm-abc` @ `7988d8b` 上执行。期间第二轮旧公网隧道被 Cloudflare 回收（2026-12-06 约 21:50），已重建新隧道并在新地址复跑全部公网验收。本章证据统一归档于 `docs/evidence/round3/`；跨组验收记录见 [JOINT_ACCEPTANCE.md](JOINT_ACCEPTANCE.md)，技术交接见 [MIDTERM_HANDOVER.md](MIDTERM_HANDOVER.md)。**本章所有数字来自原始证据文件，未把本地结果写成公网验收。**

### 14.1 测试环境与版本

| 项目 | 第三轮实际值 |
| --- | --- |
| 被测代码 | 集成分支 `integration/midterm-abc`，第三轮 HEAD `7988d8b`（工作区检出；证据生成时含随后提交为 `40c2422`/`7988d8b` 的改动） |
| 测试时间 | 2026-12-06 21:50–21:58（UTC+8；`pytest`/前端单测输出文件本身未写时间戳，属同批复跑，约在 21:52 前完成） |
| 公网后端 | https://decide-representative-sussex-finding.trycloudflare.com（2026-12-06 约 21:50 重建；`APP_ENV=production`、单 worker，回源 `127.0.0.1:8000`） |
| 本地后端 | `http://127.0.0.1:8000`（公网回源实例）；`http://127.0.0.1:8001`（联合验收集成后端，B+C 同进程）；`127.0.0.1:8011`（知识库链路专用，测试自建） |
| 前端静态服务 | `http://127.0.0.1:5500`（集成分支工作区） |
| C 组数据库 | 测试 SQLite：`runtime/joint_knowledge_data.sqlite3`、`runtime/joint_ui.sqlite3`；公网部署库：`runtime/public_research.sqlite3`（均为测试数据，非真实用户数据） |
| 浏览器 | 本机 Chrome（Playwright headless，1280×900） |
| 本机网络限制 | 无法访问外部 CDN（jsdelivr/Google Fonts/Unsplash）；浏览器脚本在浏览器层注入最小 Bootstrap 兜底，**未改仓库前端代码**，不影响业务断言 |
| 隧道事件 | 旧地址失效（DNS 不存在/HTTP 530/握手超时，本机后端仍 200）→ 重建 → 新地址复验；详见 §14.10 与 [evidence/round3/tunnel_failure_recovery.md](evidence/round3/tunnel_failure_recovery.md) |

### 14.2 结果总览

| 测试项 | 检查项 | 通过 | 失败 | 环境 | 结果/耗时 | 证据 |
| --- | --- | --- | --- | --- | --- | --- |
| 后端回归 `pytest` | 80 | **80** | 0 | 本地 venv | `80 passed, 2 warnings in 2.19s` | [`round3/pytest_output.txt`](evidence/round3/pytest_output.txt) |
| 前端单元测试（Node `--test`） | 4 | **4** | 0 | 本地 Node | `ark-progress` 3/3 + `research-client` 1/1 | [`round3/frontend_unit_tests.txt`](evidence/round3/frontend_unit_tests.txt) |
| 知识库 × C 组数据链路 | 28 | **28** | 0 | 集成分支本地 8011 + SQLite + 重启 | 3.4 s；重启 1040.7 ms | [`round3/knowledge_data_integration.md`](evidence/round3/knowledge_data_integration.md) / `.json` |
| 联合 UI（本机 8001） | 36 | **36** | 0 | 本地 5500 + 8001 | 12 个 `/api/` 请求全部指向 8001，回环 0 | [`round3/joint_ui_check_local.md`](evidence/round3/joint_ui_check_local.md) / `.json` |
| 公网 HTTPS / TLS / 生产模式 / CORS | 14 | **14** | 0 | 公网新地址 | TLS 1.3；`env=production`；`/docs` 等 404 | [`round3/public_https_verification.md`](evidence/round3/public_https_verification.md) / `.json` |
| 公网四模块 E2E | 78 | **78** | 0 | 公网新地址 | 271.1 s；剧场 24/实战营 19/海龟汤 14/知识库 13/通用 8 | [`round3/e2e_public.md`](evidence/round3/e2e_public.md) / `.json` |
| 公网联合 UI（前端重连） | 36 | **36** | 0 | 公网新地址 + 5500 | 11 个请求全部指向新地址，回环 0 | [`round3/public_frontend_check.md`](evidence/round3/public_frontend_check.md) / `.json` |
| 隧道失效与重建 | 1 轮真实事件 | **通过** | 0 | 公网旧→新地址 | 旧地址 ConnectTimeout；新地址 200（约 1.0 s） | [`round3/tunnel_failure_recovery.md`](evidence/round3/tunnel_failure_recovery.md) / `.json` |

### 14.3 后端回归测试 80/80

- 环境：`platform win32`，Python 3.10.11，pytest 9.2.0、pluggy 1.7.0、anyio 4.16.0（`.venv`）；
- 命令：`cd theater-module/anti-fraud-game` 后 `.\.venv\Scripts\python.exe -m pytest tests -v`；
- 结果：`collected 80 items` → **`80 passed, 2 warnings in 2.19s`**；2 条 warning 均为第三方库弃用提示（opentelemetry / starlette testclient），与业务无关；
- 用例构成与第二轮一致：`test_battle.py` 41、`test_knowledge.py` 14、`test_security_hardening.py` 11、`test_soup.py` 7、`test_theater_api.py` 3、`test_research.py` 4（C 组）；证据 [`round3/pytest_output.txt`](evidence/round3/pytest_output.txt)。

### 14.4 前端单元测试 4/4

- 命令（仓库根目录）：`node --test tests\ark-progress.test.cjs` 与 `node --test tests\research-client.test.cjs`；
- 结果：两套件 **3 + 1 = 4 pass、0 fail**（套件耗时 83.7626 ms / 91.9354 ms）；覆盖“已完成会话去重与准确率、存储异常安全、部署前端不默认回环地址、匿名 UUID 跨刷新保持与同意门控”；
- 证据 [`round3/frontend_unit_tests.txt`](evidence/round3/frontend_unit_tests.txt)。

### 14.5 知识库 × C 组数据链路 28/28

- 时间：2026-12-06T21:52:33+08:00；环境：集成分支本地真实 Uvicorn `127.0.0.1:8011`（`APP_ENV=production`）+ 真实 SQLite + 真实进程重启；
- 命令：`.\.venv\Scripts\python.exe scripts\knowledge_data_integration_check.py`；
- 结果：**28/28 通过、失败 0、总耗时 3.4 s**；分组：启动 1、原有功能 2、知情同意 7、知识库 2、数据写入 5、异常处理 2、授权导出 2、重启恢复 4、跨模块埋点 1、兼容性 2；
- 关键实测：同意后知识库产生 `started/completed` 两条事件（`correct=5,total=5`、`accuracy=1.0`）；重启后档案与 CSV 完全一致（CSV 318=318、events=2 无重复、`duplicate_groups=0`）；未同意/拒绝无记录；撤回删除记录；旧事件接口 403；重复交卷 409；旧客户端兼容 200；**进程重启耗时 1040.7 ms**；
- 证据 [`round3/knowledge_data_integration.md`](evidence/round3/knowledge_data_integration.md) / `.json`；SQLite 中为测试生成数据，非真实用户数据。

### 14.6 浏览器联合 UI 本地 36/36（A × B × C）

- 时间：2026-12-06T21:52:34+08:00；环境：本地 `5500` 静态前端 + `8001` 集成后端（B+C 同进程 + SQLite）；命令：`scripts/joint_ui_check.py --api-base http://127.0.0.1:8001`；
- 结果：**36/36 通过**；四模块列表 9/5/6/10；四模块统一配置 `ARK_API_CONFIG.baseUrl` / `ArkApiBase` / `ARK_API_BASE_URL` 三别名一致，首页统一配置生效（`baseUrl`/`ArkApiBase` 及进度、档案入口）；
- 请求：四模块页面 `/api/` 请求共 **12 个，全部发往集成后端 `127.0.0.1:8001`，发往旧地址 `127.0.0.1:8000` 的请求 0**；`pageerror=[]`、console error 0；
- 知识库链路：列表 10、详情小节 6、自测交卷并展示结果页、研究数据面板同意成功、`PUT /api/research/consent` 200、档案正确率/训练次数可读；刷新后匿名 UUID 稳定、同意状态保持；
- 截图：`docs/screenshots/round3/joint_knowledge_consent.png`、`joint_knowledge_result.png`、`round3_index_profile.png`；证据 [`round3/joint_ui_check_local.md`](evidence/round3/joint_ui_check_local.md) / `.json`。

### 14.7 公网 HTTPS 14/14（新地址）

- 时间：2026-12-06T21:52:55+08:00；目标：新隧道地址（旧地址已失效）；命令：`scripts/verify_public.py --base-url https://decide-representative-sussex-finding.trycloudflare.com`；
- 结果：**14/14 通过**；TLSv1.3 / `TLS_AES_256_GCM_SHA384` / CN=`trycloudflare.com` / WE1 / 至 2027-03-03；健康检查 200、`env=production`（uptime 27905 s）；四模块列表 9/5/6/10；`/docs`、`/redoc`、`/openapi.json`、`/api/games` 均 404；CORS 放行 `https://orionfy.github.io`、拒绝未知来源；HTTP 301 跳 HTTPS；
- 证据 [`round3/public_https_verification.md`](evidence/round3/public_https_verification.md) / `.json`。

### 14.8 公网四模块端到端 78/78（新地址）

- 时间：2026-12-06T21:57:45+08:00；命令：`scripts/e2e_full_flow.py --base-url https://decide-representative-sussex-finding.trycloudflare.com`；
- 结果：**78/78 通过**，总耗时 **271.1 s**；分模块：剧场 24、实战营 19、海龟汤 14、知识库 13、通用/部署 8；剧场 **9/9 场景完整通关**、结束后会话清理复查 404、知识库抽题/交卷/判分与异常输入校验（400/422/413）均符合预期；
- 证据 [`round3/e2e_public.md`](evidence/round3/e2e_public.md) / `.json`。

### 14.9 公网联合 UI 36/36（新地址，前端重连）

- 时间：2026-12-06T21:57:46+08:00；环境：本地 `5500` 静态前端 + **公网新地址** API；命令：`scripts/joint_ui_check.py --api-base https://decide-representative-sussex-finding.trycloudflare.com`；
- 结果：**36/36 通过**；四模块列表 9/5/6/10；`/api/` 请求共 **11 个，全部发往新地址，回环 0**；`pageerror=[]`、console error 0；知识库自测 + 研究数据同意/写入/档案读取通过；
- 结论：隧道重建、`api-config.js` 更新后，真实公网浏览器可正常完成四模块加载与 C 组研究数据链路；
- 证据 [`round3/public_frontend_check.md`](evidence/round3/public_frontend_check.md) / `.json`。

### 14.10 真实隧道失效与恢复记录

| 阶段 | 时间（2026-12-06，UTC+8） | 实测结果 |
| --- | --- | --- |
| 发现旧地址失效 | 约 21:50（归档 21:50:28） | 旧地址 `ConnectTimeout`（`_ssl.c:990: The handshake operation timed out`）；DNS 不存在/HTTP 530；本机 `127.0.0.1:8000/api/health` 正常 → 判定隧道被 Cloudflare 回收，不是后端故障 |
| 重建隧道 | 约 21:50 | 停止失效 `cloudflared`；执行 `scripts/start_public_tunnel.ps1`（首次等待超时，前台获取新地址；脚本等待窗口 60 s→120 s，提交 `40c2422`） |
| 更新前端 | 重建后 | `api-config.js` 的 `DEPLOYED_API_BASE` 更新为新地址，随 `40c2422`/`7988d8b` 推送 |
| 新地址恢复 | 归档 `after_s=1.0` | 健康检查 200（`env=production`，uptime 27782 s，后端未重启）；`/api/scenarios` 9、`/api/battle/scenarios` 5、`/api/soup/puzzles` 6、`/api/knowledge/topics` 10、`/api/research/notice`=`midterm-v1` |
| 第三轮复验 | 21:52–21:57 | HTTPS 14/14、E2E 78/78、联合 UI 36/36（均在新地址） |

> 第二轮的停服/重启演练仍为有效参考：停服 1.04 s 后公网 502，重启后本机 0.09 s、公网 0.89 s 恢复 200（隧道无需重建，见 §13.7）；第三轮是**隧道本身失效**的真实事件，恢复流程与前者不同（需重建隧道并更换地址）。证据 [`round3/tunnel_failure_recovery.md`](evidence/round3/tunnel_failure_recovery.md) / `.json`（原始探测数据 `runtime/tunnel_recovery_round3.json`）。

### 14.11 测试环境与数据性质声明（第三轮）

| 环境/数据类别 | 说明 |
| --- | --- |
| 本地测试 | `pytest 80/80`、前端单测 `4/4`：本机 venv/Node，不依赖部署实例 |
| 集成分支测试 | 代码为 `integration/midterm-abc` @ `7988d8b`；知识库链路（8011 真实进程 + SQLite + 重启）、联合 UI 本地（5500 + 8001） |
| 公网测试 | 新隧道地址；后端为 production 模式回源 `127.0.0.1:8000` 的本机进程，不是独立云服务器 |
| 合成数据测试 | SQLite 参与者/事件/CSV 均为脚本以匿名 UUID 生成的测试数据；知识库题库为仓库本地数据（10 主题/30 题） |
| 真实用户测试 | **未开展；无真实参与者数据** |
| 正式采集 | **未启用** `formal`（`dataset=development`）；未配置 `ARK_RESEARCH_EXPORT_TOKEN`，公开环境导出 503 属预期安全行为 |
| 浏览器限制 | 本机无法访问外部 CDN，脚本在浏览器层注入最小 Bootstrap 兜底，未改仓库前端代码 |

> 引用口径：以上为**技术验收**证据，可用于中期检查“可运行、可演示、可核验”；不得表述为真实用户测试或正式研究数据采集。

### 14.12 第三轮复跑命令

```powershell
cd C:\Users\12839\Desktop\dachuang\fanzha-ark

# 一键复跑（7 步；证据写入 docs/evidence/round3/；前置：8000/8001/5500 已运行、隧道有效）
pwsh -NoProfile -ExecutionPolicy Bypass -File scripts/run_round3_acceptance.ps1

# 分步（与 §14.3–§14.9 对应）
cd theater-module\anti-fraud-game
.\.venv\Scripts\python.exe -m pytest tests -v
cd ..\..
node --test tests\ark-progress.test.cjs
node --test tests\research-client.test.cjs
$PY  = "theater-module\anti-fraud-game\.venv\Scripts\python.exe"
$API = (Get-Content runtime/public_url.txt -Raw).Trim()
& $PY scripts\knowledge_data_integration_check.py
& $PY scripts\joint_ui_check.py --api-base http://127.0.0.1:8001 --screenshots docs/screenshots/round3 --report docs/evidence/round3/joint_ui_check_local.md --report-json docs/evidence/round3/joint_ui_check_local.json
& $PY scripts\verify_public.py --base-url $API --output docs/evidence/round3/public_https_verification.md --output-json docs/evidence/round3/public_https_verification.json
& $PY scripts\e2e_full_flow.py --base-url $API --output docs/evidence/round3/e2e_public.md --output-json docs/evidence/round3/e2e_public.json
& $PY scripts\joint_ui_check.py --api-base $API --screenshots docs/screenshots/round3 --report docs/evidence/round3/public_frontend_check.md --report-json docs/evidence/round3/public_frontend_check.json
& $PY scripts\check_version_status.py   # 需 GitHub 凭据读取 PR 状态
```

> 复跑会把同名证据写入 `docs/evidence/round3/` 并覆盖时间戳；若需保留本轮（21:50–21:58）证据原文，请先另存副本。

### 14.13 第三轮已知限制与说明

| # | 事项 | 说明 |
| --- | --- | --- |
| 1 | 输出文件无时间戳 | `pytest_output.txt`、`frontend_unit_tests.txt` 本身未记录生成时间；按 `scripts/run_round3_acceptance.ps1` 执行顺序属于同一复跑批次（约 21:52 前），其余证据以 JSON/`执行时间` 字段为准 |
| 2 | 版本快照早于最终提交 | `version_status.*` 核查于 21:58:55（HEAD `05e61ac`），第三轮证据/脚本于 21:59:18–19 提交；当前版本以 `git log` 与 [JOINT_ACCEPTANCE.md](JOINT_ACCEPTANCE.md) §1 为准 |
| 3 | 临时隧道 | 地址随隧道进程/回收变化；本轮旧地址已真实失效并重建，历史证据中的旧地址保持原样 |
| 4 | 单 worker/内存会话 | 限流、容量、会话均在进程内；重启清空进行中对局（预期） |
| 5 | 线上 Pages 未更新 | `main` 未合入统一前端，合并后须重跑线上 Pages 验收（见 [MIDTERM_HANDOVER.md](MIDTERM_HANDOVER.md) §4.4） |
| 6 | 测试规模 | 中期验收规模（单实例、合成数据），不代表正式研究样本量或生产负载能力 |
