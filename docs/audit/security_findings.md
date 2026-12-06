# 《反诈方舟》B 组后端安全审计报告

- **审计对象**：`fanzha-ark` 仓库后端（FastAPI）：`theater-module/anti-fraud-game/` 下 `api.py`、`battle/`、`soup/`、`knowledge/`、`core/`
- **代码基线**：`main` 分支，HEAD = `ec85032b35c333adb06efd1d0772d67ea01ce361`（工作区审计开始时仅有 `battle/engine.py`、`battle/intent.py` 两个兼容性修改）
- **运行实例**：`http://127.0.0.1:8000`（审计期间未重启、未杀进程、未占用 8000 端口；探测仅用只读 GET/少量自建会话）
- **审计时间**：2026-12-06 11:56 – 12:04（UTC+8）
- **审计人**：B 组后端安全审计员（子代理 `security-auditor`）
- **报告快照时间**：2026-12-06 12:02:28（此后并发改动可能继续变化，见 §0.2）

> 结论先行：**未发现泄露的凭证/密钥**（工作区 87 个文本文件 + 全部 54 个提交的 diff 扫描均 0 命中，无 `.env`/私钥/云凭证/GitHub token）。共记录 **P0=0、P1=2、P2=6、P3=10**。其中两条 P1 均与「当前公网部署形态」有关（公网隧道以 `development` 模式运行 + 会话无鉴权可被枚举/接管），需要部署方立即按 §8.3 处理。审计期间另一组并发提交了大量加固代码（`config.py` / `middleware.py` / `capacity.py` / 部署脚本 / 前端 API 配置），本报告同时标注「基线状态」与「12:00 加固后复测状态」，避免与其它审计员结论冲突。

---

## 0. 审计范围、方法与期间并发变更

### 0.1 方法与边界

- **只读审计**：只允许写入本文件 `_audit/security_findings.md`；未修改任何源代码、配置、数据；**未执行 `git commit`**。
- **真实探测**：用 venv 内 `httpx`（Python 3.10.11）对 `127.0.0.1:8000` 发起真实 HTTP 请求（约 90 个用例），并对仓库中配置的公网隧道地址做只读验证。
- **限流/并发压测未做**：按分工（限流/并发测试留给主协调者），仅顺序创建了少量会话用于取证，全部自建会话已 `DELETE`/`abort` 清理，未删除任何非本审计创建的会话。
- **静态扫描**：`git ls-files`、`git log --all -p`（54 commits）、`git check-ignore`、`git config --list --show-origin`、`pip list`、源码人工审阅、前端渲染 sink 检索。

### 0.2 审计期间并发变更（重要，非本审计所为）

审计窗口内另一组同事在工作区并发写入了「安全加固 + 部署」变更，导致运行实例在 **11:59:47 左右被重启并加载了未提交代码**（证据：`/api/health` 在 12:00:26 返回 `uptime_seconds=39`；重启前 12:00 之前的探测无该接口与安全响应头）。因此本报告分两个状态：

| 状态 | 时间 | 代码 | 说明 |
|---|---|---|---|
| **T0 基线** | 11:57–11:59 | HEAD `ec85032` + 2 个兼容性修改 | 旧实例；§3–§7 中标「基线」的真实探测结果 |
| **T1 加固后** | 12:00 起 | 工作区未提交：`api.py` 改写、新增 `config.py` / `middleware.py` / `capacity.py` / `requirements.txt` / `deploy/*` / `scripts/*` / 根目录 `api-config.js` / 前端 `api.js` 等 | 已复测；§9 给出复核意见 |

> **给主协调者**：其他审计员若在 12:00 后复测，会看到 CORS 白名单、请求体上限、安全响应头、限流等已生效，与本报告 T0 结果不同；请以「T0=基线问题、T1=修复后残留」合并结论。另：**T1 加固代码全部尚未提交（`git status` 为 `M`/`??`）**，未经过本审计的完整回归，提交前建议由独立成员复核。

---

## 1. 密钥/凭证扫描（任务要求项 1）

### 1.1 实际执行的命令

```powershell
git ls-files                                   # 追踪文件清单
git log --all --name-only --diff-filter=A      # 历史新增文件（找 .env / *.pem / id_rsa）
git log --all -p --no-color --unified=0        # 全部分支历史 diff（54 commits）
git grep -n -E "logging|logger|print\(|eval\(|exec\(|pickle|subprocess|os\.system|requests\.|httpx|sqlite|shelve|open\("
git stash list; git for-each-ref; git ls-files --error-unmatch ...
git config --list --show-origin                # 检查 remote URL 是否内嵌账号口令
# 自写扫描脚本（只输出 类型/文件:行号/掩码片段，不落完整值）：
python C:\Users\12839\AppData\Local\Temp\fz_audit_scan.py
```

