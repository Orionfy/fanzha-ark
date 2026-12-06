# 《反诈方舟》后端 API 接口参考（B 组）

- 文档版本：v1.0，2026-12-06
- 对应代码：`theater-module/anti-fraud-game/`（FastAPI 0.162.5 / uvicorn 0.54.0 / pydantic 2.14.4，Python 3.10.11 验证）
- 接口来源：`docs/evidence/openapi.json`（2026-12-06 本地导出快照，23 条路由）+ 源码 + 真实联调响应
- 相关文档：[DEPLOYMENT.md](DEPLOYMENT.md)（部署/启动）、[TEST_REPORT.md](TEST_REPORT.md)（真实请求证据）、[B_GROUP_ACCEPTANCE.md](B_GROUP_ACCEPTANCE.md)
- **地址变更提示（2026-12-06 21:50）：** 文中历史示例使用旧公网地址 `searches-alleged-stay-zshops.trycloudflare.com`，该地址已被 Cloudflare 回收；当前有效地址以 [B_GROUP_DEPLOYMENT.md](B_GROUP_DEPLOYMENT.md) 与 [MIDTERM_HANDOVER.md](MIDTERM_HANDOVER.md) 为准。

---

## 0. 基础约定

### 0.1 服务地址

| 环境 | Base URL | 说明 |
| --- | --- | --- |
| 本机开发 | `http://127.0.0.1:8000` | `development` 模式默认地址 |
| 公网演示（临时） | <https://searches-alleged-stay-zshops.trycloudflare.com> | `production` 模式；地址随隧道重启变化 |
| 静态前端 | `http://127.0.0.1:5500`（本机）/ GitHub Pages | 前端从根目录 `api-config.js` 读取 API 地址 |

所有接口统一前缀 `/api/`，请求与响应均为 UTF-8 JSON（错误响应同样是 JSON）。

### 0.2 通用请求头

| 头 | 是否必需 | 说明 |
| --- | --- | --- |
| `Content-Type: application/json` | POST 请求需要 | GET 不需要（前端已改为仅带 body 时设置，避免多余预检） |
| `Origin` | 浏览器自动携带 | 跨域请求按 CORS 白名单校验，见 §1 |
| `X-Request-ID` | 响应头 | 服务端为每个请求生成 36 位 UUID，便于排障；4xx/5xx 响应体也带 `request_id` |

### 0.3 统一错误响应

| 状态码 | 触发场景 | 响应体示例（真实联调） |
| --- | --- | --- |
| `400` | 业务校验失败（非法场景/选项/状态） | `{"detail":"选择无效"}` |
| `404` | 资源/会话/主题不存在 | `{"detail":"游戏不存在"}`、`{"detail":"对战不存在"}` |
| `405` | 方法不允许 | 带 `Allow` 头 |
| `413` | 请求体超过 `MAX_REQUEST_BYTES`（默认 64KB） | `{"detail":"请求体过大（上限 65536 字节）"}` |
| `422` | 参数校验失败（缺字段/类型错/超长/非法 Unicode） | `{"detail":[{"loc":["body","text"],"msg":"String should have at most 500 characters","type":"string_too_long"}],"request_id":"..."}`（**不回显原始输入**） |
| `429` | 触发限流 | `{"detail":"请求过于频繁，请稍后再试"}` + `Retry-After`（秒） |
| `500` | 未捕获异常 | `{"detail":"服务器内部错误，请稍后重试","request_id":"..."}`（不含堆栈/内部路径） |
| `503` | 内存会话达到上限 | `{"detail":"在线训练人数较多，服务器繁忙，请稍后再试"}` + `Retry-After: 30` |

> 422 的 `detail` 是**数组**（每项含 `loc`/`msg`/`type`，已裁剪 `input`/`ctx`）；400/404 的 `detail` 是**字符串**。前端处理错误时需区分类型。

### 0.4 安全响应头（所有 API 响应）

