# 《反诈方舟》真实浏览器 UI 端到端验收报告

- 生成时间：2026-12-06 12:23:23（本机时间）
- 前端静态服务：`http://127.0.0.1:5500`
- 后端 API（公网）：`https://searches-alleged-stay-zshops.trycloudflare.com`
- 浏览器：本机 Chrome（Playwright `channel="chrome"`，headless），viewport 1280×900
- 页面 URL 统一追加 `?api=https://searches-alleged-stay-zshops.trycloudflare.com`，由根目录 `api-config.js` 读取为 API base。
- 运行命令：

```powershell
cd fanzha-ark
$env:PYTHONIOENCODING="utf-8"
.\theater-module\anti-fraud-game\.venv\Scripts\python.exe scripts\ui_e2e_playwright.py `
    --base-url http://127.0.0.1:5500 `
    --api-base https://searches-alleged-stay-zshops.trycloudflare.com `
    --screenshots docs/screenshots `
    --report _audit/ui_e2e_report.md
```

## 一、总览

| 模块 | 结论 | 截图 | 截图尺寸/大小（磁盘实测） | 关键断言 |
| --- | --- | --- | --- | --- |
| 闯关剧场 | 通过 | `docs/screenshots/theater.png` | 1280×1127 / 266207 bytes | 10/10 步断言通过 |
| 话术实战营 | 通过 | `docs/screenshots/battle.png` | 1280×1488 / 315133 bytes | 14/14 步断言通过 |
| 反诈海龟汤 | 通过 | `docs/screenshots/soup.png` | 1280×2062 / 391072 bytes | 9/9 步断言通过 |
| 反诈知识库 | 通过 | `docs/screenshots/knowledge.png` | 1280×2868 / 716102 bytes | 15/15 步断言通过 |
| 首页（附加） | 不适用（静态页无 API 依赖）· 渲染通过 | `docs/screenshots/landing.png` | 1280×900 / 655096 bytes | index.html 为纯静态聚合页，不请求后端 API；标题、四大模块入口、页面真实渲染与截图断言通过 |

## 二、公网 API 域名核验（B1 关键项）

在真实浏览器中监听 `page.on("request")`，统计所有 `/api/` 请求：

| 模块 | /api/ 请求数 | 实际请求域名 | 是否发往 127.0.0.1:8000 | API base（前端读取） |
| --- | --- | --- | --- | --- |
| 闯关剧场 | 16 | searches-alleged-stay-zshops.trycloudflare.com | 否 | https://searches-alleged-stay-zshops.trycloudflare.com（source=query） |
| 话术实战营 | 9 | searches-alleged-stay-zshops.trycloudflare.com | 否 | https://searches-alleged-stay-zshops.trycloudflare.com（source=query） |
| 反诈海龟汤 | 6 | searches-alleged-stay-zshops.trycloudflare.com | 否 | https://searches-alleged-stay-zshops.trycloudflare.com（source=query） |
| 反诈知识库 | 4 | searches-alleged-stay-zshops.trycloudflare.com | 否 | https://searches-alleged-stay-zshops.trycloudflare.com（source=query） |
| 首页（附加） | 不适用 | 不适用（静态页无 API 依赖） | 不适用 | 不适用（index.html 不加载 api-config.js、不请求后端） |

- 结论：**是**：真实浏览器中全部 35 个 `/api/` 请求都发往公网域名 `searches-alleged-stay-zshops.trycloudflare.com`，未出现任何 127.0.0.1 / localhost 后端请求。
- 说明：前端默认在 127.0.0.1 访问时回退本机后端 `http://127.0.0.1:8000`（api-config.js 设计如此）；本次验收统一用 `?api=<公网地址>` 显式指定公网后端，因此浏览器实际请求全部走公网隧道域名。若在公网静态站点（非 loopback）打开页面，默认即使用 `DEPLOYED_API_BASE` 公网地址。
- 附加项说明：`index.html` 是纯静态聚合落地页（仅链接到四个模块，不加载 api-config.js、不发起任何后端请求），因此「首页」不参与公网 API 域名核验，属**不适用**，其页面真实渲染已通过截图断言。