扫描模式（工作区 + git 历史同一套规则，命中值全部掩码处理）：
`-----BEGIN *PRIVATE KEY-----`、`ghp_/github_pat_/gho_`、`AKIA[0-9A-Z]{16}`、`sk-*`、`sk_live_/pk_live_`、`AIza*`、`xox[baprs]-*`、JWT 形态 `eyJ.*.*`、`(api_key|secret|token|password|passwd|pwd)\s*[:=]\s*"..."`、`DATABASE_URL/SECRET_KEY/AWS_SECRET_ACCESS_KEY/...`、`mongodb|postgres|mysql|redis|amqp://user:pass@`、`.env`、`*.pem/*.key/*.p12/id_rsa`。

### 1.2 真实结果

```json
{
 "workspace_files_scanned": 87,
 "workspace_hits": [],
 "history_hits": [],
 "paths": {
  "tracked_secret_like": [],
  "has_env_ignored": ".gitignore:35:.env\t.env",
  "has_env_example_ignored": ".gitignore:37:!.env.example\t.env.example",
  "env_files_in_history": [],
  "stash": "",
  "refs": ["refs/heads/main", "refs/remotes/origin/HEAD", "refs/remotes/origin/main"],
  "commit_count": "54"
 }
}
```

- `git ls-files` 中无 `.env` / `*.pem` / `*.key` / `id_rsa` / `.github/workflows`；`.github` 目录不存在；仓库无 CI 配置。
- 全部 54 个提交的 diff 中未出现私钥、云 AK、GitHub token、OpenAI 风格 key、带口令的连接串。
- `git config` 中 remote URL 无内嵌账号口令；无 stash、无其它 ref。
- 工作区 `.venv` 内唯一类似文件是 `certifi/cacert.pem`（CA 证书公钥包）与 pip 自带的证书，均非私钥/凭证——不构成泄露。
- **未发现泄露凭证。**
- 说明：GitHub Actions/`.env` 等「历史中曾删除」的情况已由 `--diff-filter=A` 新增文件扫描覆盖（无命中）；二进制图片资源未做熵扫描（风险低）。

### 1.3 扫描中发现的「非凭证但值得注意」项

| 位置 | 内容类型 | 说明 |
|---|---|---|
| `theater-module/anti-fraud-game/.env.example:1-38`（并发新增） | 环境变量示例 | 全部为占位/默认值（`APP_ENV=development`、`CORS_ORIGINS=...`），**不含真实密钥**；文件头已注明「生产环境不要提交真实密钥」 |
| `api-config.js:23`（并发新增） | 公网 API 地址常量 | `DEPLOYED_API_BASE = 'https://searches-alleged-stay-zshops.trycloudflare.com'` 是**公开的临时隧道地址，不是凭证**；但它是当前公网暴露面的入口，见 §8 / P1-01 |
| `.gitignore`（基线，29 行） | 忽略规则 | **基线未覆盖 `.env` / `*.pem` / `*.key`**（P2-06）；并发改动后已加入 `.env`、`.env.*`、`!.env.example`（`_audit/` 也已忽略），复测已修复 |

---

## 2. 输入校验（任务要求项 2）

审计基线数据模型：`api.py:81-89`、`battle/router.py:17-28`、`soup/router.py:20-30`、`knowledge/router.py:32-35`；下面均为**真实探测**（T0 旧实例）结果。

