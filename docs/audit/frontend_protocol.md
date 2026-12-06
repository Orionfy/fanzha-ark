# 前端 ↔ 后端接口协议一致性审计报告（B组 · task-1）

- 审计对象：反诈方舟 `fanzha-ark` 四个模块（闯关剧场 / 话术实战营 / 反诈海龟汤 / 反诈知识库）
- 审计基线：**git `main` @ `ec85032`**（"Merge branch 'whh' into main"）。所有字段级结论以该提交的前端 JS、HTML 与后端路由代码为准，并用真实 HTTP 响应核对。
- 后端进程：`http://127.0.0.1:8000`（FastAPI/uvicorn，审计期间由他人重启过一次，见第 5 节；未由本审计重启、未占用 8000）。
- 核对方式：真实请求（Python 3 + httpx，`ensure_ascii=False` 落屏核对中文），每模块主要 GET/POST 全部至少调用一次；POST 创建的剧场对局、实战营对局、海龟汤会话均在结束后 `DELETE` 清理（收尾 `/api/health` 显示 theater/battle/soup 会话数均为 0）。
- 只写本文件；未修改任何源码/数据、未 commit。

## 0. 结论摘要

| 级别 | 数量 | 说明 |
| --- | --- | --- |
| P0（前端完全跑不通/白屏） | **0** | 未发现。 |
| P1（主流程中断/无提示失败） | **0** | 未发现。 |
| P2（功能可感知降级/公网不可用） | **2** | 知识库"摘要搜索"永远无结果；HEAD 版前端硬编码 `127.0.0.1:8000` 导致公网部署全部接口不可用。 |
| P3（健壮性/体验/维护性） | **10** | 见第 3 节。 |
| 工作区并发改动新增风险（未提交，单列） | **P2×1 + P3×2** | 见第 5 节，不计入上面的基线计数。 |

**四模块协议字段总体一致**：前端实际读取的字段在真实响应中全部存在、类型匹配；后端 `GameState / BattleState / SoupState / RevealResult / GradeResult` 等结构无缺失字段；前端没有出现"请求体字段名不匹配 / 路径方法不匹配 / 枚举值不覆盖"的问题。问题集中在**降级体验、错误分支、公网部署与资源清理**，不在主协议。

## 1. 审计环境与真实请求记录

### 1.1 环境

```
仓库：C:\Users\12839\Desktop\dachuang\fanzha-ark   （main @ ec85032）
后端：http://127.0.0.1:8000  （审计结束时 /api/health = {"status":"ok",...}）
Python：theater-module/anti-fraud-game/.venv/Scripts/python.exe（httpx）
```

### 1.2 闯关剧场（theater）

真实请求（节选，`ensure_ascii=False` 输出）：

```
GET /api/scenarios -> 200
{"scenarios":[{"id":"1","name":"理赔诈骗","description":"模拟电商理赔诈骗场景","icon":"bi-cart-x",
 "theme":"fc-theme-5","tags":["电商退款","假冒客服"],"difficulty":"★★☆",
 "cover":"https://images.unsplash.com/..."} ... 共 9 条]}
字段集 = {id,name,description,icon,theme,tags,difficulty,cover}

POST /api/game/start {"name":"张三","gender":"1","identity":"1","scenario_id":"1"} -> 200
{"game_id":"...","node_id":"0","content":["","📱 手机屏幕亮起...",...],"type":"auto",
 "choices":[],"allow_alert":false,"next":"0-1","scenario_id":"1","scenario_name":"理赔诈骗",
 "image_dir":"claim_fraud","is_ending":false,"ending":null}

逐个节点真实推进（advance / choice 交替）共 15 节点（7×auto + 7×choice + 1×ending）后：
{"node_id":"17","type":"ending","is_ending":true,
 "ending":{"title":"理赔诈骗结局：小额被骗","category":"bad",
           "paragraphs":["你按照骗子给的账户转了2000元保证金，……",...],
           "achievement":"贪小便宜吃大亏"}}

POST /api/game/{id}/choice {"choice":"报警"} -> 200  （在 allow_alert=true 的节点 12 提交，返回 node 23，type=auto）
DELETE /api/game/{id} -> 200 {"message":"游戏已结束"}；随后 GET /api/game/{id}/node -> 404 {"detail":"游戏不存在"}
```

补充完整性核对（对 HEAD 全量 9 个场景、共 450 个节点做静态图校验 + 接口实走）：
- 9 个场景都能从 node `"0"` 走到 ending，无不可达节点；所有 `next`/`choices[].target` 目标节点都存在；无空选项 choice 节点；所有 `auto` 节点都有 `next`。
- 88 个 ending 节点的 `ending_id` 全部能在对应 `endings` 字典取到；结局 `category` 取值 {bad, normal, perfect, hidden, accident, tragic, special, redemption} 全部被前端 `ENDING_LABELS/ENDING_ICONS` 覆盖。
- 所有 `allow_alert=true` 的节点所在场景都有合法 `alert_node`（无"按钮出现但报警必 400"的场景）。
- 图片引用：有 `[图片]` 行的 7 个场景，`theater-module/images/<image_dir>/<filename>` 全部存在；场景 8/9 无图片引用。
- 说明（非前端问题）：`endings` 字典共定义 92 个结局，但场景节点图只引用其中 44 个 ending_id（其余为无节点引用的冗余数据）。前端只渲染后端实际返回的 ending，不受影响。

错误分支实测：