`X-Request-ID`（36 位 UUID）、`X-Content-Type-Options: nosniff`、`X-Frame-Options: DENY`、`Referrer-Policy: no-referrer`、`Permissions-Policy: geolocation=(), microphone=(), camera=()`，`/api/` 响应带 `Cache-Control: no-store`。

---

## 1. CORS（跨域）配置

后端不使用 cookie/凭证，跨域策略为来源白名单（`config.py:72-79`，可用环境变量覆盖）：

| 配置 | 默认值 |
| --- | --- |
| `CORS_ORIGINS`（精确白名单） | `https://orionfy.github.io`、`http://localhost:5500`、`http://127.0.0.1:5500`、`http://localhost:8000`、`http://127.0.0.1:8000`、`http://localhost:3000`、`http://127.0.0.1:3000` |
| `CORS_ORIGIN_REGEX`（正则白名单） | `https?://(localhost\|127\.0\.0\.1)(:\d+)?`（本机任意端口，便于联调） |
| 允许方法/头 | `allow_methods=["*"]`、`allow_headers=["*"]`；暴露 `X-Request-ID` |
| 预检缓存 | `Access-Control-Max-Age: 600` |

实测行为（`docs/evidence/e2e_local.md` 通用组、`docs/audit/security_findings.md` §6.1）：

| 请求 | 结果 |
| --- | --- |
| `OPTIONS`，`Origin: https://orionfy.github.io` | 200，`Access-Control-Allow-Origin: https://orionfy.github.io` |
| `GET`，`Origin: https://evil.example.com` | 200 但**不含** `Access-Control-Allow-Origin`（浏览器不可读） |
| `OPTIONS`，未知来源 | 400 `Disallowed CORS origin` |
| `Origin: null`（`file://` 直开） | 拒绝 → 前端表现为"无法连接游戏服务器"，必须经 HTTP 静态服务打开 |

> 新增前端域名（如自定义域名）时，必须加入 `CORS_ORIGINS` 并重启后端。

---

## 2. 请求限制与会话生命周期

| 项目 | 默认值 | 行为 |
| --- | --- | --- |
| 请求体上限 | 64KB（`MAX_REQUEST_BYTES`） | 超出 → 413 |
| 普通接口限流 | 600 次/分钟/IP（`RATE_LIMIT_PER_MINUTE`），突发 120 | 超出 → 429 + `Retry-After` |
| 建局接口限流 | 30 次/分钟/IP（`RATE_LIMIT_START_PER_MINUTE`） | 作用于三个 `*/start` 接口；超出 → 429 |
| 容量上限 | 2000 个内存会话（`MAX_SESSIONS`，三类合计） | 达到后建局 → 503 + `Retry-After: 30` |
| 免限流 | `/api/health`、所有 `OPTIONS` 预检 | 不受 429 影响 |
| 会话 TTL | 闲置 1800 秒（`SESSION_TTL_SECONDS`） | 后台每 300 秒（`CLEANUP_INTERVAL_SECONDS`）回收过期会话；过期后请求返回 404 |
| 重启行为 | 内存会话清空 | 旧会话 404，前端提示重新开始（无持久化数据损失） |

> 限流/容量均为**单进程内存计数**；多 worker 部署时各进程独立计数。

---

## 3. 通用 / 健康检查

### 3.1 `GET /api/health`

健康检查；不限流、不鉴权。用于隧道/负载均衡探活与演示前预热。

**响应字段**：

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `status` | string | 固定 `"ok"` |
| `service` | string | `"fanzha-ark-api"` |
| `version` | string | `"1.0.0"` |
| `env` | string | `"production"` / `"development"` |
| `uptime_seconds` | int | 进程运行秒数 |
| `sessions` | object | `{"theater": n, "battle": n, "soup": n}` 当前内存会话数 |

**真实响应**（`docs/evidence/e2e_local.md` 通用组）：

```json
{"status": "ok", "service": "fanzha-ark-api", "version": "1.0.0", "env": "production",
 "uptime_seconds": 506, "sessions": {"theater": 0, "battle": 0, "soup": 0}}
```