| # | 入口/字段 | 约束（基线代码） | 实际探测 | 结论 |
|---|---|---|---|---|
| 2-1 | theater `UserInfo.name`（`api.py:81-85`，校验在 `api.py:187-188`） | 仅 `2 <= len <= 4` | `"abc"`、`"<b>"`、`"a\nb"`、`"😀😀"` 全部 **200 通过**；`"a"`/`"abcdefgh"` → 400 | **未按错误文案「2-4 个汉字」校验字符集**；CLI 端 `core/user_manager.py:26` 反而有严格汉字校验。P3-01 |
| 2-2 | `UserInfo.name` 超长 | 无 `Field` 上限 | 100KB 请求体可被解析，随后被手工长度检查 400（`{"detail":"姓名必须是2-4个汉字"}`）；无请求体上限时大 body 直达 JSON 解析器 | 基线 P2-03；T1 64KB body 上限已拦截 |
| 2-3 | `UserInfo.scenario_id`（`api.py:85,193`） | dict 成员白名单 | `"../../etc/passwd"` → 400；非法 → 400 | 合格（无路径拼接） |
| 2-4 | `UserInfo.extra`（未知字段） | Pydantic 默认忽略 | 传 `"is_admin": true` → **200 忽略** | P3-02（建议 `extra="forbid"`） |
| 2-5 | theater `Choice.choice`（`api.py:88-89`） | 无长度约束 | 100KB 字符串 → 400「选择必须是数字」；`"99"` → 400「选择无效」 | 可用但建议 `max_length`（P3） |
| 2-6 | battle `StartRequest.player_name`（`battle/router.py:21`） | `min_length=1, max_length=10` | 100KB → **422**，且响应体 **100152 字节**（Pydantic 原样回显 `input`）；空串 → 422 | 有上限但**错误回显输入**，基线可被用作放大；P2-03 |
| 2-7 | battle `ReplyRequest.text`（`battle/router.py:27`） | 1–500 | 100KB → 422，响应 **100147 字节**（回显） | 同上 |
| 2-8 | soup `AskRequest.text`（`soup/router.py:29`） | 1–200 | 100KB → 422，响应 **100147 字节**；合法提问正常 | 同上 |
| 2-9 | soup `StartRequest.puzzle_id`（`soup/router.py:20-24`） | 无长度限制 | 100KB → 400「谜题不存在」（body 已被解析） | 基线 P2-03 |
| 2-10 | knowledge `SubmitRequest.answers`（`knowledge/router.py:32-35`） | `Field(min_length=1)`，**无 max_length**；`AnswerInput.qid` 无长度、`choice` 无范围 | 2000 条重复答案一次提交 → **200**，响应 **812080 字节**（放大 ~13x，耗时 19ms）；qid=100KB → 400 回显；`choice=10^12` → 200（判错）；`choice=true` → 200（布尔被宽松转 int） | **无上限列表 + 全量回显**，P2-04；T1 后 64KB body 限制内仍可 1600 条 → 响应 729680 字节（11.4x） |
| 2-11 | knowledge `GET /quiz?count=`（`knowledge/router.py:57-66`） | `Query(ge=1, le=20)` | 0/21/-5/abc → 422 | 合格 |
| 2-12 | soup 会话内 `asked_texts`（`soup/engine.py:138,296-392`） | 每次提问 append 归一化文本（≤200 字符），**无提问次数上限** | 代码审阅确认 | 单会话内存线性增长；30min TTL + 限流缓解，P3 |

**最小修复建议**：
- `UserInfo.name: str = Field(min_length=2, max_length=4, pattern=r"^[\u4e00-\u9fff]{2,4}$")`，或复用 CLI 的汉字校验逻辑；
- `answers: list[AnswerInput] = Field(min_length=1, max_length=20)`、`AnswerInput.qid: str = Field(max_length=32)`、`choice: int | None = Field(default=None, ge=0, le=3)`；
- 统一开启 `ConfigDict(extra="forbid")`；
- 全局请求体上限（T1 已加 64KB）之外，仍建议对 `422` 的 `input` 回显做截断（FastAPI 默认行为，可自定义 `RequestValidationError` handler 去掉 input）。

---

## 3. 异常处理与信息泄露（任务要求项 3）

### 3.1 实际执行的探测（T0 旧实例，真实状态码）

| 用例 | 请求 | 状态码 | 响应片段/说明 |
|---|---|---|---|
| 非法 JSON | `POST /api/game/start`，body `{"name": "abc",` | **422** | `{"detail":[{"type":"json_invalid",...,"msg":"JSON decode error"...}]}`，无堆栈 |
| 空 body | 同上 body 空 | **422** | `missing / Field required` |
| 非 UTF-8 | body `\xff\xfe\x00\x81` | **422** | `json_invalid`，连接正常 |
| 错误 Content-Type | 合法 JSON + `text/plain` | **422** | `model_attributes_type`；说明按 JSON 解析但类型不符，无 500 |
| 缺字段 / 类型错 / null | 3 组 | **422** | Pydantic 明细（`loc/type/msg/input`），暴露 schema 细节（P3-03） |
| 不存在 game/battle/soup/topic | 各 1 组 | **404** | 中文 detail（如 `{"detail":"游戏不存在"}`），无内部路径 |
| 未知路径 | `GET /api/nope` | **404** | `{"detail":"Not Found"}` |
| 错误方法 | `GET /api/game/start`、`PUT /api/scenarios`、`DELETE /api/games` | **405** | 带 `Allow: POST/GET` 头 |
| 尾斜杠 | `GET /api/knowledge/topics/` | **307** | `Location: http://127.0.0.1:8000/api/knowledge/topics` |
| 超长路径参数 | game_id 1000/8000 字符 | **404** | 无异常 |
| URL 编码 NUL | `/api/game/%00/node` | **404** | 无异常 |
| 非法百分号编码 | `/api/game/%zz/node` | **连接被服务端重置**（httpx ReadError，WinError 10054） | uvicorn/h11 层拒绝畸形请求，属预期，非漏洞 |
| 文档 | `/docs`、`/redoc`、`/openapi.json`、`/docs/oauth2-redirect` | **全部 200** | `openapi.json` 22865 字节，完整泄露 22 条路由与全部模型（P1-01/P2-05） |
| 触发未捕获异常（孤立代理项 lone surrogate） | `POST /api/game/start` body `{"name":"\ud800\ud800",...}`；`POST /api/knowledge/quiz/submit` qid=`\ud800`；`POST /api/soup/.../ask` text=`\ud800` | **3 个用例均 500**，响应体 `Internal Server Error`（21 字节） | **未泄露 traceback / 内部路径**（Good）；根因是 JSON→Python 字符串含孤立代理项，最终 JSON 序列化 `UnicodeEncodeError`。属输入校验缺口 + 可刷日志的 500（P2-05） |
| T1 加固后同一 lone surrogate 用例 | 同上 qid 用例 | **500**，响应 `{"detail":"服务器内部错误，请稍后重试","request_id":"3be1fb01-..."}` | 统一兜底 500，无堆栈泄露（信息泄露已修复；异常路径仍在） |