## 三、分模块详情

### 3.1 闯关剧场（theater）

- 结论：**通过**
- 耗时：74.3 s
- 截图：`docs/screenshots/theater.png`（磁盘实测 1280×1127 / 266207 bytes）

| # | 步骤 | 结果 | 证据 |
| --- | --- | --- | --- |
| 1 | 打开页面 | ✅ | http://127.0.0.1:5500/theater.html?api=https%3A%2F%2Fsearches-alleged-stay-zshops.trycloudflare.com |
| 2 | api-config 指向公网 | ✅ | ARK_API_CONFIG.baseUrl=https://searches-alleged-stay-zshops.trycloudflare.com source=query |
| 3 | 场景列表加载 | ✅ | 共 9 个场景，首屏名称：理赔诈骗、裸聊诈骗、黄牛票诈骗、假冒名牌诈骗 |
| 4 | 测试加速（打字机） | ✅ | typingSpeed=1ms, typingDelayBefore=20ms, autoNextDelay=50ms（真实 API 流程不变） |
| 5 | 选择场景卡片 | ✅ | 点击《理赔诈骗》→ 进入角色设定视图，场景名回显一致 |
| 6 | 填写玩家信息 | ✅ | 姓名=小安、性别=女、身份=上班族（radio checked 断言通过） |
| 7 | 开始剧情 | ✅ | 已进入游戏视图，聊天区出现首条消息（后端 /api/game/start 返回） |
| 8 | 推进到结局 | ✅ | 共做出 7 次选择，结局视图出现 |
| 9 | 断言结局内容 | ✅ | 标题《理赔诈骗结局：小额被骗》| 分类徽标：糟糕结局 | 正文段落 3 段 | 成就：贪小便宜吃大亏 |
| 10 | 结局截图 | ✅ | docs/screenshots/theater.png（1280x1127, 266207 bytes） |

**console / 网络异常：**

- 无 API 相关 console 错误。
- 无未捕获 JS 异常（pageerror）。
- 无 HTTP>=400 的 /api/ 请求，无 API 请求失败。
- 非 API 静态资源告警 1 条（不影响业务流程，通常为 CDN 字体/封面图）：
  - `requestfailed https://images.unsplash.com/photo-1614064641938-3bbee52942c4?w=400&q=75`

<details><summary>关键 DOM 证据（点击展开）</summary>

```json
{
  "scenarios": {
    "count": 9,
    "names": [
      "理赔诈骗",
      "裸聊诈骗",
      "黄牛票诈骗",
      "假冒名牌诈骗",
      "杀猪盘诈骗",
      "刷单返利诈骗",
      "冒充公检法诈骗",
      "AI 换脸诈骗",
      "游戏账号交易诈骗"
    ]
  },
  "runtime_speedup": {
    "autoNextDelay": 50,
    "typingSpeed": 1,
    "typingDelayBefore": 20,
    "roleForAuto": "scammer"
  },
  "selected_scenario": {
    "name": "理赔诈骗",
    "description": "模拟电商理赔诈骗场景"
  },
  "user_info": {
    "name": "小安",
    "gender": "2",
    "identity": "2"
  },
  "ending": {
    "title": "理赔诈骗结局：小额被骗",
    "category_badge": "糟糕结局",
    "paragraph_count": 3,
    "first_paragraph": "你按照骗子给的账户转了2000元保证金，转完之后，骗子说「还需要再转3000元的二次验证金，不然之前的钱也退不回来」，你这才意识到自己被骗了。",
    "achievement": "贪小便宜吃大亏",
    "game_state_is_ended": true,
    "choices_made": [
      "1. 接听电话",
      "1. 点击「添加到通讯录」",
      "1. 「不对啊，我今天下午已经收到这个快递了，都拆封了，怎么会污染？」",
      "1. 「那行吧，你们赶紧给我办理赔，怎么操作？」",
      "1. 直接点链接，按照要求填写信息",
      "1. 「啊？那怎么办啊？能不能解冻？」",
      "1. 「行吧，我现在给你转，你一定要给我退回来啊」"
    ],
    "choices_count": 7,
    "chat_rows": 151
  }
}
```