### 3.2 `GET /api/games`（**仅 development 模式注册**）

调试接口：返回所有剧场内存会话的 `game_id`/`current_node`/`scenario_id`。**production 模式不注册该路由（404）**，本次公网部署即处于关闭状态（`docs/evidence/public_https_verification.md`）。

```json
{"games": [{"game_id": "uuid", "current_node": "0", "scenario_id": "1"}]}
```

---

## 4. 闯关剧场（/api/scenarios、/api/game/*）

### 4.1 `GET /api/scenarios`

场景列表（不含剧情/结局剧透）。

**响应**：`{"scenarios": [Scenario, ...]}`，固定 9 条。

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `id` | string | 场景 ID `"1"`–`"9"` |
| `name` / `description` | string | 场景名/简介 |
| `icon` / `theme` | string | Bootstrap 图标类名/主题类名 |
| `tags` | string[] | 分类标签 |
| `difficulty` | string | 难度，如 `"★★☆"` |
| `cover` | string | 封面图 URL |

**真实响应（节选）**：`{"scenarios":[{"id":"1","name":"理赔诈骗","description":"模拟电商理赔诈骗场景","icon":"bi-cart-x","theme":"fc-theme-5","tags":["电商退款","假冒客服"],"difficulty":"★★☆","cover":"https://images.unsplash.com/..."} ... 共 9 条]}`

### 4.2 `POST /api/game/start`

开始一局剧场游戏。

**请求体（UserInfo）**：

| 字段 | 类型 | 必填 | 约束 | 说明 |
| --- | --- | --- | --- | --- |
| `name` | string | 是 | 长度 2–4；拒绝非法 Unicode 代理项 | 玩家姓名（替换剧情占位符用） |
| `gender` | string | 是 | `"1"`男 / `"2"`女 / `"3"`其他 | 非法 → 400 "性别选择无效" |
| `identity` | string | 是 | `"1"`大学生/`"2"`上班族/`"3"`自由职业/`"4"`退休/`"5"`企业主 | 非法 → 400 "身份选择无效" |
| `scenario_id` | string | 否（默认 `"1"`） | `"1"`–`"9"` | 非法 → 400 "场景选择无效" |

**响应**：`GameState`（§4.3 字段表），初始节点为 `"0"`。

**真实请求/响应**（`docs/evidence/e2e_local.md` 场景 1，节选）：

```json
请求: POST /api/game/start
body: {"name": "验收员", "gender": "1", "identity": "2", "scenario_id": "1"}
响应 200: {"game_id":"7b191638-...","node_id":"0","content":["","📱 手机屏幕亮起..."],
 "type":"auto","choices":[],"allow_alert":false,"next":"0-1",
 "scenario_id":"1","scenario_name":"理赔诈骗","image_dir":"claim_fraud",
 "is_ending":false,"ending":null}
```

**错误**：400（姓名/性别/身份/场景不合法）、422（缺字段/类型错/姓名含非法字符）、413（body >64KB）。

### 4.3 节点响应模型 GameState

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `game_id` | string | 会话 UUID |
| `node_id` | string | 当前节点 ID（如 `"0"`、`"0-1"`、`"17"`、`"5_end"`） |
| `content` | string[] | 对白/旁白行（已替换 `{name}` 等占位符） |
| `type` | string | `"auto"`（自动推进）、`"choice"`（选择）、`"ending"`（结局） |
| `choices` | object[] | `[{id, text, target}]`；`id` 为 `"1"` 起的字符串，仅 choice 节点非空 |
| `allow_alert` | bool | 当前节点是否允许"报警"操作 |
| `next` | string\|null | auto 节点的下一节点；choice/ending 为 null |
| `scenario_id` / `scenario_name` | string | 场景信息 |
| `image_dir` | string | 场景图片目录名（前端拼 `theater-module/images/...`） |
| `is_ending` | bool | 是否结局节点 |
| `ending` | object\|null | 结局数据：`{title, category, paragraphs[], achievement}`；`category ∈ {bad, tragic, normal, perfect, hidden, special, accident, redemption}` |