**关键结论**：**500 响应本身不泄露 traceback 或内部路径**（无论基线还是 T1）；主要信息泄露面是 **`/openapi.json` + `/docs` 的完整 schema 公开**与 `422` 的 `input` 回显（P3），以及可被远程触发的 500（日志噪声/健壮性）。T1 的 `middleware.py:106-156` 已把未捕获异常统一为 JSON 500（不泄露内部信息），但**根因未修**（应对输入做 `str` 合法性/长度校验，或在入口拒绝代理项）。

---

## 4. 资源滥用与无鉴权（任务要求项 4）

### 4.1 会话无任何鉴权/授权（基线 + T1 均存在）

- 所有接口均为匿名：`api.py:208-299`、`battle/router.py:61-107`、`soup/router.py:47-108`、`knowledge/router.py:41-75` 无任何认证依赖（无 `Depends`/token/cookie）。
- **`GET /api/games` 会列出全部内存会话的 `game_id`**（基线 `api.py:281-290`；T1 仅 production 下不注册：`api.py` 新 336-348、`config.py:94`）。
- 真实 IDOR 取证（**均为本审计自建测试会话，非他人数据**）：

```
POST /api/game/start → 200（会话 A id=A…）
POST /api/game/start → 200（会话 B id=B…）
GET  /api/games      → 200，返回 A、B 两个 game_id
GET  /api/game/<B>/node          → 200（未鉴权读取）
POST /api/game/<B>/advance       → 200（未鉴权推进）
POST /api/game/<B>/choice {"choice":"1"} → 200（未鉴权提交选择）
DELETE /api/game/<B>             → 200 {"message":"游戏已结束"}（未鉴权删除）
```

- **公网实测（12:03，经仓库 `api-config.js` 中配置的隧道地址）**：

```
GET https://searches-alleged-stay-zshops.trycloudflare.com/api/health   → 200 {"env":"development",...}
GET https://…/api/games        → 200，且能列出本地新建的会话（跨公网枚举成功）
GET https://…/api/game/<id>/node → 200
DELETE https://…/api/game/<id>   → 200（可跨公网删除会话）
```

→ 当前公网实例（T1）以 **`APP_ENV=development`** 运行，`/api/games` 公开可枚举 + 会话操作无所有权校验，构成 **P1-01 / P1-02**。影响：任何人可枚举、接管（推进/提交选择/删除）他人对局；因仅昵称与游戏进度、无账号与持久化数据，影响以完整性/可用性为主，但公网环境下应视为必须修复项。

### 4.2 TTL 与容量

- 基线：`api.py:31-53` 有 30 分钟 TTL + 5 分钟清理循环（theater/battle/soup 三套会话均被清理，`battle/engine.py:294-302`、`soup/engine.py:483-491`）；清理任务用已废弃的 `@app.on_event`（P3，T1 已改 `lifespan`）。
- **基线无任何建局配额/速率限制**：顺序创建 25 个 theater 会话全部 200，`GET /api/games` 随即可见（实测）；无限速、无 `MAX_SESSIONS`。
- T1 已加：`capacity.py:37-40`（总量 2000，`config.py:83`）+ `middleware.py:208-252`（令牌桶：普通 600/min、建局 30/min，`config.py:85-88`）+ `middleware.py:159-205`（64KB body）。**未做限流压测**（按分工留给主协调者）。
- 残留：多 uvicorn worker 时每进程独立计数；隧道后未开 `TRUST_PROXY_HEADERS` 时所有公网用户共享 `127.0.0.1` 桶（集体限流/自 DoS）；`asked_texts` 无提问次数上限。均为 P3。

---

## 5. 日志与隐私（任务要求项 5）