```
POST /api/game/start 姓名1字 -> 400 {"detail":"姓名必须是2-4个汉字"}
POST /api/game/start gender=9 -> 400 {"detail":"性别选择无效"}
POST /api/game/start scenario_id=99 -> 400 {"detail":"场景选择无效"}
POST /api/game/start 缺 name -> 422 {"detail":[{"type":"missing","loc":["body","name"],...}]}   ← detail 是数组
POST /api/game/{id}/advance 于 choice 节点 -> 400 {"detail":"当前节点不支持自动推进"}
POST /api/game/{id}/choice {"choice":"99"} -> 400 {"detail":"选择无效"}
POST /api/game/{id}/choice {"choice":"abc"} -> 400 {"detail":"选择必须是数字"}
POST /api/game/{id}/choice {"choice":"报警"} 于 allow_alert=false 节点 -> 400 {"detail":"当前节点不支持报警"}
GET /api/game/nope/node -> 404 {"detail":"游戏不存在"}
```

### 1.3 话术实战营（battle）

```
GET /api/battle/scenarios -> 200，5 条，字段集 {id,name,description,icon,theme,tags,difficulty,cover,rounds,fraud_type,tips}
   id/rounds = [("1",7),("2",7),("3",7),("4",7),("5",7)]

POST /api/battle/start {"scenario_id":"1","player_name":"测试者"} -> 200
BattleState 字段集（20 个）：
 {battle_id, scenario_id, scenario_name, fraud_type, cover, round_no, total_rounds, round_phase,
  round_title, scammer{name,avatar,title,signature}, scammer_msg, signals[{keyword,label,severity,explain}],
  scammer_state{strategy,strategy_label,mood}, hp, max_hp, score, feedback, is_over, result, image_dir}
  首轮：round_no=1/7, round_phase="诱饵投放", round_title="入群晒单", hp=100, score=0,
        scammer_state={"strategy":"tempt","strategy_label":"甜蜜诱惑","mood":48}, feedback=null, result=null

POST /api/battle/{id}/reply {"text":"我要报警，你们是骗子"} -> 200
  feedback={"intent":"alert","intent_label":"立即报警","rating":"S","rating_label":"铜墙铁壁",
            "defense_point":25,"hp_delta":0,"scammer_mood_delta":-40,
            "comment":"...","scanner":[{keyword,label,severity,explain},...]}
  result={"type":"win_alarm","title":"警灯亮起·联动反诈","rating":"S","rating_label":"反诈卫士",
          "score":25,"summary":[...4条],"lessons":[{"point","rule"}×3],"achievement":"防线无损"}

连续 3 次"好的，我马上转账"实测：round 1→2→3 后跳到 finale round 7（贪婪跳收网轮，后端设计），
最终 result.type="lose_scammed", title="防线失守·骗局收网", rating="C"

POST /api/battle/{id}/abort -> 200 is_over=true, result.type="give_up"
POST /api/battle/{id}/reply 于已结束对局 -> 400 {"detail":"对战已经结束"}
DELETE /api/battle/{id} -> 200 {"message":"对战已结束"}；删除/abort 后再操作 -> 404 {"detail":"对战不存在"}
POST /api/battle/start scenario_id=99 -> 400 {"detail":"对战场景不存在"}
POST /api/battle/start player_name="" -> 422 detail 数组
```

### 1.4 反诈海龟汤（soup）

```
GET /api/soup/puzzles -> 200，6 条，字段集 {id,name,description,icon,theme,tags,difficulty,cover,fraud_type,total_clues,tips}
   [("1","消失的退款",10),("2","深夜的视频通话",10),...,("6","完美的男友",10)]

POST /api/soup/start {"puzzle_id":"1"} -> 200
SoupState 字段集（12 个）：{session_id,puzzle_id,puzzle_name,fraud_type,cover,soup_surface,
  revealed_count,total_clues,ask_count,hints_used,is_over,result}
  soup_surface 5 行，revealed_count=0,total_clues=10,ask_count=0,hints_used=0,is_over=false,result=null

POST /api/soup/{id}/ask {"text":"骗子是怎么知道订单信息的？"} -> 200
  {"answer":"yes","reply":"是的——骗子连订单号都说得分毫不差。……",
   "clue":{"id":"c1","answer":"yes","answer_text":"……"},
   "revealed_count":1,"total_clues":10,"ask_count":1,"hints_used":0}
POST .../ask 无关问题 -> answer="irrelevant"；重复提问 -> answer="repeat"；否定句 -> answer="no"（语义反转正常）

POST /api/soup/{id}/hint -> 200 {"hint":"...","hints_used":1,"remaining":2,"exhausted":false}
POST /api/soup/{id}/reveal -> 200 is_over=true
  result 字段集（10 个）：{soup_bottom[...],rating:"D",rating_label:"热心市民",score:19,
    revealed_count:2,total_clues:10,ask_count:4,hints_used:2,
    missed_clues[{answer,answer_text}×8],lessons[{point,rule}×3]}
揭晓后再 ask/hint/reveal -> 400 {"detail":"本局已揭晓汤底，请重新开始"}
DELETE /api/soup/{id} -> 200 {"message":"解谜已结束"}；删除后 ask -> 404 {"detail":"解谜会话不存在"}
POST /api/soup/start puzzle_id=99 -> 400 {"detail":"谜题不存在"}；ask>200字 -> 422 detail 数组
```

### 1.5 反诈知识库（knowledge）

