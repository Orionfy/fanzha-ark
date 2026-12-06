# fanzha-ark 反诈训练营 · 闯关剧场 & 话术实战营 & 反诈海龟汤 & 反诈知识库

沉浸式反诈教育互动游戏，通过模拟真实诈骗对话场景，帮助用户识别骗术、提升防骗能力。

> **闯关剧场**：选择驱动，模拟真实诈骗对话，每个选择影响结局。
> **话术实战营**：自由对话攻防（开创性玩法）——没有预设选项，玩家真正打字回复虚拟骗子，系统实时识别回复意图、扫描诈骗信号、评定防御力，在话术心理战中练出反诈本能。
> **反诈海龟汤**：推理还原（开创性玩法）——给出离奇的诈骗案情「汤面」，玩家自由打字提问，主持人只回答「是 / 否 / 无关」，像侦探一样层层剥开骗局真相「汤底」，按线索揭示率评定侦探等级。
> **反诈知识库**：百科 + 自测（新增玩法）——十大诈骗类型的完整档案（套路拆解 / 典型话术 / 识别信号 / 防骗法则 / 真实案例剖析），支持搜索与分类筛选，配套「知识自测挑战」抽题判分、四级防诈称号评级。

## 项目结构

```
fanzha-ark/
├── index.html                      # 主入口页面（反诈训练营）
├── theater.html                    # 闯关剧场页面
├── battle.html                     # 话术实战营页面（自由对话攻防）
├── soup.html                       # 反诈海龟汤页面（推理还原）
├── knowledge.html                  # 反诈知识库页面（百科 + 自测）
├── theater-module/                 # 闯关剧场模块
│   ├── anti-fraud-game/            # 反诈游戏后端（FastAPI）
│   │   ├── api.py                  # API 入口（含 /api/battle/* /api/soup/* /api/knowledge/* 路由 + 会话 TTL 清理）
│   │   ├── core/                   # 游戏核心逻辑（CLI）
│   │   ├── scenarios/              # 9 个诈骗场景节点数据
│   │   ├── endings/                # 各场景结局数据
│   │   ├── battle/                 # 话术实战营后端
│   │   │   ├── scenarios.py        # 5 个对战剧本（刷单/客服/杀猪盘/公检法/裸聊敲诈）
│   │   │   ├── intent.py           # 意图识别 + 信号扫描 + 防御力评分引擎
│   │   │   ├── engine.py           # 对战状态机（HP/心态/评级/结局）
│   │   │   └── router.py           # /api/battle/* 路由
│   │   ├── soup/                   # 反诈海龟汤后端
│   │   │   ├── puzzles.py          # 6 个推理谜题（汤面/线索/汤底/要点）
│   │   │   ├── engine.py           # 问答匹配引擎 + 会话 + 侦探评级
│   │   │   └── router.py           # /api/soup/* 路由
│   │   └── knowledge/              # 反诈知识库后端
│   │       ├── data.py             # 10 个诈骗类型档案 + 30 题测验题库
│   │       ├── engine.py           # 档案查询 + 抽题 + 判分评级
│   │       └── router.py           # /api/knowledge/* 路由
│   ├── images/                     # 场景图片资源（按场景分目录）
│   ├── css/                        # 前端样式
│   └── js/                         # 前端逻辑（聊天渲染、状态机）
├── battle-module/                  # 话术实战营前端
│   ├── css/battle.css              # 深色星空 + 紫罗兰战斗主题
│   └── js/                         # api.js + battle-main.js（战斗状态机）
├── soup-module/                    # 反诈海龟汤前端
│   ├── css/soup.css                # 暗夜蓝 + 琥珀金侦探主题
│   └── js/                         # api.js + soup-main.js（问答流/线索进度/评级）
└── knowledge-module/               # 反诈知识库前端
    ├── css/knowledge.css           # 墨绿 + 青翠学术档案主题
    └── js/                         # api.js + kb-main.js（列表筛选/详情剖析/自测判分）
```

## 后端依赖（Conda 环境）

后端基于 Python + FastAPI，已在以下版本验证通过：