</details>

### 3.2 话术实战营（battle）

- 结论：**通过**
- 耗时：13.8 s
- 截图：`docs/screenshots/battle.png`（磁盘实测 1280×1488 / 315133 bytes）

| # | 步骤 | 结果 | 证据 |
| --- | --- | --- | --- |
| 1 | 打开页面 | ✅ | http://127.0.0.1:5500/battle.html?api=https%3A%2F%2Fsearches-alleged-stay-zshops.trycloudflare.com |
| 2 | api-config 指向公网 | ✅ | ARK_API_CONFIG.baseUrl=https://searches-alleged-stay-zshops.trycloudflare.com source=query |
| 3 | 剧本列表加载 | ✅ | 共 5 个剧本：刷单返利话术、冒充客服退款话术、网恋杀猪盘话术、冒充公检法话术、裸聊敲诈话术；回合徽标：7 回合、7 回合、7 回合、7 回合、7 回合 |
| 4 | 选择剧本并填写昵称 | ✅ | 剧本《刷单返利话术》→ 昵称=小北 |
| 5 | 开始对战 | ✅ | 对手=兼职导师-琳姐，总回合=7，骗子首条消息可见 |
| 6 | 发送第 1 轮回复 | ✅ | 第 1 轮，输入：嗯，我在听，你继续说。 |
| 7 | 发送第 2 轮回复 | ✅ | 第 2 轮，输入：这个我有点好奇，能详细说说吗？ |
| 8 | 发送第 3 轮回复 | ✅ | 第 3 轮，输入：你先说说具体流程。 |
| 9 | 发送第 4 轮回复 | ✅ | 第 4 轮，输入：我先和家人商量一下。 |
| 10 | 发送第 5 轮回复 | ✅ | 第 5 轮，输入：我想先核实一下你说的平台。 |
| 11 | 发送第 6 轮回复 | ✅ | 第 6 轮，输入：你怎么证明自己是官方？ |
| 12 | 发送第 7 轮回复 | ✅ | 第 7 轮，输入：这件事我决定不参与了，再见。 |
| 13 | 完成对战并断言结算 | ✅ | 共发送 7 轮回复；结算评级 A · 识诈达人；总分 54；复盘 4 条；防骗法则 5 条 |
| 14 | 结算截图 | ✅ | docs/screenshots/battle.png（1280x1488, 315133 bytes） |

**console / 网络异常：**

- 无 API 相关 console 错误。
- 无未捕获 JS 异常（pageerror）。
- 无 HTTP>=400 的 /api/ 请求，无 API 请求失败。
- 非 API 静态资源告警 1 条（不影响业务流程，通常为 CDN 字体/封面图）：
  - `requestfailed https://images.unsplash.com/photo-1518359314487-b49bc454db2a?w=400&q=75`

<details><summary>关键 DOM 证据（点击展开）</summary>

```json
{
  "scenarios": {
    "count": 5,
    "names": [
      "刷单返利话术",
      "冒充客服退款话术",
      "网恋杀猪盘话术",
      "冒充公检法话术",
      "裸聊敲诈话术"
    ],
    "rounds_badges": [
      "7 回合",
      "7 回合",
      "7 回合",
      "7 回合",
      "7 回合"
    ]
  },
  "battle_start": {
    "scammer": "兼职导师-琳姐",
    "total_rounds": "7",
    "first_scammer_msg": "欢迎进群，我是带单导师琳姐。"
  },
  "battle_result": {
    "rounds_sent": 7,
    "rounds_seen": [
      "1",
      "2",
      "3",
      "4",
      "5",
      "6",
      "7"
    ],
    "total_rounds": "7",
    "result_rating": "A",
    "result_title": "拆穿骗子",
    "rating_label": "识诈达人",
    "score": "总分 54",
    "summary_count": 4,
    "summary_first": "全程零顺从，骗子始终找不到收割机会。",
    "lessons_count": 5,
    "achievement": "防线无损",
    "feedback_panels": 7,
    "chat_rows": 46
  }
}
```