```
GET /api/knowledge/topics -> 200，10 条
  字段集 = {id,name,icon,tagline,difficulty,quiz_count}   ← 注意：没有 summary，没有 group
  [("brushing_rebate","刷单返利","★★☆",3),("fake_customer_service","冒充客服退款","★★☆",3),
   ("pig_butchering","网络交友杀猪盘","★★★",3),...,("prize_tax","中奖缴税","★☆☆",3)]

GET /api/knowledge/topics/brushing_rebate -> 200
  字段集 = {id,name,icon,tagline,difficulty,summary,tactics[...],scripts[...],signals[...],rules[...],
            case_study{title,story,analysis},related_topic_ids[...]}

GET /api/knowledge/quiz?count=10 -> 200，n=10；题目字段集 = {qid,topic_id,question,options}（不含 correct_index/explanation，防泄题正确）
GET /api/knowledge/quiz?count=10&topic_id=brushing_rebate -> n=3（该主题题库仅 3 题，前端按实际长度渲染，无需修改）

POST /api/knowledge/quiz/submit {"answers":[{"qid":"q_service_01","choice":0},...]} -> 200
  {"total":3,"correct_count":0,"accuracy":0,"rating":"防诈新兵",
   "review":[{"qid","question","options[...]","your_choice":0,"correct_index":2,"correct":false,
              "explanation":"...","topic_id":"..."}]}
错误：qid 不存在 -> 400 {"detail":"题目不存在: nope"}；answers=[] / choice="A" / count=99 -> 422 detail 数组
主题不存在 -> 404 {"detail":"该主题不存在"}
```

### 1.6 跨域（CORS）实测

HEAD 版后端为 `allow_origins=["*"]`（审计开始时旧进程实测）：

```
OPTIONS /api/battle/scenarios
  Origin: http://127.0.0.1:5500
  Access-Control-Request-Method: GET
  Access-Control-Request-Headers: content-type
-> 200, access-control-allow-origin: *, access-control-max-age: 600, allow-methods 含 DELETE/GET/POST/...
GET /api/battle/scenarios 带 Origin -> 200 + access-control-allow-origin: *
```

即：**HEAD 版三个模块的"GET 带 Content-Type"预检能通过（星号放行）**，只是多一次往返；不会失败。带 `file://`（Origin: `null`）在星号策略下也是放行的。
（工作区新 CORS 白名单的表现见第 5 节，行为已变化。）

## 2. 逐模块协议核对（一致项）

图例：✅ 一致（前端读取字段在真实响应中存在且类型匹配）；⚠ 有差异（见第 3/5 节）。

### 2.1 闯关剧场

| 协议点 | 前端读取 | 后端实际返回 | 结论 |
| --- | --- | --- | --- |
| 场景列表 `/api/scenarios` | `scenarios[].{id,name,description,icon,theme,tags,difficulty,cover}` | 同名字段齐全 | ✅ 一致 |
| 开始游戏 `POST /api/game/start` | 请求体 `{name,gender,identity,scenario_id}` | `UserInfo` 同名字段 | ✅ 请求体一致 |
| 节点 GameState | `game_id,node_id,content,type,choices[].{id,text,target},allow_alert,next,scenario_id,scenario_name,image_dir,is_ending,ending` | 13 个字段全部返回，类型匹配（choices 列表、ending dict/null） | ✅ 一致 |
| 节点推进 | `type==='auto' && next` 时 `POST .../advance` | auto 节点均有 `next`；advance 返回新 GameState | ✅ 一致 |
| 选项提交 | `POST .../choice {"choice": id}`（字符串数字） | `int(selected)-1` 取对应 target；非法值 400 | ✅ 一致 |
| 报警 | 仅 `allow_alert=true` 时显示按钮，提交 `choice:"报警"` | 节点 `allow_alert` 与场景 `alert_node` 配套；实测返回 node 23 正常 | ✅ 一致 |
| 结局渲染 | `ending.{title,category,paragraphs,achievement}`，category 查 `ENDING_LABELS/ICONS` | 结局节点返回同结构；8 类 category 全覆盖 | ✅ 一致 |
| 图片渲染 | `theater-module/images/<image_dir>/<filename>`（`[图片]` 行） | `image_dir` 与目录一致，7 个场景共 27 张引用图全部存在 | ✅ 一致 |
| 错误分支 | 非 2xx 读 `detail` 字符串进 toast / 连接错误进遮罩 | 400/404 的 detail 均为中文字符串 | ✅ 一致 |
| 恢复/续接 | `ping()`→`getNode(gameId)`→`resume(node)` | 会话 TTL 内 node 可读；失效 404 后回首页 | ✅ 一致 |

### 2.2 话术实战营

| 协议点 | 前端读取 | 后端实际返回 | 结论 |
| --- | --- | --- | --- |
| 剧本列表 | `{id,name,description,icon,theme,tags,difficulty,cover,rounds,fraud_type,tips}` | 齐全；rounds=7×5 | ✅ 一致 |
| 开始 `POST /api/battle/start` | `{scenario_id, player_name}`（1-10 字） | `StartRequest` 同名字段，max_length=10 | ✅ 一致 |
| BattleState | 20 个顶层字段 + `scammer`/`scammer_state`/`signals`/`feedback`/`result` 嵌套结构 | 全部返回；`strategy ∈ {tempt,authority,emotional,threat}` 前端 4 值映射齐全 | ✅ 一致 |
| 回复 `POST .../reply` | `{text}`（≤500 字，HTML maxlength=500） | `ReplyRequest.text` min1/max500 | ✅ 一致 |
| 反馈渲染 | `feedback.{intent,intent_label,rating,rating_label,defense_point,comment,scanner[]}` | 齐全；`rating ∈ S/A/B/C/D/F` 前端 RATING_MAP 全覆盖 | ✅ 一致 |
| HUD/回合 | `hp,max_hp,score,round_no,total_rounds,round_phase,round_title,scammer_state.mood` | 齐全；贪婪跳轮后 round_no 直接跳 7，前端按 round_no 渲染当前轮 | ✅ 一致 |
| 终局 `result` | `{type,title,rating,rating_label,score,summary[],lessons[{point,rule}],achievement}` | 齐全；type ∈ {win_expose,win_alarm,lose_scammed,give_up} 前端 4 值映射齐全 | ✅ 一致 |
| 退出/清理 | `POST .../abort`；`DELETE /api/battle/{id}`（404 静默） | abort 返回 give_up 终局并删除会话；DELETE 正常 200 | ✅ 一致 |
| 错误分支 | 400/404 detail 中文 toast | 实测 400/404 detail 均为中文字符串 | ✅ 一致 |