### Python 版本
- **Python 3.14.3**

### 核心依赖包

| 包名            | 版本     | 说明                          |
| --------------- | -------- | ----------------------------- |
| fastapi         | 0.141.1  | Web 框架                      |
| uvicorn         | 0.52.0   | ASGI 服务器                   |
| pydantic        | 2.13.4   | 数据校验                      |
| starlette       | 1.3.1    | ASGI 工具集（fastapi 依赖）   |
| h11             | 0.16.0   | HTTP/1.1 协议（uvicorn 依赖） |
| anyio           | 4.14.2   | 异步兼容层                    |
| click           | 8.4.2    | 命令行工具（uvicorn 依赖）    |
| typing-extensions | 4.16.0 | 类型扩展（pydantic 依赖）     |
| annotated-types | 0.8.0    | 注解类型（pydantic 依赖）     |
| pydantic-core   | 2.46.4   | pydantic 核心引擎             |
| idna            | 3.18     | 域名解析                      |

> 表格中 `fastapi`、`uvicorn`、`pydantic` 为直接依赖，其余为传递依赖（安装直接依赖时自动装入）。
>
> B组已补充依赖清单与一键脚本：`theater-module/anti-fraud-game/requirements.txt`（运行）、
> `requirements-dev.txt`（测试），Windows 可执行 `pwsh -File scripts/setup_backend.ps1` 自动创建 venv 并安装。

## 环境安装

### 方式一：使用 Conda 创建独立环境（推荐）

```bash
# 进入后端目录
cd theater-module/anti-fraud-game

# 创建 conda 环境（指定目录，便于项目管理）
conda create --prefix .conda python=3.14 -y

# 激活环境
conda activate ./.conda

# 安装核心依赖
pip install fastapi==0.141.1 uvicorn==0.52.0 pydantic==2.13.4
```

### 方式二：使用系统 Python / venv

```bash
cd theater-module/anti-fraud-game

# 创建虚拟环境
python3 -m venv venv
source venv/bin/activate          # macOS / Linux
# venv\Scripts\activate           # Windows

# 安装依赖
pip install fastapi==0.141.1 uvicorn==0.52.0 pydantic==2.13.4
```

## 启动项目

### 1. 启动后端 API 服务

**推荐（B组脚本，使用 requirements.txt 与独立 venv，不会污染系统环境）：**

```powershell
# Windows（首次先运行 setup_backend.ps1）
pwsh -File scripts/setup_backend.ps1
pwsh -File scripts/start_backend.ps1          # 本地开发：0.0.0.0:8000
```

```bash
# Linux / macOS
python3 -m venv theater-module/anti-fraud-game/.venv
theater-module/anti-fraud-game/.venv/bin/pip install -r theater-module/anti-fraud-game/requirements.txt
bash scripts/start_backend.sh 8000
```

也可按原方式手动启动：

```bash
cd theater-module/anti-fraud-game
conda activate ./.conda           # 或 source venv/bin/activate
python -m uvicorn api:app --host 0.0.0.0 --port 8000
```

后端启动后访问 http://127.0.0.1:8000/api/scenarios 可查看场景列表；
健康检查为 http://127.0.0.1:8000/api/health（返回 `status/version/env/uptime/sessions`）。

### 2. 启动前端静态服务

在项目根目录另开一个终端：

```bash
python3 -m http.server 5500
```

浏览器访问 http://127.0.0.1:5500/theater.html 即可进入闯关剧场。

### 3. 前端后端地址配置（B组）

四个模块不再各自硬编码 `http://127.0.0.1:8000`，统一由仓库根目录 `api-config.js` 管理：

- 本机（localhost / 127.0.0.1）打开页面 → 自动使用本机后端 `http://127.0.0.1:8000`；
- GitHub Pages / 公网打开页面 → 自动使用 `api-config.js` 中 `DEPLOYED_API_BASE`（公网 HTTPS 后端）；
- 临时切换后端地址（不改代码）：页面 URL 加 `?api=https://后端地址`，
  或控制台执行 `ARK_API_CONFIG.setBaseUrl('https://后端地址')` 后刷新。