### 4.4 `GET /api/game/{game_id}/node`

只读获取当前节点（用于断线续玩）。响应同 `GameState`；会话不存在 → 404 `{"detail":"游戏不存在"}`。

### 4.5 `POST /api/game/{game_id}/advance`

在 `type=="auto"` 的节点上推进到 `next`。无请求体。

- 200：新节点 `GameState`（`node_id` 前进）；
- 400 `{"detail":"当前节点不支持自动推进"}`：当前不是 auto 节点或缺少 next；
- 404：会话不存在；
- 409 `{"detail":"请求处理中，请勿重复提交"}`：并发保护分支（当前实现无 await 临界区，实际不可达）。

### 4.6 `POST /api/game/{game_id}/choice`

在 `type=="choice"` 的节点上做选择。

**请求体**：`{"choice": "1"}`（字符串数字，对应 `choices[].id`）；当且仅当当前节点 `allow_alert=true` 时可传 `{"choice": "报警"}`。

**真实响应（选择推进）**：200 + 新节点 `GameState`。
**真实响应（报警分支，`docs/evidence/e2e_local.md` 通用组）**：200，`node_id=police_alert`。

**错误**：

| 场景 | 状态码/响应 |
| --- | --- |
| 会话不存在 | 404 `{"detail":"游戏不存在"}` |
| 当前节点不是 choice | 400 `{"detail":"当前节点不支持选择"}` |
| 选项越界 | 400 `{"detail":"选择无效"}` |
| 非数字非"报警" | 400 `{"detail":"选择必须是数字"}` |
| 节点不允许报警 | 400 `{"detail":"当前节点不支持报警"}` |

### 4.7 `DELETE /api/game/{game_id}`

结束并清理会话。200 `{"message":"游戏已结束"}`；不存在 → 404。结束后再读节点 → 404。

---

## 5. 话术实战营（/api/battle/*）

### 5.1 `GET /api/battle/scenarios`

剧本列表，固定 5 条。

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `id` / `name` / `description` | string | 剧本 ID（`"1"`–`"5"`）、名称、简介 |
| `icon` / `theme` / `cover` | string | 图标/主题/封面 |
| `tags` / `difficulty` | string[] / string | 标签、难度 |
| `rounds` | int | 总回合数（均为 7） |
| `fraud_type` | string | 诈骗类型 |
| `tips` | string[] | 反诈提示 |

**真实响应（节选）**：`{"scenarios":[{"id":"1","name":"刷单返利话术","description":"兼职群里日入三百的诱惑，从小额甜头到连环垫付。","rounds":7,"fraud_type":"刷单返利诈骗","tips":["凡是刷单都是诈骗",...]}, ... 共 5 条]}`

### 5.2 `POST /api/battle/start`

| 请求字段 | 类型 | 必填 | 约束 |
| --- | --- | --- | --- |
| `scenario_id` | string | 是 | `"1"`–`"5"`，非法 → 400 `{"detail":"对战场景不存在"}` |
| `player_name` | string | 是 | 1–10 字符，拒绝非法 Unicode；空/超长 → 422 |

**响应**：`BattleState`（§5.3），首轮 `round_no=1`、`hp=100`、`feedback=null`、`result=null`。

**真实请求/响应（节选）**：

```json
请求: POST /api/battle/start
body: {"scenario_id": "1", "player_name": "验收员"}
响应 200: {"battle_id":"12f3665c-...","scenario_id":"1","scenario_name":"刷单返利话术",
 "round_no":1,"total_rounds":7,"round_phase":"诱饵投放","round_title":"入群晒单",
 "scammer":{"name":"兼职导师-琳姐","avatar":"...","title":"...","signature":"..."},
 "scammer_msg":"...","signals":[...],"scammer_state":{"strategy":"tempt","strategy_label":"甜蜜诱惑","mood":48},
 "hp":100,"max_hp":100,"score":0,"feedback":null,"is_over":false,"result":null,"image_dir":"..."}
```