- 后端**没有**任何 `logging`/`print` 记录玩家姓名或自由文本：全仓 grep `logging|logger` 仅命中并发新增 `middleware.py:26,146,234`（只记录 `request_id/method/path/traceback`，**不记录 body**）；业务代码（`api.py`/`battle`/`soup`/`knowledge`/`core` 新增部分）无日志调用；`core/*` 中的 `print` 仅 CLI 模式使用。
- **uvicorn access log**（运行实例由 `uvicorn api:app` 启动，默认开 access log）：格式为 `client_addr:port - "METHOD /path?query HTTP/1.1" status`。会记录 URL 中的 `game_id/battle_id/session_id`；**不会**记录 `name`/`choice`/`text`（都在 body），故姓名与玩家自由文本不会进日志。T1 加固代码的 `logger.exception` 也不记录 body（`middleware.py:111-112` 注释与实现一致）。
- 当前公网实例未信任转发头（`TRUST_PROXY_HEADERS=0`），隧道流量在日志中统一显示 `127.0.0.1`：好处是真实 IP 不入日志，坏处是真实客户端 IP 不可追溯、限流按单一 IP 共享。
- 隐私风险点（低）：`api.py:118` 等把玩家姓名写入 30 分钟内存会话；`422` 响应会回显用户输入（非日志）；前端 `api-config.js:66` `console.info` 打印 API base（无敏感信息）。
- 结论：**日志未记录玩家自由文本/姓名**；无需改动，若未来加反代并开启 `TRUST_PROXY_HEADERS`，应同时补充隐私声明与日志保留策略（P3）。

---

## 6. CORS / 安全响应头 / 公网部署（任务要求项 6）

### 6.1 CORS（基线 → T1）

| 状态 | 实测 |
|---|---|
| **T0 基线** `api.py:20-25`：`allow_origins=["*"]`、`allow_methods=["*"]`、`allow_headers=["*"]` | `OPTIONS /api/game/start`（`Origin: https://evil.example`）→ **200**，响应头 `access-control-allow-origin: *`、`access-control-allow-methods: DELETE, GET, HEAD, OPTIONS, PATCH, POST, PUT, QUERY`、`access-control-allow-headers: content-type`；普通 GET 带任意 Origin 也回 `ACAO: *`。即任意站点可跨域读取 API 响应并触发状态变更请求（结合 §4 会话可枚举 → 组合风险） |
| **T1 加固后** `config.py:72-79` + `api.py:78-86`：白名单 + 正则 | `Origin: https://evil.example` 的预检 → **400 `Disallowed CORS origin`**；`Origin: http://localhost:5500` 预检 → **200** 且 `access-control-allow-origin: http://localhost:5500`；恶意 Origin 的普通 GET 响应**不含** `ACAO`（浏览器不可读）。**已修复** |

### 6.2 安全响应头（基线缺失 → T1 部分补充）

- **T0 基线**：`/api/scenarios`、`/docs` 响应仅有 `content-type` 与 `server: uvicorn`；**无** `X-Content-Type-Options` / `X-Frame-Options` / `CSP` / `HSTS` / `Referrer-Policy`。
- **T1**：实测已有 `X-Request-ID`、`X-Content-Type-Options: nosniff`、`X-Frame-Options: DENY`、`Referrer-Policy: no-referrer`、`Permissions-Policy`、`Cache-Control: no-store`（`middleware.py:129-141`）。
- 仍缺：`Strict-Transport-Security`（HTTPS 反代后应加）、`Content-Security-Policy`（`/docs` 页面引用外部 CDN，见 §8；生产建议关闭文档即可）；`server: uvicorn` 版本/组件指纹（低）。P3。

### 6.3 公网部署现状（P1 核心证据）

- 仓库并发新增 `api-config.js:23` 写死当前公网隧道 `https://searches-alleged-stay-zshops.trycloudflare.com`；实测 12:03 该地址**在线**且为**同一个本地实例**。
- 实测公网响应：
  - `GET /api/health` → 200 `{"status":"ok","service":"fanzha-ark-api","version":"1.0.0","env":"development","uptime_seconds":102,...}`
  - `GET /docs` → 200；`GET /openapi.json` → 200（23202 字节，22 条路由）；`GET /api/games` → 200（可枚举会话，且跨公网可读取/删除，见 §4.1）。
- 根因：`scripts/start_backend.ps1:11` 的 `-AppEnv` **默认 `development`**，当前实例未带 `-AppEnv production`；`config.py:64` 同样默认 `development`，`.env.example:5-6` 也以 development 为默认。加固代码本身在 production 下会关闭 `/docs`、`/redoc`、`/api/games`（`config.py:93-94`），但**依赖部署者记得设置**。
- 公网隧道由第三方 Cloudflare Quick Tunnel 提供（TLS 终止在外部），无鉴权、地址临时；作为课堂演示可接受，但**不应在 development 模式下对外**。修复：用 `pwsh -File scripts/start_backend.ps1 -AppEnv production -TrustProxyHeaders` 重启并复核 `/api/games`、`/docs` 返回 404；隧道地址变化后同步 `api-config.js`。
- 部署配置审查（并发新增）：`deploy/render.yaml:16,22-25`（`APP_ENV=production`、`TRUST_PROXY_HEADERS=1`、`CORS_ORIGINS`）、`deploy/Dockerfile:6,10,26-27`（production、`--forwarded-allow-ips="*"`）、`Procfile:1`（`--proxy-headers --forwarded-allow-ips="*"`）。注意 `--forwarded-allow-ips="*"` 仅当**前置反代是唯一入口**时安全；`deploy/Dockerfile` 未创建非 root 用户（P3）。