### 4. 公网部署（B组）

后端已通过 Cloudflare 快速隧道提供公网 HTTPS API，前端可直接对接。**当前公网地址（临时）**：<https://decide-representative-sussex-finding.trycloudflare.com>（2026-12-06 约 21:50 重建；旧地址 <https://searches-alleged-stay-zshops.trycloudflare.com> 已于第三轮失效）。当前地址、HTTPS 验证记录、启动/重启/故障恢复步骤与永久部署方案（Render / Docker）见 **[docs/DEPLOYMENT.md](docs/DEPLOYMENT.md)**；第三轮真实隧道失效重建记录见 **[docs/evidence/round3/tunnel_failure_recovery.md](docs/evidence/round3/tunnel_failure_recovery.md)**。

> 快速隧道地址随隧道进程重启/被回收而变化，变更时只需修改 `api-config.js` 的 `DEPLOYED_API_BASE` 一处，并重新推送前端；演示前检查清单与重建步骤见 [docs/MIDTERM_HANDOVER.md](docs/MIDTERM_HANDOVER.md) §1.5–§1.6。

## 场景列表

| ID | 场景名称         | 难度   |
| -- | ---------------- | ------ |
| 1  | 理赔诈骗         | ★★☆    |
| 2  | 裸聊敲诈诈骗     | ★★★    |
| 3  | 票务诈骗         | ★☆☆    |
| 4  | 假冒商品诈骗     | ★★☆    |
| 5  | 杀猪盘诈骗       | ★★★    |
| 6  | 刷单返利诈骗     | ★★☆    |
| 7  | 冒充公检法诈骗   | ★★★    |
| 8  | AI 换脸诈骗      | ★★★    |
| 9  | 游戏账号交易诈骗 | ★★☆    |

> 闯关剧场后端接口：`/api/scenarios`、`/api/game/*`（场景节点图 + 结局数据驱动）

## 话术实战营剧本

| ID | 剧本名称       | 骗子策略 | 难度   |
| -- | -------------- | -------- | ------ |
| 1  | 刷单返利话术   | 甜蜜诱惑 | ★★☆    |
| 2  | 冒充客服退款话术 | 权威施压 | ★★☆    |
| 3  | 网恋杀猪盘话术 | 情感操控 | ★★★    |
| 4  | 冒充公检法话术 | 恐吓逼迫 | ★★★    |
| 5  | 裸聊敲诈话术   | 情感操控 + 恐吓逼迫 | ★★★    |

> 话术实战营接口：`/api/battle/scenarios`、`/api/battle/start`、`/api/battle/{id}/reply`、`/api/battle/{id}/abort`、`DELETE /api/battle/{id}`（与闯关剧场共用同一后端进程）

## 反诈海龟汤谜题

| ID | 谜题名称         | 诈骗类型         | 难度   |
| -- | ---------------- | ---------------- | ------ |
| 1  | 消失的退款       | 冒充客服退款     | ★☆☆    |
| 2  | 深夜的视频通话   | AI 换脸诈骗      | ★★☆    |
| 3  | 中奖的邮件       | 中奖缴税诈骗     | ★★☆    |
| 4  | 群里的导师       | 刷单返利诈骗     | ★★★    |
| 5  | 不存在的航班     | 机票退改签诈骗   | ★★★    |
| 6  | 完美的男友       | 网恋杀猪盘诈骗   | ★★★★   |

> 反诈海龟汤接口：`/api/soup/puzzles`、`/api/soup/start`、`/api/soup/{id}/ask`、`/api/soup/{id}/hint`、`/api/soup/{id}/reveal`、`DELETE /api/soup/{id}`（与闯关剧场共用同一后端进程）

## 反诈海龟汤 · 推理机制（v1）

海龟汤（情境推理）玩法与反诈教育的结合：玩家不是"被骗"，而是"破案"。