</details>

### 3.3 反诈海龟汤（soup）

- 结论：**通过**
- 耗时：11.7 s
- 截图：`docs/screenshots/soup.png`（磁盘实测 1280×2062 / 391072 bytes）

| # | 步骤 | 结果 | 证据 |
| --- | --- | --- | --- |
| 1 | 打开页面 | ✅ | http://127.0.0.1:5500/soup.html?api=https%3A%2F%2Fsearches-alleged-stay-zshops.trycloudflare.com |
| 2 | api-config 指向公网 | ✅ | ARK_API_CONFIG.baseUrl=https://searches-alleged-stay-zshops.trycloudflare.com source=query |
| 3 | 谜题列表加载 | ✅ | 共 6 个谜题：消失的退款、深夜的视频通话、中奖的邮件、群里的导师、不存在的航班、完美的男友 |
| 4 | 选择谜题并开始推理 | ✅ | 《消失的退款》汤面已渲染（174 字），线索总数=10 |
| 5 | 提交命中线索的问题 | ✅ | 问：对方是不是用三倍赔付做诱饵？ → 徽标「是」；线索进度 1/10；回复：是的，对方以“三倍赔付”为由头。但记住：真正的平台退款从不需要你做任何“配合操作”。 |
| 6 | 提交无关问题 | ✅ | 问：今天天气适合出门散步吗？ → 徽标「无关」；提问次数=2；回复：这个问题恐怕与案情无关。想想骗局的突破口会在哪里？ |
| 7 | 使用提示 | ✅ | 徽标「提示」，提示计数=1；内容：💡 提示：想想看：骗子没听到验证码，却照样转走了钱——他是用“眼睛”还是“耳朵”拿到验证码的？ |
| 8 | 揭晓汤底并断言评级/复盘 | ✅ | 评级 D（侦探评级：热心市民）；消失的退款 · 汤底揭晓；统计项 17 推理得分、1/10 揭示线索、2 提问次数、1 使用提示；反诈要点 3 条；遗漏线索 9 条 |
| 9 | 汤底截图 | ✅ | docs/screenshots/soup.png（1280x2062, 391072 bytes） |

**console / 网络异常：**

- 无 API 相关 console 错误。
- 无未捕获 JS 异常（pageerror）。
- 无 HTTP>=400 的 /api/ 请求，无 API 请求失败。
- 无非 API 静态资源加载异常。

<details><summary>关键 DOM 证据（点击展开）</summary>

```json
{
  "puzzles": {
    "count": 6,
    "names": [
      "消失的退款",
      "深夜的视频通话",
      "中奖的邮件",
      "群里的导师",
      "不存在的航班",
      "完美的男友"
    ]
  },
  "puzzle_start": {
    "name": "消失的退款",
    "surface": "深夜十一点，小陈接到“电商客服”电话：他上周买的蛋白粉被检出质量问题，平台将三倍赔付，共赔付 447 元。  对方语气专业，姓名、订单号、收货地址分毫不差。小陈全程配合操作了一个多小时。  诡异的是：从头到尾，小陈没有把短信验证码念给任何人听。  但第二天早上，他发现自己没收到一分赔付款，花呗反而多了 6000 元欠款。  请问：这是怎么做到的？",
    "clue_total": "10"
  },
  "hit_question": {
    "question": "对方是不是用三倍赔付做诱饵？",
    "badge": "是",
    "reply": "是的，对方以“三倍赔付”为由头。但记住：真正的平台退款从不需要你做任何“配合操作”。",
    "clue_revealed": "1",
    "ask_count": "1"
  },
  "irrelevant_question": {
    "question": "今天天气适合出门散步吗？",
    "badge": "无关",
    "reply": "这个问题恐怕与案情无关。想想骗局的突破口会在哪里？",
    "ask_count": "2"
  },
  "hint": {
    "text": "💡 提示：想想看：骗子没听到验证码，却照样转走了钱——他是用“眼睛”还是“耳朵”拿到验证码的？",
    "badge": "提示",
    "hint_count": "1"
  },
  "reveal": {
    "rating": "D",
    "rating_label": "侦探评级：热心市民",
    "result_h2": "消失的退款 · 汤底揭晓",
    "stats": [
      "17\n推理得分",
      "1/10\n揭示线索",
      "2\n提问次数",
      "1\n使用提示"
    ],
    "section_titles": [
      "汤底 · 案件还原",
      "你遗漏的线索",
      "反诈要点"
    ],
    "lessons_count": 3,
    "missed_clues_count": 9,
    "bottom_paragraphs": 9,
    "hints_used": "1",
    "ask_count": "2"
  }
}
```