---

## 7. 依赖安全（任务要求项 7）

- **基线（HEAD `ec85032`）**：仓库内**没有任何** `requirements*.txt` / `pyproject.toml` / `Pipfile` / `poetry.lock`（`git ls-files` 为空，工作区非 venv 目录也无）；依赖只能靠本机 `.venv` 复现 → P2（可复现性/供应链），已记录。
- **实测环境**（`.venv`，未联网安装）：

```
Python 3.10.11
fastapi 0.162.5   uvicorn 0.54.0   pydantic 2.14.4   pydantic_core 2.50.5
starlette 1.7.0   httpx 0.29.0     anyio 4.16.0     h11 0.16.0
pytest 9.2.0      pytest/playwright 1.65.3 (仅测试)
pip 26.3 / setuptools 65.5.0
pip check → No broken requirements found.
```

- **T1 并发新增**：`theater-module/anti-fraud-game/requirements.txt:5-9` 使用范围约束（`fastapi>=0.115,<1.0`、`uvicorn>=0.30,<1.0`、`pydantic>=2.7,<3.0`、`typing-extensions>=4.9`），**未精确锁定**；`requirements-dev.txt:1-8` 同样未锁定。→ 供应侧残留 P3（建议 `pip freeze`/`uv lock` 生成哈希锁，并在 CI 使用 `--require-hashes`）。
- 未联网核验 CVE（按任务要求不联网装包）；从版本看均为较新版本，`pip check` 无冲突。
- 应用无数据库/外部服务依赖（`deploy/README.md:3`），外部攻击面较小。

---

## 8. 风险清单（P0–P3）

> 标注说明：`[T0]` = HEAD 基线存在且已实测；`[T1残留]` = 12:00 加固后复测仍存在；`[已缓解]` = 加固代码已覆盖，但**未提交、需重启 + production 环境变量验证**。
> 行号：`[T0]` 指 HEAD；`[T1]` 指 12:02 工作区快照（未提交）。

### 8.1 P0（严重，需立即修复）

**无。** 未发现真实凭证泄露、远程代码执行、SQL/命令注入、认证绕过导致敏感数据泄露等 P0 问题。

### 8.2 P1（高）

| ID | 风险 | 位置 | 影响 | 最小修复 |
|---|---|---|---|---|
| **P1-01** | **公网实例以 development 模式运行，调试接口 + API 文档 + 会话枚举公网可达** | `scripts/start_backend.ps1:11`（默认 `AppEnv=development`）、`config.py:64`、`api-config.js:23`（live 隧道地址）；实测公网 `/api/health` `env=development`、`/docs` `/openapi.json` `/api/games` 均 200 | 任意互联网用户可读全部路由 schema、枚举全部内存会话；配合 P1-02 可接管/删除他人对局；暴露实现细节便于针对性攻击 | 以 `-AppEnv production -TrustProxyHeaders` 重启并以公网复验 `/api/games`、`/docs`、`/openapi.json` 返回 404；把「生产必须 production」写入部署脚本默认或启动检查（development 时拒绝非 loopback 监听） |
| **P1-02** | **会话接口无鉴权/无所有权校验 + `/api/games` 可枚举 game_id（IDOR）** | `[T0] api.py:281-290`（/api/games）、`api.py:208-299`、`battle/router.py:61-107`、`soup/router.py:47-108`；`[T1] api.py` 新 336-348（仅 production 关闭调试路由，但会话操作仍无所有权校验） | 任何人可 `GET/POST/DELETE` 他人会话（已实测本地与公网：读取、advance、choice、DELETE 全部 200），造成对局被篡改/丢失；批量枚举可用于骚扰/自动化滥用 | 创建会话时下发不可枚举的 session ticket（如 HMAC/UUIDv4+服务端持有），会话操作要求 `Authorization`；至少从生产移除 `/api/games` 并对 `game_id/battle_id/session_id` 绑定启动时下发的 secret；若业务确认无需多用户隔离，应在文档明确「仅演示、公网仅静态」并关闭公网写入 |

### 8.3 P2（中）