| 机制 | 表现 |
| ---- | ---- |
| **汤面** | 每个谜题给出一段离奇案情（改编自真实诈骗手法），隐去关键手法 |
| **自由提问** | 玩家打字提出任何"是/否"问题；系统按线索关键词实时匹配 |
| **三种回答** | 命中线索回答「是/否」（附线索要点）；无关问题轮换兜底话术；重复提问温柔提醒 |
| **线索进度** | 每个谜题 10 条关键线索，命中即点亮进度条，直观呈现"离真相还有多远" |
| **方向提示** | 卡壳时可要提示（最多 3 条），每用一次影响最终评级 |
| **侦探评级** | 揭晓汤底时按「线索揭示率 + 提问效率 - 提示惩罚」综合评分，评定 S 名侦探 / A 资深警探 / B 反诈民警 / C 见习警员 / D 热心市民 |
| **汤底复盘** | 完整还原诈骗手法 + 遗漏线索清单 + 三条反诈要点 |

> 谜题数据（汤面/线索关键词/汤底/要点）由 `soup/puzzles.py` 提供；问答匹配与评级见 `soup/engine.py`；前端为 `soup.html` + `soup-module/`。

## 会话管理与稳定性

- 三大模块（剧场/实战营/海龟汤）的游戏会话均存于内存，由 `api.py` 的后台任务统一做 **TTL 清理**：每 5 分钟回收 30 分钟不活跃的会话，防止玩家中途关页导致的内存泄漏。
- 闯关剧场 API 层增加**会话级并发防护**（`processing` 标志位）：同一局游戏的 advance/choice 并发请求会被 409 拒绝，避免多标签页下的节点错乱。
- 前端渲染循环带**会话令牌**（renderToken）：退出或重开游戏时，进行中的打字机与 auto 推进立即中止，避免新旧剧情串台。

## 话术实战营 · 心理战机制（v2）

v2 引擎为每局对战引入**骗子心态（mood 0-100）**状态机——骗子的情绪随你的回复实时升降，并联动多种心理战行为，让攻防有真实节奏：

| 机制 | 触发条件 | 表现 |
| ---- | -------- | ---- |
| **贪婪跳转** | 骗子 mood ≥ 90（连续顺从） | 骗子认定你已上钩，跳过中间话术**直接收网**（终局话术），此轮顺从伤害加重至 -45 |
| **破绽轮** | 骗子 mood ≤ 25（被连续拒绝/质疑） | 骗子**语无伦次·破绽显露**，兜底话术从话术池轮换（不再复读），信号升级为高威胁并合成场景化破绽信号；此轮识破类回复额外 +8 分、心态伤害翻倍 |
| **崩溃轮** | 骗子 mood ≤ 5 | 骗子心理崩溃主动挂断，你**提前获胜**（win_expose，无血条代价） |
| **否定识别** | comply 动作词（转账/汇款/打钱/扫码/验证码…）前出现否定词（不/别/没/不会/休想…） | 意图**翻转为 refuse**，"我不转账""别给我发验证码"不再误判为顺从 |
| **敏感信息泄露检测** | 回复中带出卡号/验证码/密码/身份证/住址/微信号 | 判定为泄露（leak）：**重罚 -40 防御力**，附加"敏感信息泄露"高危信号 |
| **动态复盘** | 对局结束 | 每轮 `LogEntry` 日志驱动**动态复盘**：summary/lessons 引用你的真实回合表现，成就随战绩动态评定（如零顺从得"快准狠"） |

> 场景数据新增 `tell_pool`（每场景 5+ 条破绽话术变体）与 `finale_round`（收网轮）字段，由 `battle/scenarios.py` 提供；评分逻辑见 `battle/intent.py`，状态机见 `battle/engine.py`。

## 话术实战营 · 即时反应台词（v3）

v3 让骗子的开场话术**直接回应你上一轮的言行**——不再是机械复读剧本，而是因人而变的即时反应：