</details>

### 3.4 反诈知识库（knowledge）

- 结论：**通过**
- 耗时：10.2 s
- 截图：`docs/screenshots/knowledge.png`（磁盘实测 1280×2868 / 716102 bytes）

| # | 步骤 | 结果 | 证据 |
| --- | --- | --- | --- |
| 1 | 打开页面 | ✅ | http://127.0.0.1:5500/knowledge.html?api=https%3A%2F%2Fsearches-alleged-stay-zshops.trycloudflare.com |
| 2 | api-config 指向公网 | ✅ | ARK_API_CONFIG.baseUrl=https://searches-alleged-stay-zshops.trycloudflare.com source=query |
| 3 | 断言 10 个主题卡片 | ✅ | 共 10 个主题：刷单返利、冒充客服退款、网络交友杀猪盘、冒充公检法、裸聊敲诈、AI换脸拟声、游戏账号交易、保险理赔、机票退改签票务、中奖缴税 |
| 4 | 搜索关键词（命中） | ✅ | 搜索「刷单」→ 1 个结果：刷单返利 |
| 5 | 搜索关键词（空结果） | ✅ | 搜索无结果时展示空态：没有找到与「不存在的关键词xyz」相关的知识主题   清除筛选条件 |
| 6 | 清除筛选条件 | ✅ | 点击空态里的「清除筛选条件」→ 恢复 10 个主题 |
| 7 | 分类筛选 | ✅ | 「高发类型」7 个 + 「新型手段」3 个（网络交友杀猪盘、裸聊敲诈、AI换脸拟声）= 全部 10 个；切回「全部」恢复 10 个 |
| 8 | 打开主题详情 | ✅ | 《刷单返利》详情含小节：套路拆解 / 典型话术 / 识别信号 / 防骗法则 / 真实案例剖析 / 相关推荐；套路步骤 6、话术 5、信号 5、法则 4 |
| 9 | 自测第 1 题作答 | ✅ | 下列关于公检法办案的说法，正确的是？；选择：可以电话遥控转账验资 |
| 10 | 自测第 2 题作答 | ✅ | “客服”让你开通网贷把钱转入“验证账户”以激活理赔通道，这是？；选择：平台风控要求 |
| 11 | 自测第 3 题作答 | ✅ | 受害者在支付多笔费用后仍不肯收手，主要是被什么心理操控？；选择：稀缺心理 |
| 12 | 自测第 4 题作答 | ✅ | 骗子要求“绝对保密、不许告诉家人”的真实目的是？；选择：保护你的个人隐私 |
| 13 | 自测第 5 题作答 | ✅ | 做刷单任务时平台提示“订单冻结，需再做一单等额任务解冻”，你应该？；选择：再刷一单解冻 |
| 14 | 交卷并断言结果页 | ✅ | 作答 5 题 → 称号「防诈新兵」，正确率 0%，统计 5 题目总数、0 答对、5 答错，逐题回顾 5 条（判定：回答错误、回答错误、回答错误、回答错误、回答错误） |
| 15 | 自测结果截图 | ✅ | docs/screenshots/knowledge.png（1280x2868, 716102 bytes） |

**console / 网络异常：**