### 5.3 对战响应模型 BattleState

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `battle_id` | string | 会话 UUID |
| `scenario_id` / `scenario_name` / `fraud_type` / `cover` | string | 剧本信息 |
| `round_no` / `total_rounds` | int | 当前轮/总轮（贪婪跳轮时 `round_no` 可直接跳到 7） |
| `round_phase` / `round_title` | string | 当前阶段名/回合标题 |
| `scammer` | object | `{name, avatar, title, signature}` |
| `scammer_msg` | string | 骗子本轮台词 |
| `signals` | object[] | 信号：`{keyword, label, severity∈{high,mid}, explain}` |
| `scammer_state` | object | `{strategy∈{tempt,authority,emotional,threat}, strategy_label, mood}` |
| `hp` / `max_hp` / `score` | int | 防御力/满分/得分 |
| `feedback` | object\|null | 本轮反馈：`{intent, intent_label, rating, rating_label, defense_point, hp_delta, scammer_mood_delta, comment, scanner[]}`；`intent ∈ {alert, expose, refuse, suspect, stall, comply, chat}`，`rating ∈ {S,A,B,C,D,F}` |
| `is_over` | bool | 对局是否结束 |
| `result` | object\|null | 终局：`{type ∈ {win_expose, win_alarm, lose_scammed, give_up}, title, rating∈{S,A,B,C}, rating_label, score, summary[], lessons[{point,rule}], achievement}` |
| `image_dir` | string | 场景图片目录 |

### 5.4 `POST /api/battle/{battle_id}/reply`

**请求体**：`{"text": "..."}`，1–500 字符，拒绝非法 Unicode。

- 200：`BattleState`（推进到下一轮；`feedback` 为本轮判定，`round_no` 递增；触发终局时 `is_over=true` 且 `result` 非空）；
- 404 `{"detail":"对战不存在"}`；
- 400 `{"detail":"对战已经结束"}`；
- 422（空/超长/非法字符）。

**真实反馈示例（敏感信息泄露，`docs/evidence/e2e_local.md`）**：

```json
{"feedback":{"intent":"comply","intent_label":"顺从话术","rating":"F","rating_label":"防线失守",
 "defense_point":0,"hp_delta":-40,"scammer_mood_delta":30,
 "comment":"你亲手交出了敏感信息！立即联系银行挂失止付，并报警处理",
 "scanner":[{"keyword":"理赔专员","label":"身份冒充","severity":"mid","explain":"..."},
            {"keyword":"敏感信息泄露","label":"信息泄露","severity":"high","explain":"..."}]}}
```

**真实终局示例（报警制胜）**：

```json
{"result":{"type":"win_alarm","title":"警灯亮起·联动反诈","rating":"S","rating_label":"反诈卫士",
 "score":25,"summary":["全程零顺从，骗子始终找不到收割机会。","及时报警让骗局止步，..."],
 "lessons":[{"point":"遇到冒充公检法诈骗","rule":"公检法没有所谓安全账户"}],"achievement":"防线无损"}}
```

### 5.5 `POST /api/battle/{battle_id}/abort`

主动中止对战。200 + `BattleState`（`is_over=true`，`result.type="give_up"`，评级 C"止损意识"）；404 不存在。

### 5.6 `DELETE /api/battle/{battle_id}`

清理对局。200 `{"message":"对战已结束"}`；不存在 → 404。

---

## 6. 反诈海龟汤（/api/soup/*）

### 6.1 `GET /api/soup/puzzles`

谜题列表，固定 6 条（不含汤底/线索剧透）。

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `id` / `name` / `description` | string | 谜题 ID（`"1"`–`"6"`）、名称、简介 |
| `icon` / `theme` / `cover` | string | 图标/主题/封面 |
| `tags` / `difficulty` | string[] / string | 标签、难度 |
| `fraud_type` | string | 诈骗类型 |
| `total_clues` | int | 线索总数（均为 10） |
| `tips` | string[] | 反诈提示 |