| 机制 | 触发条件 | 表现 |
| ---- | -------- | ---- |
| **意图差异化回应** | 你有任何非终局回复（拒绝/质疑/拖延/顺从/闲聊） | 骗子开场先接住你的具体言行——拒绝就施压挽留，质疑就甩"证据"，顺从就顺势加码 |
| **心态分层变体** | 每轮 5 类意图各配 2 条变体 | mood ≥ 50 用**强势变体**（继续施压），mood < 50 用**破防变体**（语无伦次、着急挽留） |
| **信号扫描纯净** | 反应台词拼接在常规话术之前 | 信号扫描只针对剧本原文（`script`），反应台词不引入虚假信号 |
| **安全回退** | 首轮（无上一轮意图）或意图无匹配池 | 自动回退为纯剧本台词，不拼接反应 |

> 场景数据为 4 剧情 × 7 轮 × 5 意图（refuse/suspect/stall/comply/chat）各 2 条变体，由 `battle/scenarios.py` 的 `rounds[].reactions` 提供；拼接逻辑见 `battle/engine.py` 的 `_reaction_lines()` 与 `_build_state()`。前端骗子心态 HUD 同步升级为五档情绪标签（志在必得/心态沉稳/开始动摇/慌乱破绽/濒临崩溃），见 `battle-module/js/battle-main.js` 的 `MOOD_TIERS` 与 `battle.css` 的五档渐变。

## 话术实战营 · 回合阶段可视化（v4）

v4 让回合轮次从「模糊的数字」变成「可感知的剧本节奏」——每轮都有明确的阶段名与回合标题，攻防推进一目了然：

| 机制 | 表现 |
| ---- | ---- |
| **回合横幅** | 每轮开场插入醒目横幅：`第 2/7 轮 · 诱饵投放 · 小额甜头`，玩家清楚知道当前处于骗局的哪一步 |
| **阶段节奏** | 每个剧本的 7 轮按诈骗剧本划分阶段（如刷单：诱饵投放→垫付升级→收割施压→收网），阶段随轮次推进 |
| **回合进度条** | HUD 下方 7 节点进度条：已完成轮打勾、当前轮高亮发光、未来轮淡化，悬停显示轮次阶段 |
| **策略转变提示** | 骗子切换话术策略（如甜蜜诱惑→权威施压）时，横幅高亮提示"策略转变"，提醒玩家防线升级 |

> 阶段元数据由 `battle/scenarios.py` 的 `round_meta`（轮次→(阶段名, 回合标题)）提供，引擎经 `battle/engine.py` 的 `BattleState.round_phase/round_title` 下发；前端渲染见 `battle-module/js/battle-main.js` 的 `renderRoundBanner()`/`renderRoundProgress()` 与 `battle.css` 的 `.round-banner`/`.round-node`。

## 反诈知识库 · 百科 + 自测（v1）

第四个玩法把「读得懂」与「考得出」合并：10 个诈骗类型档案 + 30 题测验题库，全部由 `knowledge/data.py` 数据驱动。

| 机制 | 表现 |
| ---- | ---- |
| **主题档案** | 每个诈骗类型含：一句话概述、套路分步拆解、典型话术引语、识别信号清单、防骗法则、真实案例剖析（案情+分析）与相关推荐 |
| **搜索筛选** | 按名称/摘要实时搜索（防抖），按「高发类型 / 新型手段」分类过滤，空结果一键清除 |
| **知识自测** | 可选题量（5/10 题）与范围（全部/单主题），一次一题作答，交卷后按正确率评定 反诈专家/反诈达人/初窥门径/防诈新兵 四级称号 |
| **逐题复盘** | 结果页展示你的答案 vs 正确答案与解析；环形图动画呈现正确率 |
| **流程防护** | 流程令牌守卫异步判分与退出竞态；连接失败提供页内出口；搜索防抖避免动画重播 |

> 档案与题库由 `knowledge/data.py` 提供；抽题/判分见 `knowledge/engine.py`；路由挂载于 `/api/knowledge/*`；前端为 `knowledge.html` + `knowledge-module/`。

## 会话管理与稳定性（v2 增补）