- 无 API 相关 console 错误。
- 无未捕获 JS 异常（pageerror）。
- 无 HTTP>=400 的 /api/ 请求，无 API 请求失败。
- 无非 API 静态资源加载异常。

<details><summary>关键 DOM 证据（点击展开）</summary>

```json
{
  "topics": {
    "count": 10,
    "names": [
      "刷单返利",
      "冒充客服退款",
      "网络交友杀猪盘",
      "冒充公检法",
      "裸聊敲诈",
      "AI换脸拟声",
      "游戏账号交易",
      "保险理赔",
      "机票退改签票务",
      "中奖缴税"
    ],
    "stat_topic_count": "10"
  },
  "search_hit": {
    "query": "刷单",
    "count": 1,
    "names": [
      "刷单返利"
    ]
  },
  "filter": {
    "hot_count": 7,
    "new_count": 3,
    "new_names": [
      "网络交友杀猪盘",
      "裸聊敲诈",
      "AI换脸拟声"
    ],
    "all_count": 10
  },
  "detail": {
    "title": "刷单返利",
    "sections": [
      "套路拆解",
      "典型话术",
      "识别信号",
      "防骗法则",
      "真实案例剖析",
      "相关推荐"
    ],
    "summary": "骗子以“动动手指日赚数百”的兼职为饵，先以小额佣金骗取信任，再诱导垫付大额资金，最后以“任务冻结”“连环单”为由拒绝返款、卷走本金。刷单本身即违法行为，所有刷单兼职都是诈骗。",
    "timeline_steps": 6,
    "scripts": 5,
    "signals": 5,
    "rules": 4
  },
  "quiz": {
    "questions_answered": 5,
    "questions": [
      {
        "index": 1,
        "progress": "第 1 / 5 题",
        "question": "下列关于公检法办案的说法，正确的是？",
        "option_count": 4,
        "picked": "可以电话遥控转账验资"
      },
      {
        "index": 2,
        "progress": "第 2 / 5 题",
        "question": "“客服”让你开通网贷把钱转入“验证账户”以激活理赔通道，这是？",
        "option_count": 4,
        "picked": "平台风控要求"
      },
      {
        "index": 3,
        "progress": "第 3 / 5 题",
        "question": "受害者在支付多笔费用后仍不肯收手，主要是被什么心理操控？",
        "option_count": 4,
        "picked": "稀缺心理"
      },
      {
        "index": 4,
        "progress": "第 4 / 5 题",
        "question": "骗子要求“绝对保密、不许告诉家人”的真实目的是？",
        "option_count": 4,
        "picked": "保护你的个人隐私"
      },
      {
        "index": 5,
        "progress": "第 5 / 5 题",
        "question": "做刷单任务时平台提示“订单冻结，需再做一单等额任务解冻”，你应该？",
        "option_count": 4,
        "picked": "再刷一单解冻"
      }
    ],
    "rating_badge": "防诈新兵",
    "accuracy": "0%",
    "stats": [
      "5\n题目总数",
      "0\n答对",
      "5\n答错"
    ],
    "review_items": 5,
    "review_verdicts": [
      "回答错误",
      "回答错误",
      "回答错误",
      "回答错误",
      "回答错误"
    ],
    "explanations": 5
  }
}
```

</details>

### 3.5 首页（附加）（landing）

- 结论：**不适用（静态页无 API 依赖）** — 页面真实渲染通过（附加项，不计入四模块统计）
- 耗时：6.4 s
- 截图：`docs/screenshots/landing.png`（磁盘实测 1280×900 / 655096 bytes）
- API 依赖：**不适用**（index.html 为纯静态聚合页，不加载 api-config.js、不请求后端 API；本项仅校验页面标题、四大模块入口与真实渲染截图）。
- 说明：中间版本脚本曾误要求静态首页加载 api-config.js，产生的 `landing_failure.png` 属测试假设错误（误报），已删除，不作为产品失败。

| # | 步骤 | 结果 | 证据 |
| --- | --- | --- | --- |
| 1 | 打开首页 | ✅ | http://127.0.0.1:5500/index.html?api=https%3A%2F%2Fsearches-alleged-stay-zshops.trycloudflare.com |
| 2 | 首页截图 | ✅ | docs/screenshots/landing.png（1280x900, 655096 bytes） |