| ID | 风险 | 位置 | 影响 | 最小修复 |
|---|---|---|---|---|
| **P2-01** | CORS 全开放（`*` + 全方法）[T0] | `[T0] api.py:20-25`；实测 `OPTIONS` evil Origin → `ACAO: *`、`ACAM` 含 DELETE/PATCH | 任意网页可跨域读取 API 响应并驱动状态变更请求；结合会话枚举/无鉴权可跨站接管对局 | `[已缓解]` T1 白名单 + 正则（`config.py:72-79`，实测 evil 预检 400）；**需提交并确保生产设置 `APP_ENV=production` 以关闭调试路由** |
| **P2-02** | 无请求体大小限制（基线）[T0] | 基线无中间件；100KB body 可被解析（`name` 100KB → 400 但已进入解析） | 内存/CPU 消耗、放大攻击面；单请求 100KB 便于脚本滥用 | `[已缓解]` T1 `middleware.py:159-205` + `config.py:89`（64KB，实测 100KB→413）；建议同时给字段加 `max_length` 以便 422 提前拒绝 |
| **P2-03** | `422` 校验错误原样回显超长输入（放大）[T0/T1残留] | `[T0] battle/router.py:21,27`、`soup/router.py:29`；Pydantic 默认错误体；T1 实测 60KB qid → 400 响应 60030 字节 | 服务器把攻击者输入原样放大回传（约 1x；列表类可达 11x 见 P2-04），浪费出口带宽并可被用于反射/日志注入 | 自定义 `RequestValidationError` handler，去掉/截断 `input` 字段；字段加 `max_length` |
| **P2-04** | 知识库判分 `answers` 列表无上限 → 响应放大 DoS [T0/T1残留] | `knowledge/router.py:35`（无 max_length）、`knowledge/engine.py:163-185`（逐条生成 review 并全量返回） | T0 实测 2000 条/812080 字节响应、19ms；T1 64KB body 内仍可 1600 条 → 729680 字节（**放大 11.4x**，65ms）；批量请求可显著消耗 CPU/带宽 | `answers: list[AnswerInput] = Field(min_length=1, max_length=20)`；`qid` 加 `max_length=32`；按 `count` 校验提交数不超过抽题数 |
| **P2-05** | 未捕获异常导致 500（孤立代理项 lone surrogate）[T0/T1残留] | 输入路径 `api.py:187-205`、`knowledge/router.py:69-75`、`soup/router.py:62-72`；根因 JSON 反序列化出代理项后序列化失败 | T0 3 个用例稳定 500；T1 改为统一 JSON 500（无堆栈泄露）但仍是 500，可被远程刷日志/消耗异常处理 | 入口处校验 `str` 可编码性（`value.encode('utf-8')` 捕获）或 `model_config` 拒绝代理项；加 `RequestValidationError` 统一处理；生产 not debug 下不返回堆栈（已是现状） |
| **P2-06** | 无依赖清单 / 未锁定版本 [T0 存在，T1 部分修复] | `[T0]` 无 `requirements*.txt`；`[T1] requirements.txt:5-9` 范围约束 | 环境不可复现、供应链漂移；不同机器行为不一致（老问题） | 生成 `requirements.lock`（`pip freeze`/`uv lock`）、CI 用哈希校验安装；`Dockerfile` 固定基础镜像 digest |

### 8.4 P3（低）

| ID | 风险 | 位置 | 最小修复 |
|---|---|---|---|
| P3-01 | `UserInfo.name` 仅长度校验，非汉字/HTML/换行/emoji 均可入库（实测 200） | `[T0] api.py:81-85,187-188`；对照 CLI `core/user_manager.py:26` | 用 `Field(pattern)` 限制 `^[\u4e00-\u9fff]{2,4}$` |
| P3-02 | 未知字段被静默忽略（`is_admin` 实测 200） | `[T0] api.py:81-89`、各 router 模型 | `ConfigDict(extra="forbid")` |
| P3-03 | `422` 错误暴露字段名/类型/`input` 等 schema 细节 | FastAPI 默认；`openapi.json` 已公开 | 自定义校验错误 handler 输出精简错误 |
| P3-04 | 无 HSTS/CSP；`server: uvicorn` 指纹 | T1 `middleware.py:129-141` 未含 HSTS/CSP；T0 全缺 | HTTPS 反代处加 `Strict-Transport-Security: max-age=31536000; includeSubDomains`；生产关闭 `/docs` 即无需 CSP；或对 docs 加 CSP |
| P3-05 | 宽松类型强转：`choice=true` 被判为 200（bool→int） | `knowledge/router.py:32-35`、`pydantic` 默认 lax 模式 | `Field(strict=True)` 或自定义校验 |
| P3-06 | `GET /api/health` 暴露 `env/version/uptime/session 数` | `[T1] api.py:202-216` | 低敏但建议生产隐藏 `env/version` 或加简单鉴权；健康检查仅返回 `{"status":"ok"}` |
| P3-07 | access log 记录 URL 中的会话 UUID；反代模式开启后记录真实 IP | uvicorn 默认；`middleware.py:92-103` | 业务无需改动；如需隐私合规，配置日志脱敏/保留期 |
| P3-08 | 部署脚本供应链：`cloudflared.exe` 下载未校验哈希；`Dockerfile` 以 root 运行；`--forwarded-allow-ips="*"` 仅安全于受信反代后 | `scripts/start_public_tunnel.ps1:25`、`deploy/Dockerfile:6-27`、`deploy/render.yaml:16`、`Procfile:1` | 下载后校验 SHA256；Dockerfile 增加非 root 用户；仅当有受信反代时使用 `--forwarded-allow-ips` |
| P3-09 | 前端 API 地址可被 `?api=` / localStorage 任意覆盖 | `api-config.js:32-50,59-63` | 演示可接受；生产建议仅允许同源/白名单协议+域名，或移除 query 覆盖 |
| P3-10 | 基线 `/api/games` 返回所有会话（即使不含 user_info，也含全部 game_id/进度）；`/docs` 公开；307 尾斜杠、畸形 `%` 请求被重置 | `[T0] api.py:281-290,293-299`；T1 仅 production 关闭 | 已并入 P1；生产关闭调试路由；反代层对畸形请求返回 400 而非断开 |