### 2.3 反诈海龟汤

| 协议点 | 前端读取 | 后端实际返回 | 结论 |
| --- | --- | --- | --- |
| 谜题列表 | `{id,name,description,icon,theme,tags,difficulty,cover,fraud_type,total_clues,tips}` | 齐全（6 条） | ✅ 一致 |
| 开始 `POST /api/soup/start` | `{puzzle_id}` | `StartRequest.puzzle_id` | ✅ 一致 |
| SoupState | `session_id,puzzle_name,soup_surface[],revealed_count,total_clues,ask_count,hints_used,is_over,result` | 12 字段齐全 | ✅ 一致 |
| 提问 `POST .../ask` | `{text}`（HTML maxlength=200） | `AskRequest.text` max200；返回 `answer ∈ {yes,no,irrelevant,repeat}`（前端 4 徽标全覆盖）、`reply`、`clue`、进度字段 | ✅ 一致 |
| 提示 `POST .../hint` | `hint,hints_used,remaining,exhausted` | 齐全（用尽时 remaining=0, exhausted=true） | ✅ 一致 |
| 揭晓 `POST .../reveal` | `is_over` 与 `result.{soup_bottom,rating,rating_label,score,revealed_count,total_clues,ask_count,hints_used,missed_clues[{answer,answer_text}],lessons[{point,rule}]}` | 齐全；rating S/A/B/C/D 前端样式类全覆盖 | ✅ 一致 |
| 退出 | `DELETE /api/soup/{id}`（静默） | 200；重复操作 404 被前端吞掉 | ✅ 一致 |
| 会话过期 | 404 → `handleExpiredSession()` 引导重新开始 | 400/404 detail 中文 | ✅ 一致 |

### 2.4 反诈知识库

| 协议点 | 前端读取 | 后端实际返回 | 结论 |
| --- | --- | --- | --- |
| 主题列表 | `{id,name,icon,tagline,difficulty,quiz_count}` + **`summary`（搜索用）** + **`group`（筛选用）** | 只有前 6 个字段；**无 summary、无 group** | ⚠ 见 P2-1 / P3-4 |
| 主题详情 | `{summary,tactics[],scripts[],signals[],rules[],case_study{},related_topic_ids[]}` | 齐全；tactics 实为字符串数组，前端 `stepText` 兼容字符串/对象两种形态 | ✅ 一致 |
| 抽题 `GET /quiz?count&topic_id` | `questions[].{qid,topic_id,question,options}` | 齐全，且不含答案/解析字段 | ✅ 一致 |
| 交卷 `POST /quiz/submit` | `{answers:[{qid,choice(int)}]}` | `SubmitRequest.answers: list[AnswerInput]`（choice int\|null） | ✅ 一致 |
| 判分 GradeResult | `{total,correct_count,accuracy,rating,review[].{qid,question,options,your_choice,correct_index,correct,explanation,topic_id}}` | 齐全；rating 4 档与前端 RATING_CLASS_MAP 完全对应 | ✅ 一致 |
| 错误分支 | 404（加载主题列表）/400/连接错误分别处理 | 实测 404/400 detail 中文；422 detail 为数组（见 P3-2） | ✅ 基本一致 |

### 2.5 5 个 HTML 的入口与事件绑定

| 页面 | 检查项 | 结论 |
| --- | --- | --- |
| `index.html` | 训练入口 4 张卡分别链接 `theater.html`(L2202)/`battle.html`(L2217)/`soup.html`(L2232)/`knowledge.html`(L2247)；页面无直接 API 调用 | ✅ 一致 |
| `theater.html` | 4 个脚本按依赖顺序引入；JS 用到的 `getElementById` id 全部存在（`endingReplayBtn` 由 JS 动态创建）；表单控件 name/value 与前端取值一致 | ✅ 一致（静态文案见 P3-9） |
| `battle.html` | 脚本顺序、DOM id、剧本/结果页动态 id 全部存在 | ✅ 一致 |
| `soup.html` | 脚本顺序、DOM id、输入 maxlength=200 与后端上限一致 | ✅ 一致 |
| `knowledge.html` | 脚本顺序、DOM id、题目数 chips 5/10 与后端 `count` 上限 1-20 兼容 | ✅ 一致 |

### 2.6 HTML 静态数字与后端数据（顺带核对）

| 位置 | 静态值 | 后端真实值 | 结论 |
| --- | --- | --- | --- |
| `battle.html:49/51` | 5 大骗局 / 35 轮攻防 | 5 场景 × 7 轮 = 35 | ✅ 一致 |
| `soup.html:50/56/60` | 6 谜题 / 60 线索 / 5 评级 | 6 谜题 × 10 线索；评级 S/A/B/C/D | ✅ 一致 |
| `knowledge.html:51` | 10 诈骗类型 | 10 topics | ✅ 一致 |
| `theater.html:52/57` | 9 场景 / 92 结局分支 | 9 场景；endings 字典 92 条定义（其中 44 个被节点引用） | ✅ 数字对应定义值（结局引用率见 1.2 说明） |
| `theater.html:49` | "识破四类诈骗套路" | 9 个场景 | ⚠ P3-9（其他静态数字都由 JS 动态更新，只有这句文案没更新） |