**console / 网络异常：**

- 无 API 相关 console 错误。
- 无未捕获 JS 异常（pageerror）。
- 无 HTTP>=400 的 /api/ 请求，无 API 请求失败。
- 无非 API 静态资源加载异常。

<details><summary>关键 DOM 证据（点击展开）</summary>

```json
{
  "landing": {
    "title": "反诈方舟 - 沉浸式反诈教育平台",
    "first_h1": "欢迎来到 反诈方舟",
    "module_links": [
      "theater.html",
      "battle.html",
      "soup.html",
      "knowledge.html"
    ],
    "note": "index.html 为纯静态聚合首页，不加载 api-config.js、不直接请求后端（设计如此）"
  }
}
```

</details>

## 四、最终截图文件核对（磁盘实测）

脚本在生成报告时重新读取 `docs/screenshots/` 下的最终截图 PNG 头，下表为**磁盘实际文件**的权威尺寸与字节数（与截图文件一一对应，不引用运行早期数值）：

| 文件 | 宽×高 | 字节数 | 校验 |
| --- | --- | --- | --- |
| `docs/screenshots/theater.png` | 1280×1127 | 266207 | 合法 PNG、宽度 1280、非空白 |
| `docs/screenshots/battle.png` | 1280×1488 | 315133 | 合法 PNG、宽度 1280、非空白 |
| `docs/screenshots/soup.png` | 1280×2062 | 391072 | 合法 PNG、宽度 1280、非空白 |
| `docs/screenshots/knowledge.png` | 1280×2868 | 716102 | 合法 PNG、宽度 1280、非空白 |
| `docs/screenshots/landing.png` | 1280×900 | 655096 | 合法 PNG、宽度 1280、非空白 |

- 说明：截图字节数会因渲染帧（星空粒子/动画帧）略有波动，**以本表磁盘实测值为准**；四模块截图宽度均为 1280px。

## 五、方法与限制说明

1. 所有页面均通过 `file://` 之外的静态 HTTP 服务打开，URL 带 `?api=` 指向公网后端，断言 `window.ARK_API_CONFIG.baseUrl` 与 URL 查询参数一致、来源 `source=query`。
2. 四个模块各自使用独立的浏览器 context（无共享 localStorage/cookie），每模块均记录 console、pageerror、requestfailed、HTTP>=400 响应。
3. 仅为了缩短验收时间，闯关剧场在运行时把 `GameState.config` 的打字机速度调整为 1ms/字（默认 30ms/字）、自动推进等待 50ms（默认 800ms）；battle/knowledge context 使用 `prefers-reduced-motion: reduce` 减少打字/过渡等待。**没有修改任何前端源码**，所有流程仍然通过真实 DOM 点击与真实后端 API 完成。
4. 截图由 Chromium 真实渲染生成，脚本会校验 PNG 头、宽度 1280px 与文件字节数，避免空白图被当作证据；报告第四节写报告时再次读取磁盘文件核对。
5. 未使用任何直接调用后端 API 冒充 UI 结果的做法；接口数据仅通过页面交互产生。
6. `index.html` 为纯静态聚合首页：不加载 `api-config.js`、不发起后端 API 请求，因此 landing 验收结论为「不适用（静态页无 API 依赖）」，仅证明页面真实渲染正常，不计入四模块通过/失败统计。

## 六、总体结论

- 四模块结果：通过 4 / 4；失败 0。
- 公网域名结论：**是**：真实浏览器中全部 35 个 `/api/` 请求都发往公网域名 `searches-alleged-stay-zshops.trycloudflare.com`，未出现任何 127.0.0.1 / localhost 后端请求。
- 附加项 `landing.png`：**不适用（静态页无 API 依赖）**；页面标题、四大模块入口与真实渲染截图均通过，不计入四模块通过/失败统计。`landing_failure.png` 为中间版本脚本误设前提导致的测试误报，已删除。