- **意图识别安全边界**：数字类报警词不再裸匹配——「转110元」「订单号1102」不会被误判为报警而即时终局；口语弱词（呵呵/笑死等）移出识破终局词表。
- **泄露判定可达**：「验证」前缀遮蔽修复，玩家真实提交验证码现在正确触发顺从+敏感信息泄露重罚（-40），不再被误判为质疑加分。
- **平衡性修正**：拖延/质疑不再回血，S 级评级要求血量与防御分双条件，杜绝「挂机乌龟流」最优解；收网轮顺从转账改判败局。
- **崩溃叙事让位主动终局**：玩家主动报警时不再被「骗子心理崩溃」的被动叙事覆盖。
- **输入法兼容**：实战营回复框 Enter 发送增加 IME 组合态守卫，拼音候选确认不再被截断为发送。
- **打字机可跳过**：点击聊天区立即完成当前回合的全部台词与扫描动画。
- **跨会话令牌守卫**：剧场的选项/报警/推进请求在 await 返回后校验会话令牌，快速退出重开不再串台。
- **时间戳对白**：剧场 claim 场景「（20:51）小周：…」格式台词现以聊天气泡+时间徽标渲染，不再误判旁白。
- **海龟汤匹配引擎 v2**：关键词评分制取代首命中制（泛化词不再抢答）、否定句语义反转、「已问过」相似度判定、提示用尽后不扣分并显示剩余次数、会话级并发防护（409）。

## B组：后端部署、联调与验收（2026-12）

B 组（后端开发与部署）在保持原有玩法与数据不变的前提下，完成了后端修复、公网部署、四模块联调、
稳定性与基础安全加固，全部材料见以下文档：

| 文档 | 内容 |
| --- | --- |
| [docs/B_GROUP_REPORT.md](docs/B_GROUP_REPORT.md) | B 组技术报告暨部署与跨组联调接口协议（对应 C 组技术报告格式，供中期检查/答辩/跨组交接） |
| [docs/B_GROUP_ACCEPTANCE.md](docs/B_GROUP_ACCEPTANCE.md) | B 组阶段成果报告（原始状态 / 修改清单 / 部署成果 / 验收结果 / 遗留问题 / 交接材料；含第二轮跨组联合验收第 9 节、第三轮联合验收与版本冻结第 10 节） |
| [docs/B_GROUP_DEPLOYMENT.md](docs/B_GROUP_DEPLOYMENT.md) | 部署与故障恢复速查/验收交付件：当前服务架构、公网地址（含第三轮新地址与旧地址失效说明）、部署代码版本、启动/隧道/重启/恢复验证、真实恢复演练与真实隧道失效重建、局限性与永久部署 |
| [docs/API_INTEGRATION.md](docs/API_INTEGRATION.md) | A/B/C 三组统一 API 配置与接口协议：统一前差异、唯一地址来源+三别名、脚本加载顺序、职责边界、错误结构/CORS/限流、接口总表与第二/三轮验证结果 |
| [docs/KNOWLEDGE_DATA_INTEGRATION.md](docs/KNOWLEDGE_DATA_INTEGRATION.md) | 知识库 × C 组研究数据链路：原有功能、`quiz_id` 服务端抽题会话、数据流程、三表字段、同意/拒绝/撤回、重启恢复 28/28、浏览器 UI 证据 |
| [docs/JOINT_ACCEPTANCE.md](docs/JOINT_ACCEPTANCE.md) | **第三轮 A/B/C 跨组联合验收记录**：候选验收版本与版本状态、B/A/C 三组技术验收、测试环境与数据性质声明、待跨组确认事项、证据索引 |
| [docs/MIDTERM_HANDOVER.md](docs/MIDTERM_HANDOVER.md) | **中期检查技术交接说明**：公网演示（新地址/启动/恢复/失效重建/演示前检查清单）、一键复跑与分步命令、证据索引、版本冻结建议、A/C/D 交接清单与待决策事项 |
| [docs/DEMO_OPERATIONS.md](docs/DEMO_OPERATIONS.md) | **演示环境运行与运维说明（第四轮）**：一键启动/停止/检查、SQLite 在线备份与恢复、统一自动验收入口、配置模板、故障排查、未验证边界 |
| [docs/RC1.md](docs/RC1.md) | **Release Candidate 1 冻结记录（第五轮）**：对应 commit/前后端版本/部署环境/API 地址/数据库位置/验收结果/已知限制/演示启动与故障恢复/冻结结论 |
| [docs/ROUND6_REPORT.md](docs/ROUND6_REPORT.md) | **第六轮生产可靠性/安全/并发专项**：真实问题清单（3 项已修复）、并发与负载、数据一致性、安全检查、故障注入与恢复、回归结果 |
| [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) | 公网 API 地址（第三轮新地址）、HTTPS 记录、启动/重启/故障恢复、第三轮隧道失效记录、永久部署方案、环境变量（含 C 组 `ARK_RESEARCH_*` 部署值） |
| [docs/API_REFERENCE.md](docs/API_REFERENCE.md) | 后端全部接口说明（请求/响应示例、错误码、CORS、限流） |
| [docs/TEST_REPORT.md](docs/TEST_REPORT.md) | B2 四模块联调、B3 稳定性、B4 安全检查的真实测试记录与证据；第二轮联合验收测试见第 13 节、第三轮复跑测试与真实隧道失效恢复见第 14 节 |