## 3. 问题清单（HEAD 基线）

### P2-1 知识库"摘要搜索"永远搜不到：前端读 `topic.summary`，列表接口不返回该字段

- 位置：`knowledge-module/js/kb-main.js:186`（`applyFilters` 搜索字段 `[topic.name, topic.tagline, topic.summary]`）；页面文案 `knowledge.html:72`（"支持按名称 / 摘要搜索"）；后端 `knowledge/engine.py:29-38`（`TopicCard` 无 summary）/ `knowledge/router.py:41-44`（列表直接 `model_dump()` 卡片字段）。
- 真实现象：`GET /api/knowledge/topics` 实际返回字段 = `{id,name,icon,tagline,difficulty,quiz_count}`，`summary` 恒为 `undefined`；`.some(field => String(field || '').includes(query))` 对 undefined 恒 false，所以按摘要内容搜索（如搜"屏幕共享"）**永远返回空结果**，且页面无任何提示（静默降级）。
- 根因：前端按"列表卡片含摘要"的假设写搜索，后端列表接口有意只下发卡片级字段。
- 最小修复（二选一）：
  1. 后端 `TopicCard` 增加 `summary: str` 并在 `list_topics()` 填充（列表仅 10 条，数据量可接受）；或
  2. 前端 `applyFilters` 去掉 `topic.summary`，同步把 `knowledge.html:72` 文案改成"按名称 / 一句话简介搜索"。
  推荐 2（改动最小、无接口变更）；若产品要求摘要搜索则选 1。

### P2-2 HEAD 版前端硬编码后端地址 `http://127.0.0.1:8000`，公网部署全部接口不可用

- 位置：`theater-module/js/api.js:8`、`battle-module/js/api.js:2`、`soup-module/js/api.js:8`、`knowledge-module/js/api.js:8`。
- 真实现象：本机 `python -m http.server 5500` + 本机后端时四个模块全部正常（本报告第 1 节已验证）；但把静态页部署到公网（如 GitHub Pages，HTTPS）后，浏览器请求 `http://127.0.0.1:8000` 时：① HTTPS 页面请求 http 属混合内容被直接拦截；② 即便 http 页面，`127.0.0.1` 指向访问者自己的电脑而不是服务器。前端表现统一为"无法连接游戏服务器"遮罩/提示，功能全挂。
- 根因：接口地址写死在业务代码里，没有运行时可配置入口。
- 最小修复：抽一个全局接口地址（如根目录 `api-config.js` 暴露 `window.ARK_API_CONFIG.baseUrl`），4 个 `api.js` 改读该值，并保留本机默认 `http://127.0.0.1:8000`；部署时只改一处/用构建注入。
- 当前状态：**审计期间工作区已出现同类未提交改动**（`api-config.js` + 4 个 api.js 改读 `window.ARK_API_CONFIG`，见第 5 节），该 P2 将随该改动提交而关闭；需回归验证 4 个 HTML 均已先引入 `api-config.js`。

### P3-1 三个模块 GET 请求带 `Content-Type: application/json`，触发不必要的 CORS 预检（HEAD）

- 位置：`battle-module/js/api.js:15`、`soup-module/js/api.js:26`、`knowledge-module/js/api.js:39`（无条件设置）；对比 `theater-module/js/api.js:31`（仅 body 存在时设置，正确）。
- 影响：GET 带非简单请求头会让浏览器先发 OPTIONS 预检。实测 HEAD 后端 `allow_origins=["*"]` 下预检 200 通过（`access-control-max-age: 600`），**不会失败**，只是每个 URL 首个请求多一次 RTT；公网隧道下增加延迟与被中间层拦预检的概率。
- 最小修复：与 theater 对齐，改成 `...(options.body ? {'Content-Type':'application/json'} : {})`。
- 当前状态：工作区未提交改动已修复（4 个 api.js 统一为条件设置），将随之关闭。

### P3-2 FastAPI 422 校验错误的 `detail` 是数组，前端错误提示会显示 `[object Object]`

- 位置：4 个 `api.js` 的错误分支均把 `errBody.detail` 当字符串：`theater-module/js/api.js:37-44`、`battle-module/js/api.js:21-28`、`soup-module/js/api.js:32-39`、`knowledge-module/js/api.js:45-52`。
- 真实现象：后端 Pydantic 校验失败返回 422，`{"detail":[{"type":"missing","loc":["body","name"],...}]}`。`detail = errBody.detail` 得到数组 → `new APIError(数组)` → `Error.message = String(数组)` → 前端 toast 显示 `[object Object]`，用户看不懂。
- 可达性：当前前端表单校验（剧场姓名 2-4 汉字、实战营昵称 1-10、海龟汤 200 字、知识库 count 5/10、选项下标 0-3）与后端约束恰好一致，**正常操作不会触发 422**；属于防御性缺陷（后端新增约束/前端放宽后立即暴露）。
- 最小修复：统一加一层 `normalizeDetail()`：`typeof detail === 'string' ? detail : Array.isArray(detail) ? detail.map(d => d.msg || '').join('；') : '请求参数有误'`。

### P3-3 网络错误仅识别 `Failed to fetch`，非 Chrome 浏览器会显示英文原始错误且不弹"重连遮罩"