### 6.2 `POST /api/soup/start`

**请求体**：`{"puzzle_id": "1"}`。响应 `SoupState`（§6.3），`revealed_count=0`、`hints_used=0`、`is_over=false`；非法谜题 → 400 `{"detail":"谜题不存在"}`。

**真实响应（节选）**：

```json
{"session_id":"f85f7c6a-...","puzzle_id":"1","puzzle_name":"消失的退款",
 "fraud_type":"冒充客服退款诈骗","cover":"https://images.unsplash.com/...",
 "soup_surface":["深夜十一点，小陈接到“电商客服”电话：...","...共 5 行汤面..."],
 "revealed_count":0,"total_clues":10,"ask_count":0,"hints_used":0,"is_over":false,"result":null}
```

### 6.3 会话响应模型 SoupState

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `session_id` | string | 会话 UUID |
| `puzzle_id` / `puzzle_name` / `fraud_type` / `cover` | string | 谜题信息 |
| `soup_surface` | string[] | 汤面（5 行） |
| `revealed_count` / `total_clues` | int | 已揭示线索数 / 总数（10） |
| `ask_count` / `hints_used` | int | 已提问次数 / 已用提示数 |
| `is_over` | bool | 是否已揭晓 |
| `result` | object\|null | 揭晓后：`{soup_bottom[], rating, rating_label, score, revealed_count, total_clues, ask_count, hints_used, missed_clues[{answer, answer_text}], lessons[{point, rule}]}`；评级 `S`名侦探/`A`资深警探/`B`反诈民警/`C`见习警员/`D`热心市民 |

### 6.4 `POST /api/soup/{session_id}/ask`

**请求体**：`{"text": "..."}`，1–200 字符，拒绝非法 Unicode。

**响应**（AskResult）：

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `answer` | string | `yes` / `no` / `irrelevant`（无关）/ `repeat`（已问过） |
| `reply` | string | 主持人回复 |
| `clue` | object\|null | 命中线索时：`{id, answer, answer_text}` |
| `revealed_count` / `total_clues` | int | 线索进度 |
| `ask_count` / `hints_used` | int | 计数 |

**错误**：404 `{"detail":"解谜会话不存在"}`；400 `{"detail":"本局已揭晓汤底，请重新开始"}`；409 `{"detail":"请求处理中，请稍候再试"}`（并发保护）；422（空/超长）。

### 6.5 `POST /api/soup/{session_id}/hint`

获取方向性提示（每局 3 条，影响最终评级）。响应：`{hint, hints_used, remaining, exhausted}`。用尽后再请求：`remaining=0, exhausted=true` 且不报错。错误同 6.4（404/400/409）。

### 6.6 `POST /api/soup/{session_id}/reveal`

揭晓汤底并结算。200 + `SoupState`（`is_over=true`、`result` 非空）；重复揭晓/揭晓后提问 → 400；会话不存在 → 404。揭晓后可用 `DELETE` 清理。

### 6.7 `DELETE /api/soup/{session_id}`

退出解谜并清理会话。200 `{"message":"解谜已结束"}`；不存在 → 404。

---

## 7. 反诈知识库（/api/knowledge/*）

### 7.1 `GET /api/knowledge/topics`

主题卡片列表，固定 10 条。

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `id` | string | 主题 ID（如 `brushing_rebate`） |
| `name` / `tagline` | string | 名称/一句话简介 |
| `summary` | string | 摘要（前端"按名称/摘要搜索"使用；B 组已修复原缺失问题） |
| `icon` / `difficulty` | string | 图标类名/难度 |
| `quiz_count` | int | 该主题题库数（每主题 3 题） |

**真实响应（节选）**：`{"topics":[{"id":"brushing_rebate","name":"刷单返利","icon":"bi-cash-coin","tagline":"小额返利是鱼饵，大额垫付是收割。","summary":"骗子以“动动手指日赚数百”的兼职为饵，...","difficulty":"★★☆","quiz_count":3}, ... 共 10 条]}`