**统计**：P0 = 0；P1 = 2；P2 = 6；P3 = 10。

---

## 9. 对并发加固代码（T1，未提交）的复核意见

以下为读代码/复测后对另一组同事并发写下的加固实现的提醒（**不是本审计的成果**，也未经完整回归）：

1. **有效性已被复测确认**：CORS 白名单（evil 预检 400）、body 64KB 上限（100KB→413）、安全响应头、统一 500 JSON、TTL 任务 `lifespan` 化、`/api/health`、`model_dump()`、`capacity`/限流接入（`api.py:48-94`）。
2. **必须先在 production 环境重启再验收**：当前公网实例仍是 `development`（证据 §6.3），修复代码对 `/docs`、`/api/games` 的关闭**尚未生效**。建议把「启动时若 `APP_ENV!=production` 且监听非 loopback 则拒绝启动/告警」做成启动断言，避免再次发生。
3. **`TRUST_PROXY_HEADERS` 开关是限流正确性的关键**：默认 `0`（`config.py:91`）时，隧道/反代后所有用户共享 `127.0.0.1` 一个令牌桶（30 建局/分钟全站共享）；设为 `1` 又从 `X-Forwarded-For` 取 IP——只有**确认前置反代是唯一入口**时才可开启，否则限流可被伪造头绕过（`middleware.py:92-103`）。
4. **限流为进程内状态**：多 worker/多实例部署时配额不共享，建议文档明确单 worker 或改为共享存储。
5. **`/api/health` 供公网健康检查无鉴权是合理的**，但不要在其返回体暴露敏感配置（当前仅 env/version/计数，可接受）。
6. **提交前**：这些文件均为未提交状态（`?? config.py/middleware.py/capacity.py/requirements*.txt/deploy/*` 等），且 `api.py` 工作区改动与 HEAD 差异较大；建议由独立成员跑一遍 `pytest`（`tests/` 3 个测试文件）＋公网/本机冒烟后再提交。

---

## 10. 不可改动边界与测试清理说明

- [x] 仅写入 `_audit/security_findings.md`；**未修改任何源码/配置/数据**；未 `git commit`/`git add`。
- [x] 未重启、未停止、未占用 8000 端口；未执行任何杀进程命令。（11:59:47 的运行实例重启为**其他并发同事**操作，非本审计行为；本审计仅观察。）
- [x] 未做破坏性操作：所有 IDOR/删除类用例均对**本审计自建**的测试会话执行；未删除他人会话。自建会话清理情况：基线探测创建 32 个 theater 会话 + 3 个 battle 会话，补充探测 2+4 个 theater 会话，公网验证 1 个，均已 `DELETE`/`abort`；写报告时再次 `GET /api/games` 确认仅剩非本审计会话（其他同事测试会话未触碰）。
- [x] 疑似密钥只记录类型/位置，未复制任何凭证值；本报告不含完整 token/密钥。
- [x] 限流/并发压测未做（按分工留给主协调者）；body 100KB/60KB 等大请求为单发验证，未轰炸。

---

## 11. 附录：关键命令与原始证据索引

| 证据 | 命令/位置 | 结果摘要 |
|---|---|---|
| 工作区+历史密钥扫描 | `python %TEMP%\fz_audit_scan.py`（脚本逻辑见 §1.1） | 87 文件 / 54 commits / 0 命中 |
| 接口探测（T0 基线） | `python %TEMP%\fz_audit_probe.py` → `%TEMP%\fz_audit_probe.json`（90 用例） | 状态码/响应体/头全量记录，关键项见 §2–§6 |
| 补充探测（IDOR/放大/公网） | `fz_audit_probe2.py`、`fz_audit_probe3.py` | §4.1、§6.3 数据来源 |
| HEAD 与工作区快照 | `git rev-parse HEAD`、`git status --short --untracked-files=all` | HEAD `ec85032`；12:02 工作区含 11 个 M + 16 个 ??（并发加固/部署文件） |
| 依赖 | `python -m pip list`、`pip check` | §7 表格 |
| 公网 | `GET https://searches-alleged-stay-zshops.trycloudflare.com/{api/health,docs,openapi.json,api/games}` | 200 / 200 / 200 / 200；`env=development` |

> 备注：本报告在 `_audit/` 下与其它审计员文件（`theater_graph.md`、`theater_walk.py`）并存，互不依赖；本文件为 B 组后端安全审计唯一交付物。