- 位置：`theater-module/js/api.js:56-57`、`battle-module/js/api.js:38-39`、`soup-module/js/api.js:49-50`、`knowledge-module/js/api.js:62-63`。
- 真实现象：Firefox 的 fetch 网络失败消息是 `NetworkError when attempting to fetch resource.`，Safari 是 `Load failed`，都不包含 `Failed to fetch` → 走 `status=-2` 分支，`isConnectionError()` 为 false → 页面按普通错误 toast 英文原文，而不是进入"未连接游戏服务器 + 重试"遮罩。
- 最小修复：网络失败兜底统一视为连接错误（例如判断 `err instanceof TypeError` 即 `status=-1`），或把 `NetworkError/Load failed` 也纳入匹配。

### P3-4 知识库分类筛选依赖不存在的 `topic.group` 字段，退回关键词启发式

- 位置：`knowledge-module/js/kb-main.js:176-179`（`resolveGroup`：`if (topic.group) ...` 否则用 `NEW_TOPIC_PATTERN = /(AI|换脸|拟声|裸聊|杀猪盘)/` 匹配名称）；后端 `TopicCard` 无 `group` 字段。
- 真实现象：`topic.group` 恒 `undefined`，分类由名称关键词兜底：实测"新型手段"= {网络交友杀猪盘, 裸聊敲诈, AI换脸拟声}，"高发类型"= 其余 7 个。其中"网络交友杀猪盘"通常属高发类型，分类语义由名字决定、产品改文案就会漂移。
- 最小修复：后端 `TopicCard` 增加 `group: Literal["hot","new"]` 并显式标注；或接受启发式并在 `knowledge/data.py` 注释中固定分类规则。

### P3-5 `normalizeAccuracy` 把 1% 识别成 100% 的边界误判（潜在）

- 位置：`knowledge-module/js/kb-main.js:526-531`：`const pct = num <= 1 ? num * 100 : num;`。
- 真实现象：后端 `accuracy` 是 0-100 的整数百分比。当 `accuracy===1`（1%）时前端会当作"比例 1"放大成 100%，环形图与数字显示 100%，但称号仍是"防诈新兵"，自相矛盾。
- 可达性：当前最小题量（知识库每主题 3 题 / 混合 5 或 10 题）下 accuracy 只会是 0/20/33/40/50/60/67/80/100 等值，**当前不可达**；属潜在缺陷。
- 最小修复：后端明确返回整数百分比 → 前端直接 `clamp(Math.round(num),0,100)`，删除 `<=1` 放大逻辑（若需兼容 0-1 小数，改为 `Number.isInteger(num) ? num : num*100`）。

### P3-6 实战营结果页主标题固定用前端映射，忽略后端 `result.title`

- 位置：`battle-module/js/battle-main.js:617/629/632`。banner 用 `result.title || type.title`，但 `<h2>` 固定用 `type.title`。
- 真实现象：后端 `result.title` 是细分叙事标题（如"防线失守·骗局收网""心理崩溃·骗子现形"），前端大标题只显示 RESULT_TYPE_MAP 的固定文案（"骗局得逞"等），页面主标题与后端语义不一致（banner 反而是对的）。
- 最小修复：`<h2 ...>${escapeHtml(result.title || type.title)}</h2>`。

### P3-7 结局/揭晓后不主动 DELETE 会话，依赖后端 30 分钟 TTL 回收

- 位置：`theater-module/js/theater-main.js:328-330`（"再次挑战"只 `switchView('home')`，不调用 `GameState.exit()`）；`theater-main.js:318`（结局页"返回首页"是 `<a href>`）；`soup-module/js/soup-main.js:426-431`（"再来一局"只回列表，不 `exitSession`）；`battle-module/js/battle-main.js:650`（结果页"返回首页"锚点不 `cleanupBattle`，仅 653-661 的两个按钮会清理）。
- 真实现象：正常玩到结局后直接离开页面，后端内存里会残留 theater/battle/soup 会话直到 30 分钟 TTL 或 5 分钟清理任务触发；连续演示会累积内存会话（生产有 MAX_SESSIONS 闸门，但本地 demo 无）。
- 最小修复：在"再次挑战/返回首页/再来一局"的点击处理里先 `await GameState.exit()` / `SoupAPI.exitSession(...)` / `cleanupBattle()`（现有实现均为静默 catch，不阻塞 UI）。

### P3-8 实战营会话过期（404）只弹 toast，无恢复引导

- 位置：`battle-module/js/battle-main.js:314-322`（reply 失败后把文本塞回输入框、重新启用输入）+ `724-735`（`handleApiError` 仅 toast）。
- 真实现象：后端重启/会话 TTL 过期后，`POST /api/battle/{id}/reply` 返回 404 "对战不存在"，前端 toast 后仍停留在对战页，用户继续发送会一直 404，不知道该退出；需自行点导航"返回首页"。
- 最小修复：`err.status === 404` 时调用一次 `renderResult`/退出流程，提示"对局已失效，请重新开始"并回到首页。

### P3-9 剧场首页文案"识破四类诈骗套路"与实际 9 个场景不一致

- 位置：`theater.html:49`；同页 `:52` 的 `statScenarios` 初值 9 已由 `theater-main.js:119-121` 按接口动态刷新，但副标题未同步。
- 最小修复：文案改为"识破多类诈骗套路"或与场景数一致（避免静态数字/文案与接口数据漂移）。

### P3-10 未作答题目 `your_choice=null` 会被 `Number(null)` 显示为"选择了 A"（潜在）