> **第三轮联合验收（2026-12-06 晚，重建后的新公网地址）**：集成分支 `integration/midterm-abc` @ `7988d8b` 完成复跑——`pytest 80/80`、前端单测 `4/4`、知识库 × C 组数据链路 `28/28`、联合 UI 本地 `36/36`、公网 HTTPS `14/14`、公网四模块 E2E `78/78`、公网联合 UI `36/36`；期间真实发生旧隧道被 Cloudflare 回收并已重建（旧地址失效、新地址恢复约 1.0 s）。跨组验收与待确认事项见 [docs/JOINT_ACCEPTANCE.md](docs/JOINT_ACCEPTANCE.md)，中期技术交接与版本冻结建议见 [docs/MIDTERM_HANDOVER.md](docs/MIDTERM_HANDOVER.md)。注意：集成分支 `integration/midterm-abc` 尚未合并 `main`，线上 GitHub Pages 需在合并后才是统一新版本（状态以 PR 页面/最新 `git log` 为准）。第二轮记录见 [docs/B_GROUP_ACCEPTANCE.md](docs/B_GROUP_ACCEPTANCE.md) 第 9 节。

常用运维入口：

- `scripts/start_demo.ps1` / `scripts/stop_demo.ps1` / `scripts/check_demo.ps1`：演示环境一键启动/停止/检查（PID 与日志落盘、健康等待、重复启动保护、端口占用保护）；
- `scripts/backup_demo.ps1` / `scripts/restore_demo.ps1`：SQLite 在线备份与恢复（自动 pre-restore 备份 + 完整性校验）；
- `scripts/run_demo_acceptance.ps1`：统一自动验收（LOCAL 四模块+知识库+C 组链路、INTEGRATION 已有 pytest、可选 PUBLIC 公网检查，输出 PASS/FAIL/SKIP 与报告）；
- `scripts/setup_backend.ps1` / `scripts/start_backend.ps1` / `scripts/start_backend.sh`：安装与启动后端（开发式，保留兼容）；
- `scripts/start_public_tunnel.ps1`：启动公网 HTTPS 隧道并输出地址（独立进程，不属于演示后端管理）；
- `scripts/e2e_full_flow.py`：四大模块真实 HTTP 全流程联调（可指向本机或公网地址）；
- `scripts/stability_check.py`：稳定性测试（自建独立进程，覆盖重启/TTL/限流/容量/隔离）；
- `scripts/run_round3_acceptance.ps1`：第三轮联合验收一键复跑（pytest/前端单测/知识库链路/联合 UI 本地/公网 HTTPS/公网 E2E/公网联合 UI，证据写入 `docs/evidence/round3/`）；
- `GET /api/health`：健康检查；`APP_ENV=production` 时自动关闭 `/docs`、`/redoc`、`/api/games`。