### 7.2 `GET /api/knowledge/topics/{topic_id}`

主题详情。

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `id` / `name` / `icon` / `tagline` / `difficulty` | string | 基本信息 |
| `summary` | string | 摘要 |
| `tactics` | string[] | 套路分步拆解 |
| `scripts` | string[] | 典型话术 |
| `signals` | string[] | 识别信号 |
| `rules` | string[] | 防骗法则 |
| `case_study` | object | `{title, story, analysis}` 真实案例剖析 |
| `related_topic_ids` | string[] | 相关主题 |

不存在 → 404 `{"detail":"该主题不存在"}`。

### 7.3 `GET /api/knowledge/quiz`

随机抽题（不含答案与解析，防泄题）。

| 查询参数 | 类型 | 默认 | 约束 |
| --- | --- | --- | --- |
| `count` | int | 5 | 1–20；越界 → 422 |
| `topic_id` | string | 无 | 可选，最长 64；不存在 → 404 `{"detail":"该主题不存在"}` |

**响应**：`{"questions":[{qid, topic_id, question, options[]}]}`（不重复抽取；该主题题不足时返回实际题数，如 `brushing_rebate` 仅 3 题）。

### 7.4 `POST /api/knowledge/quiz/submit`

交卷判分。

**请求体**：

| 字段 | 类型 | 必填 | 约束 |
| --- | --- | --- | --- |
| `answers` | object[] | 是 | 1–20 条；超过 → 422（防响应放大） |
| `answers[].qid` | string | 是 | 1–64 字符；未知 qid → 400 `{"detail":"题目不存在: <qid>"}` |
| `answers[].choice` | int\|null | 否 | 选项下标（0 起）；`null` 表示未作答 |

**响应 GradeResult**：

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `total` | int | 判分题数 |
| `correct_count` | int | 答对数 |
| `accuracy` | int | 正确率（0–100 整数百分比） |
| `rating` | string | ≥90 反诈专家 / ≥70 反诈达人 / ≥50 初窥门径 / 其余 防诈新兵 |
| `review` | object[] | 逐题复盘：`{qid, question, options[], your_choice, correct_index, correct, explanation, topic_id}` |

**真实响应（节选，全对）**：`{"total":5,"correct_count":5,"accuracy":100,"rating":"反诈专家","review":[...]}`；全错 0 分"防诈新兵"；3 对 1 错 1 未答 → `correct_count=3, accuracy=60, rating="初窥门径"`。

---

## 8. 接口总表（与 `docs/evidence/openapi.json` 一致）

| # | 方法 | 路径 | 说明 | 生产模式 |
| --- | --- | --- | --- | --- |
| 1 | GET | `/api/health` | 健康检查 | 可用 |
| 2 | GET | `/api/scenarios` | 剧场场景列表 | 可用 |
| 3 | POST | `/api/game/start` | 开始剧场对局 | 可用 |
| 4 | GET | `/api/game/{game_id}/node` | 读取当前节点 | 可用 |
| 5 | POST | `/api/game/{game_id}/advance` | 推进 auto 节点 | 可用 |
| 6 | POST | `/api/game/{game_id}/choice` | 提交选择（含"报警"） | 可用 |
| 7 | DELETE | `/api/game/{game_id}` | 结束对局 | 可用 |
| 8 | GET | `/api/games` | 调试：列出全部剧场会话 | **关闭（404）** |
| 9 | GET | `/api/battle/scenarios` | 实战营剧本列表 | 可用 |
| 10 | POST | `/api/battle/start` | 开始对战 | 可用 |
| 11 | POST | `/api/battle/{battle_id}/reply` | 发送回复并推进回合 | 可用 |
| 12 | POST | `/api/battle/{battle_id}/abort` | 主动中止 | 可用 |
| 13 | DELETE | `/api/battle/{battle_id}` | 清理对战 | 可用 |
| 14 | GET | `/api/soup/puzzles` | 海龟汤谜题列表 | 可用 |
| 15 | POST | `/api/soup/start` | 开始解谜 | 可用 |
| 16 | POST | `/api/soup/{session_id}/ask` | 自由提问 | 可用 |
| 17 | POST | `/api/soup/{session_id}/hint` | 获取提示 | 可用 |
| 18 | POST | `/api/soup/{session_id}/reveal` | 揭晓汤底/结算 | 可用 |
| 19 | DELETE | `/api/soup/{session_id}` | 退出解谜 | 可用 |
| 20 | GET | `/api/knowledge/topics` | 知识库主题列表 | 可用 |
| 21 | GET | `/api/knowledge/topics/{topic_id}` | 主题详情 | 可用 |
| 22 | GET | `/api/knowledge/quiz` | 抽题 | 可用 |
| 23 | POST | `/api/knowledge/quiz/submit` | 交卷判分 | 可用 |
| — | GET | `/docs`、`/redoc`、`/openapi.json` | API 文档 | **关闭（404）** |