- 位置：`knowledge-module/js/kb-main.js:545`：`const yourChoice = Number(item.your_choice);`；后端 `AnswerInput.choice: int | None`、`ReviewItem.your_choice: int | None` 允许 null（`knowledge/engine.py:77-95`）。
- 真实现象：若某题未作答（choice=null），`Number(null)===0`，前端复盘会把 A 选项标成"你的答案"并判为错。当前答题流强制每题点选后自动下一题、不提交未作答项，**当前不可达**；若未来加"跳过/交卷"按钮即暴露。
- 最小修复：`const yourChoice = item.your_choice === null || item.your_choice === undefined ? -1 : Number(item.your_choice);` 并在渲染时对 -1 不标记"你的答案"。

## 4. 四个 api.js 封装差异与公网跨域评估

### 4.1 HEAD 版封装差异对照

| 维度 | theater/api.js | battle/api.js | soup/api.js | knowledge/api.js |
| --- | --- | --- | --- | --- |
| BASE_URL | 硬编码 `127.0.0.1:8000`（L8） | 同（L2） | 同（L8） | 同（L8） |
| 超时 | 10s AbortController | 10s | 10s | 10s |
| GET Content-Type | 仅 body 时设置 ✅ | 恒设置 ❌ 触发预检 | 恒设置 ❌ | 恒设置 ❌ |
| 非 2xx 的 detail | 取 `errBody.detail \|\| HTTP n` | 同 | 同 | 同 |
| 204 处理 | 返回 null | 同 | 同 | 同 |
| Failed to fetch 识别 | 有（→ status -1） | 同 | 同 | 同 |
| APIError.isConnectionError | status -1/0 | 同 | 同 | 同 |
| 其他网络错误 | 包成 status -2 | 同 | 同 | 同 |
| 连接提示文案 | "无法连接游戏服务器" | 同 | 同 | "无法连接服务，请确认后端已启动" |

结论：4 个封装**逻辑基本同构**，实际差异只有三类：① GET 是否带 Content-Type（P3-1）；② 连接失败文案；③ APIError 类定义位置不同（knowledge 在 request 之前定义，无功能差异）。

### 4.2 对公网跨域的影响评估

1. **HEAD 版（`allow_origins=["*"]`）**：任何来源都能读到 API，CORS 不会失败；`file://`（Origin: null）也放行。真正的公网障碍是 P2-2 的硬编码 `127.0.0.1`（混合内容 + 回环地址），与 CORS 无关。
2. **GET 预检（P3-1）**：HEAD 后端能正确应答 OPTIONS（实测 200 + max-age 600），因此只是性能损耗；若公网链路经过 CDN/WAF 且对 OPTIONS 或 `Access-Control-Request-Headers` 处理不当时，才会从"慢"变成"失败"——改成条件 Content-Type 后该风险消失。
3. **流式/凭证**：全站不使用 cookie/凭证，`allow_origins=["*"]` 与 `allow_credentials` 不冲突；4 个 api.js 也未传 `credentials`，无需 CORS 凭证配置。
4. **非 JSON 错误响应**：网关 502/504 返回 HTML 时，`resp.json()` 失败 → detail 回落为 `HTTP 502`，前端能显示但不精确；不影响主流程。
5. **工作区新 CORS 白名单**（未提交，见第 5 节）：只放行项目 GitHub Pages/本机端口，超出白名单的来源浏览器侧表现为 fetch 失败 → 前端统一提示"无法连接游戏服务器"（提示可读，但看不到真实原因），部署新域名时需同步 `CORS_ORIGINS`。

## 5. 审计期间发现的并发未提交改动（重要：基线漂移）

审计过程中（12:00–12:04 快照）工作区出现**他人未提交改动**，后端进程也被重启（新进程启动时间 11:59:46，随后 `/api/health` 存在），说明同一仓库有其他协作者在并行改造。此后工作区仍在持续变化（12:04 又新增 `deploy/`、`scripts/`、`Procfile` 等部署文件），本报告不纳入这些后续改动；**第 0–4 节的计数与结论均以 HEAD 基线为准**。记录如下，供主线合并时回归：

- 新增未跟踪文件：根目录 `api-config.js`；后端 `config.py`、`capacity.py`、`middleware.py`、`.env.example`、`requirements*.txt`（12:04 后另有 `deploy/`、`scripts/`、`Procfile` 等，属他人后续改动）。
- 修改未提交：`theater-module/anti-fraud-game/api.py`（lifespan、CORS 白名单、限流/请求体限制中间件、`/api/health`、production 下关 `/api/games` 与 docs）、4 个模块 `api.js`（改读 `window.ARK_API_CONFIG`、GET 去掉 Content-Type）、4 个 HTML（新增 `<script src="api-config.js">`，BOM 前缀）、battle 的 `engine.py/intent.py`（Python 3.10 assert_never 兼容，不影响协议）。
- 协议影响：**后端业务响应模型未变**。我在新进程上把四模块主要 GET/POST 全部重跑一遍（场景 9 条、剧场 start/advance/delete、实战营 start/reply/abort/delete、海龟汤 puzzles/start/ask/hint/reveal/delete、知识库 topics/quiz/submit），状态码与字段集与第 1 节一致；`/api/health` 三模块会话数最后为 0。

该在途改动带来的新增风险（单列，不计入第 0 节基线计数）：

- **P2-W1 公网地址写死为临时隧道域名**：`api-config.js:23` `DEPLOYED_API_BASE = 'https://searches-alleged-stay-zshops.trycloudflare.com'`。这是 Cloudflare Quick Tunnel 的随机域名，隧道每次重启域名都会变；一旦变化，公网前端所有请求 404/DNS 失败（前端表现为"无法连接"）。建议改用命名隧道/固定域名，或部署时注入，不要提交临时域名。
- **P3-W1 配置缺失时静默降级为相对路径**：4 个 api.js 均 `(window.ARK_API_CONFIG && window.ARK_API_CONFIG.baseUrl) || ''`；若新页面漏引 `api-config.js`，BASE_URL 为空串，请求会打到静态站点自身（404/HTML），前端只看到 `HTTP 404`，难定位。建议兜底 `'http://127.0.0.1:8000'` 并在控制台告警。当前 4 个 HTML 均已正确先引入 `api-config.js`（已验证脚本顺序）。
- **P3-W2 新 CORS 白名单拒绝 `Origin: null`（file:// 直开）**：新中间件实测 `OPTIONS Origin: http://127.0.0.1:5500` 200、`http://localhost:8080` 200、`https://orionfy.github.io` 200，但 `Origin: null` 返回 400 且无 `access-control-allow-origin`。若用户直接双击打开 HTML（file://），所有模块会显示"无法连接游戏服务器"；README 规定用 `python -m http.server 5500` 打开，故按 P3 记录。建议文档明确"不能 file:// 直开"，或按需放行 `null`。
- 已随该改动**修复**的基线问题：P2-2（硬编码地址）、P3-1（GET 预检）。另新增的 413/429/503 JSON 错误（实测 413 `{"detail":"请求体过大（上限 65536 字节）"}` 且带 CORS 头）能被现有前端通用错误分支识别，未发现协议不兼容；OPTIONS 不计入限流、CORS 位于最外层（错误响应也带跨域头），属正确设计。

## 6. "前端无需修改"确认项（协议层）

1. **闯关剧场 GameState**：`/api/scenarios` 列表、`POST /game/start`、`GET /node`、`POST /advance`、`POST /choice`（含 `"报警"`）、`DELETE /game/{id}` 的请求/响应字段与前端完全对应；9 个场景全部可走通，ending 结构、category 枚举、choice id/target 均一致，**前端渲染不需要改**（P3-9 仅改静态文案）。
2. **话术实战营 BattleState**：scenarios 列表、start/reply/abort/delete、feedback/scanner/scammer_state/result 嵌套结构、S/A/B/C/D/F 与 4 类结果枚举全部一致，**前端不需要改**（P3-6 是展示字段取舍，不是协议错误）。
3. **反诈海龟汤**：puzzles/start/ask/hint/reveal/delete 全部一致，answer 四值、hint 的 remaining/exhausted、reveal result 的 missed_clues/lessons 全被正确处理，**前端不需要改**。
4. **反诈知识库**：主题详情、quiz 下发（无泄题）、submit 判分与 review 结构、rating 四档全部一致，**除 P2-1（摘要搜索）与 P3-4（group 分类）外不需要改**。
5. **四个 api.js 的超时/错误/204 处理语义**与后端实际行为（10s 内响应、错误均为 JSON `{"detail": ...}`）匹配，无需为协议改结构。
6. 所有 POST 会话创建接口均返回唯一 ID 且可用对应 DELETE 清理（实测删除后 404、`/api/health` 会话计数归零），前端退出/清理调用路径正确（P3-7 只是"结算后未调用"，不是协议问题）。

## 7. 复现方式（审计实际使用的命令形态）

```powershell
# 工作目录
cd C:\Users\12839\Desktop\dachuang\fanzha-ark
[Console]::OutputEncoding=[System.Text.Encoding]::UTF8; $env:PYTHONIOENCODING='utf-8'

# 真实调用（示例：海龟汤全流程；其他模块同理）
$code = @'
import httpx, json
B='http://127.0.0.1:8000'; c=httpx.Client(timeout=20)
r=c.get(B+'/api/soup/puzzles'); print(r.status_code)
s=c.post(B+'/api/soup/start', json={"puzzle_id":"1"}).json(); sid=s['session_id']
a=c.post(f'{B}/api/soup/{sid}/ask', json={"text":"骗子是怎么知道订单信息的？"}).json()
print(json.dumps(a, ensure_ascii=False))
fin=c.post(f'{B}/api/soup/{sid}/reveal').json(); print(json.dumps(fin['result'], ensure_ascii=False)[:400])
c.delete(f'{B}/api/soup/{sid}')
'@
$code | & .\theater-module\anti-fraud-game\.venv\Scripts\python.exe -

# curl 等价示例
curl -s http://127.0.0.1:8000/api/knowledge/topics
curl -s -X POST http://127.0.0.1:8000/api/battle/start -H "Content-Type: application/json" -d '{"scenario_id":"1","player_name":"测试"}'
curl -s -X DELETE http://127.0.0.1:8000/api/game/<game_id>

# CORS 预检
curl -s -i -X OPTIONS http://127.0.0.1:8000/api/battle/scenarios `
  -H "Origin: http://127.0.0.1:5500" -H "Access-Control-Request-Method: GET" `
  -H "Access-Control-Request-Headers: content-type"
```

## 8. 清理与残留

- 审计中创建的所有 theater 对局、battle 对局、soup 会话均已 DELETE（含异常分支重试）；期间伴随一次后端重启，重启前残留的会话已随进程内存清空。
- 结束核对：`GET /api/health` → `"sessions": {"theater": 0, "battle": 0, "soup": 0}`；未修改任何源码/数据文件（除本报告），未 commit。
- 说明：`_audit/` 下另有其他协作者的文件（`theater_walk.py` 等），本审计未改动。