> `docs/evidence/openapi.json` 是本地 **development** 模式导出的快照（因此含 `/api/games`）；production 模式关闭该路由，如需完整 schema 请本地以 development 模式启动后访问 `/openapi.json`。

---

## 9. 调用示例

```bash
# 健康检查
curl -s https://searches-alleged-stay-zshops.trycloudflare.com/api/health

# 剧场：开始 → 推进/选择 → 读节点 → 结束
curl -s -X POST http://127.0.0.1:8000/api/game/start \
  -H "Content-Type: application/json" \
  -d '{"name":"测试员","gender":"1","identity":"2","scenario_id":"3"}'
curl -s -X POST http://127.0.0.1:8000/api/game/<game_id>/advance
curl -s -X POST http://127.0.0.1:8000/api/game/<game_id>/choice \
  -H "Content-Type: application/json" -d '{"choice":"3"}'
curl -s -X DELETE http://127.0.0.1:8000/api/game/<game_id>

# 实战营：开始 → 回复 → 中止
curl -s -X POST http://127.0.0.1:8000/api/battle/start \
  -H "Content-Type: application/json" -d '{"scenario_id":"1","player_name":"测试者"}'
curl -s -X POST http://127.0.0.1:8000/api/battle/<battle_id>/reply \
  -H "Content-Type: application/json" -d '{"text":"我要报警，你们是骗子"}'

# 海龟汤：开始 → 提问 → 提示 → 揭晓 → 退出
curl -s -X POST http://127.0.0.1:8000/api/soup/start \
  -H "Content-Type: application/json" -d '{"puzzle_id":"1"}'
curl -s -X POST http://127.0.0.1:8000/api/soup/<session_id>/ask \
  -H "Content-Type: application/json" -d '{"text":"是不是和「订单信息」有关？"}'
curl -s -X POST http://127.0.0.1:8000/api/soup/<session_id>/hint
curl -s -X POST http://127.0.0.1:8000/api/soup/<session_id>/reveal
curl -s -X DELETE http://127.0.0.1:8000/api/soup/<session_id>

# 知识库：列表 → 详情 → 抽题 → 交卷
curl -s http://127.0.0.1:8000/api/knowledge/topics
curl -s http://127.0.0.1:8000/api/knowledge/topics/brushing_rebate
curl -s "http://127.0.0.1:8000/api/knowledge/quiz?count=5"
curl -s -X POST http://127.0.0.1:8000/api/knowledge/quiz/submit \
  -H "Content-Type: application/json" \
  -d '{"answers":[{"qid":"q_aiface_03","choice":1}]}'
```

---

> 说明：本文档字段与约束均来自当前源码（`api.py`、`battle/router.py`、`soup/router.py`、`knowledge/router.py`、各模块 `engine.py`）与真实响应证据；如需完整机器可读 schema，可在本地 `development` 模式启动后访问 `/openapi.json`（快照见 [`docs/evidence/openapi.json`](evidence/openapi.json)）。生产模式出于安全考虑关闭文档接口，属预期行为。
