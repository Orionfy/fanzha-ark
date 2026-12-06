# 闯关剧场（theater）全场景节点图审计与通关路径报告

> 任务：B 组 task-3「闯关剧场全场景节点图审计与通关路径生成」  
> 审计员：theater-graph-analyst ｜ 审计时间：2026-12-06 12:08:01  
> 被测后端：`http://127.0.0.1:8000`（复用已运行实例；**本审计未重启后端、未占用 8000 端口**）  
> 数据源：`theater-module/anti-fraud-game/scenarios/__init__.py` 的 `scenarios` 注册表（9 场景）  
> 仓库：`fanzha-ark` ｜ git HEAD `ec85032`（分支 `main`）  
> Python：3.10.11（`theater-module/anti-fraud-game/.venv/Scripts/python.exe`）  
> 脚本：`_audit/theater_walk.py`（只读审计；本报告由该脚本生成，可复现）  

## 1. 结论摘要

- **9 个场景全部存在至少一条可达结局，真实 HTTP 完整通关 9/9 成功**（全部按 `POST /api/game/start → advance/choice → is_ending=true → DELETE` 端到端跑通）。
- 静态审计：扫描 **9 个场景 / 450 个节点 / 92 条结局数据**，节点类型分布见第 2 节；可达结局数据 44/92 条，可达结局节点 88/88 个。
- **不可达节点 0 个**（其中不可达结局节点 0 个）；仅能通过“报警”到达的节点 6 个；可达但无法通向任何结局的死路节点 0 个。
- **缺陷/异常项合计 11 项**：P1（阻断/坏数据）0 项、P2（数据缺陷/体验受损）8 项、P3（低风险/一致性建议）3 项，明细见第 6 节。
- 结局数据从未被任何 ending 节点引用（玩家永远解锁不了）共 **48 条 / 92 条（52%）**，详见第 5 节各场景“未被引用结局”。
- 关键结论：9 个场景**均无坏跳转、无孤儿节点、无卡死节点、无缺失结局节点**（P1 = 0），可直接用于演示；数据层面的主要问题是**大量已写好的结局文案未接到节点图**（P2）。
- 9 个场景的通关操作序列全部生成并经真实 HTTP 验证，可直接复制给 E2E 脚本使用（第 3 节）。

## 2. 数据总览（静态审计）

| 场景ID | 名称 | 节点数 | auto | choice | ending节点 | 结局数据条数 | 被引用 | 可达结局节点 | alert_node | 最短通关步数 |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 理赔诈骗 | 91 | 48 | 34 | 9 | 13 | 5 | 9 | `23` | 4 |
| 2 | 裸聊诈骗 | 94 | 46 | 29 | 19 | 14 | 4 | 19 | `alert_police` | 2 |
| 3 | 黄牛票诈骗 | 30 | 17 | 6 | 7 | 10 | 4 | 7 | `—` | 3 |
| 4 | 假冒名牌诈骗 | 29 | 15 | 8 | 6 | 10 | 4 | 6 | `—` | 2 |
| 5 | 杀猪盘诈骗 | 66 | 34 | 17 | 15 | 12 | 7 | 15 | `alert_police` | 2 |
| 6 | 刷单返利诈骗 | 42 | 21 | 10 | 11 | 11 | 6 | 11 | `alert_police` | 2 |
| 7 | 冒充公检法诈骗 | 31 | 15 | 7 | 9 | 12 | 4 | 9 | `alert_police` | 2 |
| 8 | AI 换脸诈骗 | 37 | 21 | 10 | 6 | 5 | 5 | 6 | `police_alert` | 5 |
| 9 | 游戏账号交易诈骗 | 30 | 16 | 8 | 6 | 5 | 5 | 6 | `police_alert` | 5 |

- 合计：节点 **450** 个；结局数据 **92** 条（被节点引用 **44** 条、可达 **44** 条）；ending 节点 **88** 个（可达 88 个）。
- 最短通关步数口径 = `advance` 请求数 + `choice` 请求数（不含 start / DELETE）；结局取所有可达结局中步数最少者，同分优先更好的结局 category。

## 3. 9 场景通关操作序列（可直接复用）

约定：`start` = `POST /api/game/start`（body 见第 4.1 节）；`advance` = `POST /api/game/{game_id}/advance`；`choice="N"` = `POST /api/game/{game_id}/choice`，body `{"choice": "N"}`。到达 `is_ending=true` 后调用 `DELETE /api/game/{game_id}` 清理。

### 3.1 机器可读序列（JSON，供 E2E 脚本直接消费）

```json
{
  "1": {
    "name": "理赔诈骗",
    "actions": [
      "advance",
      "choice:1",
      "advance",
      "choice:2"
    ],
    "start_node": "0",
    "ending_node": "20",
    "ending_id": "4",
    "ending_title": "理赔诈骗结局：反诈先锋",
    "category": "perfect",
    "node_path": [
      "0",
      "0-1",
      "0-2",
      "wechat_choice",
      "20"
    ],
    "uses_alert": false,
    "alert_branch": {
      "walk_to_choice_node": [
        "advance",
        "choice:1",
        "advance",
        "choice:1",
        "advance",
        "choice:2",
        "advance",
        "choice:1",
        "advance",
        "choice:1",
        "advance"
      ],
      "choice_node": "12",
      "alert_action": "choice:\"报警\"",
      "alert_node": "23",
      "after_alert_to_ending": [
        "advance"
      ],
      "final_node": "23_end"
    }
  },
  "2": {
    "name": "裸聊诈骗",
    "actions": [
      "advance",
      "choice:2"
    ],
    "start_node": "0",
    "ending_node": "3",
    "ending_id": "4",
    "ending_title": "裸聊诈骗结局：反诈英雄",
    "category": "perfect",
    "node_path": [
      "0",
      "1",
      "3"
    ],
    "uses_alert": false,
    "alert_branch": {
      "walk_to_choice_node": [
        "advance",
        "choice:1",
        "advance",
        "choice:1",
        "advance",
        "choice:1",
        "advance",
        "choice:2",
        "advance",
        "choice:1",
        "advance",
        "choice:1",
        "advance",
        "choice:1",
        "advance",
        "advance"
      ],
      "choice_node": "43",
      "alert_action": "choice:\"报警\"",
      "alert_node": "alert_police",
      "after_alert_to_ending": [],
      "final_node": "alert_police"
    }
  },
  "3": {
    "name": "黄牛票诈骗",
    "actions": [
      "advance",
      "advance",
      "choice:3"
    ],
    "start_node": "0",
    "ending_node": "5",
    "ending_id": "3",
    "ending_title": "黄牛票诈骗结局：及时止损",
    "category": "normal",
    "node_path": [
      "0",
      "1",
      "2",
      "5"
    ],
    "uses_alert": false,
    "best_ending_route": {
      "actions": [
        "advance",
        "advance",
        "choice:4",
        "advance",
        "choice:1",
        "advance"
      ],
      "ending_node": "28",
      "ending_id": "4",
      "ending_title": "黄牛票诈骗结局：幸运儿",
      "category": "perfect"
    }
  },
  "4": {
    "name": "假冒名牌诈骗",
    "actions": [
      "advance",
      "choice:2"
    ],
    "start_node": "0",
    "ending_node": "3",
    "ending_id": "3",
    "ending_title": "假冒名牌诈骗结局：及时止损",
    "category": "normal",
    "node_path": [
      "0",
      "1",
      "3"
    ],
    "uses_alert": false
  },
  "5": {
    "name": "杀猪盘诈骗",
    "actions": [
      "advance",
      "choice:2"
    ],
    "start_node": "0",
    "ending_node": "3",
    "ending_id": "3",
    "ending_title": "杀猪盘诈骗结局：及时止损",
    "category": "normal",
    "node_path": [
      "0",
      "1",
      "3"
    ],
    "uses_alert": false,
    "best_ending_route": {
      "actions": [
        "advance",
        "choice:1",
        "advance",
        "choice:3"
      ],
      "ending_node": "8",
      "ending_id": "4",
      "ending_title": "杀猪盘诈骗结局：反诈先锋",
      "category": "perfect"
    },
    "alert_branch": {
      "walk_to_choice_node": [
        "advance",
        "choice:1",
        "advance",
        "choice:1",
        "advance",
        "choice:1",
        "advance",
        "choice:1",
        "advance",
        "choice:1",
        "advance",
        "choice:1",
        "advance",
        "choice:1",
        "advance",
        "choice:1",
        "advance",
        "choice:1",
        "advance"
      ],
      "choice_node": "42",
      "alert_action": "choice:\"报警\"",
      "alert_node": "alert_police",
      "after_alert_to_ending": [],
      "final_node": "alert_police"
    }
  },
  "6": {
    "name": "刷单返利诈骗",
    "actions": [
      "advance",
      "choice:3"
    ],
    "start_node": "0",
    "ending_node": "4",
    "ending_id": "3",
    "ending_title": "刷单返利诈骗结局：及时止损",
    "category": "normal",
    "node_path": [
      "0",
      "1",
      "4"
    ],
    "uses_alert": false,
    "best_ending_route": {
      "actions": [
        "advance",
        "choice:1",
        "advance",
        "choice:3"
      ],
      "ending_node": "8",
      "ending_id": "4",
      "ending_title": "刷单返利诈骗结局：反诈先锋",
      "category": "perfect"
    },
    "alert_branch": {
      "walk_to_choice_node": [
        "advance",
        "choice:1",
        "advance",
        "choice:1",
        "advance",
        "choice:1",
        "advance",
        "choice:1",
        "advance",
        "choice:1",
        "advance",
        "choice:1",
        "advance"
      ],
      "choice_node": "26",
      "alert_action": "choice:\"报警\"",
      "alert_node": "alert_police",
      "after_alert_to_ending": [],
      "final_node": "alert_police"
    }
  },
  "7": {
    "name": "冒充公检法诈骗",
    "actions": [
      "advance",
      "choice:3"
    ],
    "start_node": "0",
    "ending_node": "4",
    "ending_id": "3",
    "ending_title": "冒充公检法诈骗结局：及时止损",
    "category": "normal",
    "node_path": [
      "0",
      "1",
      "4"
    ],
    "uses_alert": false,
    "best_ending_route": {
      "actions": [
        "advance",
        "choice:1",
        "advance",
        "choice:3"
      ],
      "ending_node": "8",
      "ending_id": "4",
      "ending_title": "冒充公检法诈骗结局：反诈先锋",
      "category": "perfect"
    },
    "alert_branch": {
      "walk_to_choice_node": [
        "advance",
        "choice:1",
        "advance",
        "choice:1",
        "advance"
      ],
      "choice_node": "9",
      "alert_action": "choice:\"报警\"",
      "alert_node": "alert_police",
      "after_alert_to_ending": [],
      "final_node": "alert_police"
    }
  },
  "8": {
    "name": "AI 换脸诈骗",
    "actions": [
      "advance",
      "choice:2",
      "advance",
      "choice:3",
      "advance"
    ],
    "start_node": "0",
    "ending_node": "11_end",
    "ending_id": "2",
    "ending_title": "AI 换脸结局：及时止损",
    "category": "normal",
    "node_path": [
      "0",
      "0-1",
      "2",
      "2-1",
      "13",
      "11_end"
    ],
    "uses_alert": false,
    "best_ending_route": {
      "actions": [
        "advance",
        "choice:2",
        "advance",
        "choice:2",
        "advance",
        "advance",
        "choice:1",
        "advance"
      ],
      "ending_node": "10_end",
      "ending_id": "4",
      "ending_title": "AI 换脸结局：反诈先锋",
      "category": "perfect"
    },
    "alert_branch": {
      "walk_to_choice_node": [
        "advance",
        "choice:1",
        "advance"
      ],
      "choice_node": "1-1",
      "alert_action": "choice:\"报警\"",
      "alert_node": "police_alert",
      "after_alert_to_ending": [
        "advance"
      ],
      "final_node": "10_end"
    }
  },
  "9": {
    "name": "游戏账号交易诈骗",
    "actions": [
      "advance",
      "choice:1",
      "advance",
      "choice:1",
      "advance"
    ],
    "start_node": "0",
    "ending_node": "11_end",
    "ending_id": "4",
    "ending_title": "账号交易结局：体面退坑",
    "category": "perfect",
    "node_path": [
      "0",
      "0-1",
      "1",
      "1-1",
      "11",
      "11_end"
    ],
    "uses_alert": false
  }
}
```

### 3.2 一页速查（E2E 可直接照做）

| 场景ID | 名称 | 结局节点 | ending_id | 结局 category | 步数 | 操作序列（从 start 后依次执行） |
|---|---|---|---|---|---|---|
| 1 | 理赔诈骗 | `20` | 4 | perfect | 4 | `advance → choice="1" → advance → choice="2"` |
| 2 | 裸聊诈骗 | `3` | 4 | perfect | 2 | `advance → choice="2"` |
| 3 | 黄牛票诈骗 | `5` | 3 | normal | 3 | `advance → advance → choice="3"` |
| 4 | 假冒名牌诈骗 | `3` | 3 | normal | 2 | `advance → choice="2"` |
| 5 | 杀猪盘诈骗 | `3` | 3 | normal | 2 | `advance → choice="2"` |
| 6 | 刷单返利诈骗 | `4` | 3 | normal | 2 | `advance → choice="3"` |
| 7 | 冒充公检法诈骗 | `4` | 3 | normal | 2 | `advance → choice="3"` |
| 8 | AI 换脸诈骗 | `11_end` | 2 | normal | 5 | `advance → choice="2" → advance → choice="3" → advance` |
| 9 | 游戏账号交易诈骗 | `11_end` | 4 | perfect | 5 | `advance → choice="1" → advance → choice="1" → advance` |

> 注：以上均已在真实 HTTP 上逐场景跑通并校验 `node_id`（见 4.2 汇总）；若 E2E 需要「完美/更好 category」结局，3.1 JSON 中不同主序列的 `best_ending_route` 提供了备选路线。

### 3.3 逐场景步骤说明

#### 场景 1：理赔诈骗

- 主序列结局：节点 `20`（ending_id='4'，category='perfect'，title=《理赔诈骗结局：反诈先锋》）
- 步数：**4** 步（advance 2 次、choice 2 次）
- 操作序列：`advance → choice="1" → advance → choice="2"`
- 节点序列：`0 → 0-1 → 0-2 → wechat_choice → 20`
- 报警分支（可验证 alert_node）：走到节点 `12`：`advance → choice="1" → advance → choice="1" → advance → choice="2" → advance → choice="1" → advance → choice="1" → advance` → `choice="报警"` → 节点 `23` → 继续 `advance` 到结局节点 `23_end`

#### 场景 2：裸聊诈骗

- 主序列结局：节点 `3`（ending_id='4'，category='perfect'，title=《裸聊诈骗结局：反诈英雄》）
- 步数：**2** 步（advance 1 次、choice 1 次）
- 操作序列：`advance → choice="2"`
- 节点序列：`0 → 1 → 3`
- 报警分支（可验证 alert_node）：走到节点 `43`：`advance → choice="1" → advance → choice="1" → advance → choice="1" → advance → choice="2" → advance → choice="1" → advance → choice="1" → advance → choice="1" → advance → advance` → `choice="报警"` → 节点 `alert_police`（报警节点即结局）

#### 场景 3：黄牛票诈骗

- 主序列结局：节点 `5`（ending_id='3'，category='normal'，title=《黄牛票诈骗结局：及时止损》）
- 步数：**3** 步（advance 2 次、choice 1 次）
- 操作序列：`advance → advance → choice="3"`
- 节点序列：`0 → 1 → 2 → 5`
- 最优结局路线（category 更优）：节点 `28`（ending_id='4'，category='perfect'，title=《黄牛票诈骗结局：幸运儿》），6 步：`advance → advance → choice="4" → advance → choice="1" → advance`

#### 场景 4：假冒名牌诈骗

- 主序列结局：节点 `3`（ending_id='3'，category='normal'，title=《假冒名牌诈骗结局：及时止损》）
- 步数：**2** 步（advance 1 次、choice 1 次）
- 操作序列：`advance → choice="2"`
- 节点序列：`0 → 1 → 3`

#### 场景 5：杀猪盘诈骗

- 主序列结局：节点 `3`（ending_id='3'，category='normal'，title=《杀猪盘诈骗结局：及时止损》）
- 步数：**2** 步（advance 1 次、choice 1 次）
- 操作序列：`advance → choice="2"`
- 节点序列：`0 → 1 → 3`
- 最优结局路线（category 更优）：节点 `8`（ending_id='4'，category='perfect'，title=《杀猪盘诈骗结局：反诈先锋》），4 步：`advance → choice="1" → advance → choice="3"`
- 报警分支（可验证 alert_node）：走到节点 `42`：`advance → choice="1" → advance → choice="1" → advance → choice="1" → advance → choice="1" → advance → choice="1" → advance → choice="1" → advance → choice="1" → advance → choice="1" → advance → choice="1" → advance` → `choice="报警"` → 节点 `alert_police`（报警节点即结局）

#### 场景 6：刷单返利诈骗

- 主序列结局：节点 `4`（ending_id='3'，category='normal'，title=《刷单返利诈骗结局：及时止损》）
- 步数：**2** 步（advance 1 次、choice 1 次）
- 操作序列：`advance → choice="3"`
- 节点序列：`0 → 1 → 4`
- 最优结局路线（category 更优）：节点 `8`（ending_id='4'，category='perfect'，title=《刷单返利诈骗结局：反诈先锋》），4 步：`advance → choice="1" → advance → choice="3"`
- 报警分支（可验证 alert_node）：走到节点 `26`：`advance → choice="1" → advance → choice="1" → advance → choice="1" → advance → choice="1" → advance → choice="1" → advance → choice="1" → advance` → `choice="报警"` → 节点 `alert_police`（报警节点即结局）

#### 场景 7：冒充公检法诈骗

- 主序列结局：节点 `4`（ending_id='3'，category='normal'，title=《冒充公检法诈骗结局：及时止损》）
- 步数：**2** 步（advance 1 次、choice 1 次）
- 操作序列：`advance → choice="3"`
- 节点序列：`0 → 1 → 4`
- 最优结局路线（category 更优）：节点 `8`（ending_id='4'，category='perfect'，title=《冒充公检法诈骗结局：反诈先锋》），4 步：`advance → choice="1" → advance → choice="3"`
- 报警分支（可验证 alert_node）：走到节点 `9`：`advance → choice="1" → advance → choice="1" → advance` → `choice="报警"` → 节点 `alert_police`（报警节点即结局）

#### 场景 8：AI 换脸诈骗

- 主序列结局：节点 `11_end`（ending_id='2'，category='normal'，title=《AI 换脸结局：及时止损》）
- 步数：**5** 步（advance 3 次、choice 2 次）
- 操作序列：`advance → choice="2" → advance → choice="3" → advance`
- 节点序列：`0 → 0-1 → 2 → 2-1 → 13 → 11_end`
- 最优结局路线（category 更优）：节点 `10_end`（ending_id='4'，category='perfect'，title=《AI 换脸结局：反诈先锋》），8 步：`advance → choice="2" → advance → choice="2" → advance → advance → choice="1" → advance`
- 报警分支（可验证 alert_node）：走到节点 `1-1`：`advance → choice="1" → advance` → `choice="报警"` → 节点 `police_alert` → 继续 `advance` 到结局节点 `10_end`

#### 场景 9：游戏账号交易诈骗

- 主序列结局：节点 `11_end`（ending_id='4'，category='perfect'，title=《账号交易结局：体面退坑》）
- 步数：**5** 步（advance 3 次、choice 2 次）
- 操作序列：`advance → choice="1" → advance → choice="1" → advance`
- 节点序列：`0 → 0-1 → 1 → 1-1 → 11 → 11_end`

## 4. 真实 HTTP 端到端验证

- 后端连通性：`GET http://127.0.0.1:8000/api/scenarios` → status=200，返回场景数=9，耗时 12.7 ms。
- 运行实例：`GET /api/health` → status=200，version=1.0.0，env=production，uptime=173s，当前内存会话数={"theater": 1, "battle": 0, "soup": 0}（会话数可能包含其它并发工作的临时会话）。
- 限流与节流：本次 E2E 共发起 116 次 HTTP 调用，因后端限流收到 **429 并自动重试 0 次**，网络层重试 0 次；脚本按响应头 Retry-After 退避后全部完成，未影响通关结论。
  - 说明：审计期间后端运行实例被并发工作更新并重启（工作树新增 `middleware.py` 限流/安全中间件且 `api.py` 被改写；`/api/health` 的 env 由 development 变为 production），审计员**未参与重启**，仅以节流+重试适配；该事实不影响节点图数据与通关协议结论。

### 4.1 场景 3（黄牛票诈骗）完整请求/响应追踪（含真实 node_id）

请求序列（真实执行，`game_id` 为一次性会话，结束后已 DELETE 清理）：

| # | 请求 | 请求体 | HTTP | 响应 node_id | type | is_ending |
|---|---|---|---|---|---|---|
| 1 | POST `/api/game/start` | `{"name": "测试员", "gender": "1", "identity": "2", "scenario_id": "3"}` | 200 | `0` | auto | False |
| 2 | POST `/api/game/{game_id}/advance` | - | 200 | `1` | auto | False |
| 3 | POST `/api/game/{game_id}/advance` | - | 200 | `2` | choice | False |
| 4 | POST `/api/game/{game_id}/choice` | `{"choice": "3"}` | 200 | `5` | ending | True |

- 会话 game_id（本次运行）：`b48edad3-19ab-4546-a2db-c5601513af8c`
- start 请求体：`{"name": "测试员", "gender": "1", "identity": "2", "scenario_id": "3"}`
- 结局响应 `ending` 结构（完整 JSON）：

```json
{
  "node_id": "5",
  "type": "ending",
  "is_ending": true,
  "ending": {
    "ending_id": "3",
    "title": "黄牛票诈骗结局：及时止损",
    "category": "normal",
    "paragraphs_count": 2,
    "achievement": "明智之选"
  }
}
```

- `DELETE /api/game/{game_id}` → `{"status": 200, "body": {"message": "游戏已结束"}, "after_get_status": 404}`；删除后再 GET 节点返回 404（会话已释放）。

### 4.2 9 场景真实通关汇总

| 场景ID | 名称 | 结果 | 步数 | 请求数 | 耗时ms | 到达结局节点 | ending_id | category | 断言/清理 |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 理赔诈骗 | ✅ PASS | 4 | 9 | 1245.1 | `20` | 4 | perfect | DELETE=200, 删除后GET=404 |
| 2 | 裸聊诈骗 | ✅ PASS | 2 | 7 | 1008.9 | `3` | 4 | perfect | DELETE=200, 删除后GET=404 |
| 3 | 黄牛票诈骗 | ✅ PASS | 3 | 8 | 1169.0 | `5` | 3 | normal | DELETE=200, 删除后GET=404 |
| 4 | 假冒名牌诈骗 | ✅ PASS | 2 | 7 | 1027.5 | `3` | 3 | normal | DELETE=200, 删除后GET=404 |
| 5 | 杀猪盘诈骗 | ✅ PASS | 2 | 7 | 1059.6 | `3` | 3 | normal | DELETE=200, 删除后GET=404 |
| 6 | 刷单返利诈骗 | ✅ PASS | 2 | 7 | 1022.8 | `4` | 3 | normal | DELETE=200, 删除后GET=404 |
| 7 | 冒充公检法诈骗 | ✅ PASS | 2 | 7 | 1044.5 | `4` | 3 | normal | DELETE=200, 删除后GET=404 |
| 8 | AI 换脸诈骗 | ✅ PASS | 5 | 10 | 1478.4 | `11_end` | 2 | normal | DELETE=200, 删除后GET=404 |
| 9 | 游戏账号交易诈骗 | ✅ PASS | 5 | 10 | 1479.1 | `11_end` | 4 | perfect | DELETE=200, 删除后GET=404 |

全部 9 个场景：从 start 到 is_ending=true 的每一步响应 `node_id`/`type`/`choices`/`next`/`scenario_id`/`scenario_name`/`image_dir` 均与静态场景图一致，无 4xx/5xx、无协议字段缺失；结局 `ending` 结构与 `endings` 数据逐字段一致。

### 4.3 协议与边界探测（真实请求）

| # | 探测项 | 预期 | 结果 | 实际响应摘要 |
|---|---|---|---|---|
| 1 | GET /api/scenarios 与注册表一致且不剧透 | ids 顺序一致、响应不含 scenario/endings 字段 | ✅ PASS | status=200, count=9, ids=['1', '2', '3', '4', '5', '6', '7', '8', '9'], 含节点/结局泄露=False |
| 2 | 场景3 start/POST 校验：初始节点=0、GET node 只读、auto 节点 choice 返回 400 | node_id=0；GET 不推进；choice→400 当前节点不支持选择 | ✅ PASS | node_id=0, type=auto, GET只读=True, choice_status=400 |
| 3 | 场景3 choice 节点边界：非法选择/提示推进/报警均 400 且状态不受影响 | 四类非法请求均 400，节点停留在 2 | ✅ PASS | choice=99→选择无效; choice=0→选择无效; choice=abc→选择必须是数字; choice 节点 advance→当前节点不支持自动推进; 场景3 报警（无 alert_node）→当前节点不支持报警 |
| 4 | 场景3 非法请求后节点未被推进 | node_id 仍为 2 | ✅ PASS | node_id=2 |
| 5 | 报警分支真实跳转（allow_alert → alert_node） | 200 且 node_id==alert_node | ✅ PASS | 场景1 节点 12 选择“报警”→ status=200, node_id=23（期望 23） |
| 6 | 不存在 game_id：GET/DELETE/advance/choice 均 404（无 5xx） | 全部 404 | ✅ PASS | statuses=[404, 404, 404, 404] |
| 7 | 结局节点上的 advance/choice 均 400（防止结局后再推进） | is_ending=true；advance→400；choice→400 | ✅ PASS | is_ending=True, advance=400(当前节点不支持自动推进), choice=400(当前节点不支持选择) |

协议探测 7 项全部通过；审计期间未观察到任何 4xx/5xx 协议异常（非法请求返回符合预期的 400/404，且不改变游戏状态）。

## 5. 节点图静态审计明细（逐场景）

### 场景 1：理赔诈骗（theater-module/anti-fraud-game/scenarios/claim_fraud.py）

- 节点：**91**（auto 48 / choice 34 / ending 9）；结局数据 **13** 条（被引用 5 条，可达 5 条）。
- alert_node：`23`；allow_alert 节点 2 个（其中可达 2 个），目标节点类型 auto（合法），报警后可达结局：是
- 可达性：从 `"0"` 可达 91/91 节点；不可达 0 个。
- 仅“报警”后可达的节点：`23`、`23_end`
- 未被任何 ending 节点引用的结局数据 8 条：6, 7, 8, 9, 10, 11, 12, 13
- 结局 category 分布：{"bad": 2, "normal": 1, "perfect": 2, "hidden": 2, "special": 2, "tragic": 2, "accident": 2}
- 本场景缺陷/异常 **2** 项：
  - **[P3][ENDING_NO_CONTENT]** 9 个 ending 节点未写 content（前端与 CLI 均以 endings 数据渲染结局，不影响显示，但与其它含 content 的 ending 节点风格不一致）：19-quick、20-verify、17、18、19、20、21、22_end、23_end（theater-module/anti-fraud-game/scenarios/claim_fraud.py）
  - **[P2][ENDING_DATA_UNREFERENCED]** 8 条结局数据从未被任何 ending 节点引用（玩家无法解锁）：6, 7, 8, 9, 10, 11, 12, 13（theater-module/anti-fraud-game/endings/claim_fraud/endings.py:58）

### 场景 2：裸聊诈骗（theater-module/anti-fraud-game/scenarios/sextortion_fraud.py）

- 节点：**94**（auto 46 / choice 29 / ending 19）；结局数据 **14** 条（被引用 4 条，可达 4 条）。
- alert_node：`alert_police`；allow_alert 节点 13 个（其中可达 13 个），目标节点类型 ending（合法），报警后可达结局：是
- 可达性：从 `"0"` 可达 94/94 节点；不可达 0 个。
- 仅“报警”后可达的节点：`alert_police`
- 未被任何 ending 节点引用的结局数据 10 条：5, 6, 7, 8, 9, 10, 11, 12, 13, 14
- 结局 category 分布：{"bad": 2, "normal": 1, "perfect": 2, "hidden": 2, "special": 2, "tragic": 2, "accident": 2, "redemption": 1}
- 本场景缺陷/异常 **1** 项：
  - **[P2][ENDING_DATA_UNREFERENCED]** 10 条结局数据从未被任何 ending 节点引用（玩家无法解锁）：5, 6, 7, 8, 9, 10, 11, 12, 13, 14（theater-module/anti-fraud-game/endings/sextortion_fraud/endings.py:46）

### 场景 3：黄牛票诈骗（theater-module/anti-fraud-game/scenarios/ticket_fraud.py）

- 节点：**30**（auto 17 / choice 6 / ending 7）；结局数据 **10** 条（被引用 4 条，可达 4 条）。
- alert_node：未配置（null）；allow_alert 节点 0 个
- 报警入口：本场景未设计报警分支（无 alert_node 且无 allow_alert 节点），数据一致。
- 可达性：从 `"0"` 可达 30/30 节点；不可达 0 个。
- 未被任何 ending 节点引用的结局数据 6 条：5, 6, 7, 8, 9, 10
- 结局 category 分布：{"bad": 2, "normal": 1, "perfect": 2, "special": 2, "tragic": 1, "accident": 1, "hidden": 1}
- 本场景缺陷/异常 **1** 项：
  - **[P2][ENDING_DATA_UNREFERENCED]** 6 条结局数据从未被任何 ending 节点引用（玩家无法解锁）：5, 6, 7, 8, 9, 10（theater-module/anti-fraud-game/endings/ticket_fraud/endings.py:43）

### 场景 4：假冒名牌诈骗（theater-module/anti-fraud-game/scenarios/counterfeit_fraud.py）

- 节点：**29**（auto 15 / choice 8 / ending 6）；结局数据 **10** 条（被引用 4 条，可达 4 条）。
- alert_node：未配置（null）；allow_alert 节点 0 个
- 报警入口：本场景未设计报警分支（无 alert_node 且无 allow_alert 节点），数据一致。
- 可达性：从 `"0"` 可达 29/29 节点；不可达 0 个。
- 未被任何 ending 节点引用的结局数据 6 条：5, 6, 7, 8, 9, 10
- 结局 category 分布：{"bad": 2, "normal": 1, "special": 2, "accident": 2, "tragic": 1, "hidden": 1, "perfect": 1}
- 本场景缺陷/异常 **1** 项：
  - **[P2][ENDING_DATA_UNREFERENCED]** 6 条结局数据从未被任何 ending 节点引用（玩家无法解锁）：5, 6, 7, 8, 9, 10（theater-module/anti-fraud-game/endings/counterfeit_fraud/endings.py:45）

### 场景 5：杀猪盘诈骗（theater-module/anti-fraud-game/scenarios/pig_butcher_fraud.py）

- 节点：**66**（auto 34 / choice 17 / ending 15）；结局数据 **12** 条（被引用 7 条，可达 7 条）。
- alert_node：`alert_police`；allow_alert 节点 5 个（其中可达 5 个），目标节点类型 ending（合法），报警后可达结局：是
- 可达性：从 `"0"` 可达 66/66 节点；不可达 0 个。
- 仅“报警”后可达的节点：`alert_police`
- 未被任何 ending 节点引用的结局数据 5 条：8, 9, 10, 11, 12
- 结局 category 分布：{"bad": 2, "normal": 1, "perfect": 2, "accident": 1, "tragic": 1, "hidden": 2, "special": 2, "redemption": 1}
- 本场景缺陷/异常 **1** 项：
  - **[P2][ENDING_DATA_UNREFERENCED]** 5 条结局数据从未被任何 ending 节点引用（玩家无法解锁）：8, 9, 10, 11, 12（theater-module/anti-fraud-game/endings/pig_butcher_fraud/endings.py:81）

### 场景 6：刷单返利诈骗（theater-module/anti-fraud-game/scenarios/brushing_fraud.py）

- 节点：**42**（auto 21 / choice 10 / ending 11）；结局数据 **11** 条（被引用 6 条，可达 6 条）。
- alert_node：`alert_police`；allow_alert 节点 4 个（其中可达 4 个），目标节点类型 ending（合法），报警后可达结局：是
- 可达性：从 `"0"` 可达 42/42 节点；不可达 0 个。
- 仅“报警”后可达的节点：`alert_police`
- 未被任何 ending 节点引用的结局数据 5 条：1, 8, 9, 10, 11
- 结局 category 分布：{"bad": 2, "normal": 1, "perfect": 2, "accident": 1, "tragic": 1, "hidden": 1, "special": 2, "redemption": 1}
- 本场景缺陷/异常 **1** 项：
  - **[P2][ENDING_DATA_UNREFERENCED]** 5 条结局数据从未被任何 ending 节点引用（玩家无法解锁）：1, 8, 9, 10, 11（theater-module/anti-fraud-game/endings/brushing_fraud/endings.py:6）

### 场景 7：冒充公检法诈骗（theater-module/anti-fraud-game/scenarios/impersonate_police_fraud.py）

- 节点：**31**（auto 15 / choice 7 / ending 9）；结局数据 **12** 条（被引用 4 条，可达 4 条）。
- alert_node：`alert_police`；allow_alert 节点 5 个（其中可达 5 个），目标节点类型 ending（合法），报警后可达结局：是
- 可达性：从 `"0"` 可达 31/31 节点；不可达 0 个。
- 仅“报警”后可达的节点：`alert_police`
- 未被任何 ending 节点引用的结局数据 8 条：1, 2, 5, 8, 9, 10, 11, 12
- 结局 category 分布：{"bad": 2, "normal": 1, "perfect": 2, "accident": 1, "tragic": 1, "hidden": 2, "special": 2, "redemption": 1}
- 本场景缺陷/异常 **1** 项：
  - **[P2][ENDING_DATA_UNREFERENCED]** 8 条结局数据从未被任何 ending 节点引用（玩家无法解锁）：1, 2, 5, 8, 9, 10, 11, 12（theater-module/anti-fraud-game/endings/impersonate_police_fraud/endings.py:6）

### 场景 8：AI 换脸诈骗（theater-module/anti-fraud-game/scenarios/ai_face_fraud.py）

- 节点：**37**（auto 21 / choice 10 / ending 6）；结局数据 **5** 条（被引用 5 条，可达 5 条）。
- alert_node：`police_alert`；allow_alert 节点 9 个（其中可达 9 个），目标节点类型 auto（合法），报警后可达结局：是
- 可达性：从 `"0"` 可达 37/37 节点；不可达 0 个。
- 结局 category 分布：{"bad": 1, "normal": 2, "perfect": 1, "hidden": 1}
- 本场景缺陷/异常 **1** 项：
  - **[P3][ENDING_NO_CONTENT]** 6 个 ending 节点未写 content（前端与 CLI 均以 endings 数据渲染结局，不影响显示，但与其它含 content 的 ending 节点风格不一致）：5_end、7_end、10_end、11_end、12_end、14_end（theater-module/anti-fraud-game/scenarios/ai_face_fraud.py）

### 场景 9：游戏账号交易诈骗（theater-module/anti-fraud-game/scenarios/game_trade_fraud.py）

- 节点：**30**（auto 16 / choice 8 / ending 6）；结局数据 **5** 条（被引用 5 条，可达 5 条）。
- alert_node：`police_alert`；allow_alert 节点 0 个，目标节点类型 auto（合法），报警后可达结局：是
- 可达性：从 `"0"` 可达 30/30 节点；不可达 0 个。
- 结局 category 分布：{"bad": 1, "normal": 1, "perfect": 2, "hidden": 1}
- 本场景缺陷/异常 **2** 项：
  - **[P3][ENDING_NO_CONTENT]** 6 个 ending 节点未写 content（前端与 CLI 均以 endings 数据渲染结局，不影响显示，但与其它含 content 的 ending 节点风格不一致）：7_end、9_end、10_end、11_end、13_end、15_end（theater-module/anti-fraud-game/scenarios/game_trade_fraud.py）
  - **[P2][ALERT_CONFIG_DEAD]** 场景配置了 alert_node 但没有任何 allow_alert=true 的 choice 节点，报警按钮永远不会出现（死配置）（theater-module/anti-fraud-game/scenarios/__init__.py:132）

## 6. 缺陷清单（按严重级汇总）

严重级定义：**P1** = 阻断演示/坏跳转/结局不可达/玩家卡死等必须修复；**P2** = 数据缺陷（孤儿节点、结局数据未引用/缺字段）等应修复；**P3** = 低风险一致性问题或优化建议。

### P1 阻断级（共 0 项）

（无）

### P2 数据缺陷级（共 8 项）

- **[P2]** 场景 1（理赔诈骗）`ENDING_DATA_UNREFERENCED`：8 条结局数据从未被任何 ending 节点引用（玩家无法解锁）：6, 7, 8, 9, 10, 11, 12, 13 ｜ `theater-module/anti-fraud-game/endings/claim_fraud/endings.py:58`
- **[P2]** 场景 2（裸聊诈骗）`ENDING_DATA_UNREFERENCED`：10 条结局数据从未被任何 ending 节点引用（玩家无法解锁）：5, 6, 7, 8, 9, 10, 11, 12, 13, 14 ｜ `theater-module/anti-fraud-game/endings/sextortion_fraud/endings.py:46`
- **[P2]** 场景 3（黄牛票诈骗）`ENDING_DATA_UNREFERENCED`：6 条结局数据从未被任何 ending 节点引用（玩家无法解锁）：5, 6, 7, 8, 9, 10 ｜ `theater-module/anti-fraud-game/endings/ticket_fraud/endings.py:43`
- **[P2]** 场景 4（假冒名牌诈骗）`ENDING_DATA_UNREFERENCED`：6 条结局数据从未被任何 ending 节点引用（玩家无法解锁）：5, 6, 7, 8, 9, 10 ｜ `theater-module/anti-fraud-game/endings/counterfeit_fraud/endings.py:45`
- **[P2]** 场景 5（杀猪盘诈骗）`ENDING_DATA_UNREFERENCED`：5 条结局数据从未被任何 ending 节点引用（玩家无法解锁）：8, 9, 10, 11, 12 ｜ `theater-module/anti-fraud-game/endings/pig_butcher_fraud/endings.py:81`
- **[P2]** 场景 6（刷单返利诈骗）`ENDING_DATA_UNREFERENCED`：5 条结局数据从未被任何 ending 节点引用（玩家无法解锁）：1, 8, 9, 10, 11 ｜ `theater-module/anti-fraud-game/endings/brushing_fraud/endings.py:6`
- **[P2]** 场景 7（冒充公检法诈骗）`ENDING_DATA_UNREFERENCED`：8 条结局数据从未被任何 ending 节点引用（玩家无法解锁）：1, 2, 5, 8, 9, 10, 11, 12 ｜ `theater-module/anti-fraud-game/endings/impersonate_police_fraud/endings.py:6`
- **[P2]** 场景 9（游戏账号交易诈骗）`ALERT_CONFIG_DEAD`：场景配置了 alert_node 但没有任何 allow_alert=true 的 choice 节点，报警按钮永远不会出现（死配置） ｜ `theater-module/anti-fraud-game/scenarios/__init__.py:132`

### P3 低风险/建议级（共 3 项）

- **[P3]** 场景 1（理赔诈骗）`ENDING_NO_CONTENT`：9 个 ending 节点未写 content（前端与 CLI 均以 endings 数据渲染结局，不影响显示，但与其它含 content 的 ending 节点风格不一致）：19-quick、20-verify、17、18、19、20、21、22_end、23_end ｜ `theater-module/anti-fraud-game/scenarios/claim_fraud.py`
- **[P3]** 场景 8（AI 换脸诈骗）`ENDING_NO_CONTENT`：6 个 ending 节点未写 content（前端与 CLI 均以 endings 数据渲染结局，不影响显示，但与其它含 content 的 ending 节点风格不一致）：5_end、7_end、10_end、11_end、12_end、14_end ｜ `theater-module/anti-fraud-game/scenarios/ai_face_fraud.py`
- **[P3]** 场景 9（游戏账号交易诈骗）`ENDING_NO_CONTENT`：6 个 ending 节点未写 content（前端与 CLI 均以 endings 数据渲染结局，不影响显示，但与其它含 content 的 ending 节点风格不一致）：7_end、9_end、10_end、11_end、13_end、15_end ｜ `theater-module/anti-fraud-game/scenarios/game_trade_fraud.py`

## 7. 不可达 / 异常项统计与列表

| 指标 | 数量 |
|---|---|
| 不可达节点（从 `"0"` 出发，含合法“报警”动作，仍不可达） | 0 |
| 其中不可达结局节点 | 0 |
| 仅能通过“报警”动作到达的节点 | 6 |
| 可达但无法通向任何结局的死路节点（含纯环路） | 0 |
| 结局数据从未被任何节点引用 | 48 |
| 缺陷总数（P1/P2/P3） | 11（0/8/3） |

**不可达节点明细：**

- 无：9 个场景所有节点从入口均可通过合法动作到达。

**正常选项流程不可达、仅“报警”可达的节点：**

- 场景 1 理赔诈骗：`23`、`23_end`
- 场景 2 裸聊诈骗：`alert_police`
- 场景 5 杀猪盘诈骗：`alert_police`
- 场景 6 刷单返利诈骗：`alert_police`
- 场景 7 冒充公检法诈骗：`alert_police`

**未被任何 ending 节点引用的结局数据（玩家永远解锁不了的结局文案）：**

- 场景 1 理赔诈骗：8 条 —— 6, 7, 8, 9, 10, 11, 12, 13
- 场景 2 裸聊诈骗：10 条 —— 5, 6, 7, 8, 9, 10, 11, 12, 13, 14
- 场景 3 黄牛票诈骗：6 条 —— 5, 6, 7, 8, 9, 10
- 场景 4 假冒名牌诈骗：6 条 —— 5, 6, 7, 8, 9, 10
- 场景 5 杀猪盘诈骗：5 条 —— 8, 9, 10, 11, 12
- 场景 6 刷单返利诈骗：5 条 —— 1, 8, 9, 10, 11
- 场景 7 冒充公检法诈骗：8 条 —— 1, 2, 5, 8, 9, 10, 11, 12

## 8. 修复建议（仅建议，本次审计未修改任何业务数据）

### 8.1 P1 修复优先级

- 无 P1 项。

### 8.2 P2/P3 建议

- `ENDING_DATA_UNREFERENCED`（7 项）：为这些结局补 ending 节点（挂在合适分支上），或从 endings 字典删除以减小维护负担。
- `ALERT_CONFIG_DEAD`（1 项）：补齐 allow_alert=true 的 choice 节点以启用报警入口；若本场景不设计报警，删除 alert_node 配置以免误导。
- 本次已按真实前端实现核对 category 枚举：`theater-main.js` 的 `ENDING_LABELS`/`ENDING_ICONS` 与 `theater.css` 的 `.ending-card.cat-*` 共支持 **bad/tragic/normal/perfect/hidden/special/accident/redemption** 8 类；9 个场景的 endings 数据全部落在该集合内（无非法 category），建议把该集合固化为数据层常量并加 CI 校验。
- 结局数据字段（title/category/paragraphs/achievement）建议在 CI 中做 schema 校验；48 条未接线结局文案若为预留内容，建议在数据层标注 `reserved: true` 或移入 `endings/_reserved/`，避免误以为数据损坏。
- 建议增加自动化测试：导入 scenarios 后断言所有 next/choices 目标存在、所有 ending_id 在 endings 中、从 "0" 可到达每个 ending 节点、每个场景至少一条可通关路径（本脚本可直接复用为测试数据源）。

## 9. 审计方法与可复现命令

### 9.1 静态审计口径

1. 直接导入后端注册表 `from scenarios import scenarios`（9 场景、节点图与结局数据同源，不经过 HTTP）。
2. 逐节点校验：`type ∈ {auto,choice,ending}`；auto 必须 `next` 且目标存在；choice 的每个 `(文本, 目标)` 目标存在、结构合法；ending 必须 `ending_id` 且指向 `endings` 已定义 key；记录缺失 `content`、多余边字段等。
3. 图可达性：以 `"0"` 为起点 BFS（正常边 = auto.next + choice 目标；另建一份含 allow_alert→alert_node “报警”边的图），区分“正常不可达 / 仅报警可达 / 可达但无法到结局（反向 BFS）”。
4. 通关路径：在动作图上 BFS，动作 = `advance` / `choice:"N"` / `choice:"报警"`，得到到达各 ending 节点的最短动作序列；主序列取步数最少者（同分优先更优 category）。
5. 结局完整性：校验 endings 每个条目的 title/category/paragraphs/achievement；category 合法集以真实前端实现为准（`theater-module/js/theater-main.js` 的 ENDING_LABELS/ENDING_ICONS + `theater-module/css/theater.css` 的 `.ending-card.cat-*`，共 8 类）；统计被节点引用、可达、未引用、引用缺失四种关系。

### 9.2 真实 HTTP 验证口径

- 对 9 个场景逐一执行：`POST /api/game/start` → 按主序列逐步 `advance` / `choice` → 校验每次响应的 `node_id`、`type`、`choices`、`next`、`allow_alert` 与静态图一致 → 到达 `is_ending=true` 后校验 `ending` 与 endings 数据逐字段一致 → `DELETE /api/game/{game_id}` 清理 → 再 GET 应为 404。
- 另外用独立临时会话做协议边界探测：非法 choice 值、auto/choice/结局节点上的错误动作、报警跳转、不存在 game_id 的 404、GET node 只读性等；每个探测会话均 DELETE 清理。

### 9.3 复现命令与真实输出摘要

```powershell
# 在 fanzha-ark 仓库根目录执行（使用后端自带 .venv，不需要安装额外依赖）
cd C:\Users\12839\Desktop\dachuang\fanzha-ark
theater-module\anti-fraud-game\.venv\Scripts\python.exe _audit\theater_walk.py
```

脚本运行时实际打印的摘要（本次）：

```text
[env] python=3.10.11 cwd=C:\Users\12839\Desktop\dachuang\fanzha-ark
[env] repo=C:\Users\12839\Desktop\dachuang\fanzha-ark
[static] import scenarios ok: 9 个场景
[static] 节点总数=450；类型分布=1:{'auto': 48, 'choice': 34, 'ending': 9}, 2:{'auto': 46, 'choice': 29, 'ending': 19}, 3:{'auto': 17, 'choice': 6, 'ending': 7}, 4:{'auto': 15, 'choice': 8, 'ending': 6}, 5:{'auto': 34, 'choice': 17, 'ending': 15}, 6:{'auto': 21, 'choice': 10, 'ending': 11}, 7:{'auto': 15, 'choice': 7, 'ending': 9}, 8:{'auto': 21, 'choice': 10, 'ending': 6}, 9:{'auto': 16, 'choice': 8, 'ending': 6}
[route ] 场景 1 理赔诈骗: 最短 4 步 → 节点 20(ending_id=4) | 不可达节点 0 | alert_node='23'
[route ] 场景 2 裸聊诈骗: 最短 2 步 → 节点 3(ending_id=4) | 不可达节点 0 | alert_node='alert_police'
[route ] 场景 3 黄牛票诈骗: 最短 3 步 → 节点 5(ending_id=3) | 不可达节点 0 | alert_node=None
[route ] 场景 4 假冒名牌诈骗: 最短 2 步 → 节点 3(ending_id=3) | 不可达节点 0 | alert_node=None
[route ] 场景 5 杀猪盘诈骗: 最短 2 步 → 节点 3(ending_id=3) | 不可达节点 0 | alert_node='alert_police'
[route ] 场景 6 刷单返利诈骗: 最短 2 步 → 节点 4(ending_id=3) | 不可达节点 0 | alert_node='alert_police'
[route ] 场景 7 冒充公检法诈骗: 最短 2 步 → 节点 4(ending_id=3) | 不可达节点 0 | alert_node='alert_police'
[route ] 场景 8 AI 换脸诈骗: 最短 5 步 → 节点 11_end(ending_id=2) | 不可达节点 0 | alert_node='police_alert'
[route ] 场景 9 游戏账号交易诈骗: 最短 5 步 → 节点 11_end(ending_id=4) | 不可达节点 0 | alert_node='police_alert'
[static] 缺陷计数 P1=0 P2=8 P3=3
[http  ] 连接后端 http://127.0.0.1:8000 做 9 场景真实通关...
[http  ] /api/scenarios status=200 count=9
[http  ] 场景 1 理赔诈骗: PASS 步数=4 请求数=9 耗时=1245.1ms 结局节点=20 无异常
[http  ] 场景 2 裸聊诈骗: PASS 步数=2 请求数=7 耗时=1008.9ms 结局节点=3 无异常
[http  ] 场景 3 黄牛票诈骗: PASS 步数=3 请求数=8 耗时=1169.0ms 结局节点=5 无异常
[http  ] 场景 4 假冒名牌诈骗: PASS 步数=2 请求数=7 耗时=1027.5ms 结局节点=3 无异常
[http  ] 场景 5 杀猪盘诈骗: PASS 步数=2 请求数=7 耗时=1059.6ms 结局节点=3 无异常
[http  ] 场景 6 刷单返利诈骗: PASS 步数=2 请求数=7 耗时=1022.8ms 结局节点=4 无异常
[http  ] 场景 7 冒充公检法诈骗: PASS 步数=2 请求数=7 耗时=1044.5ms 结局节点=4 无异常
[http  ] 场景 8 AI 换脸诈骗: PASS 步数=5 请求数=10 耗时=1478.4ms 结局节点=11_end 无异常
[http  ] 场景 9 游戏账号交易诈骗: PASS 步数=5 请求数=10 耗时=1479.1ms 结局节点=11_end 无异常
[probe ] GET /api/scenarios 与注册表一致且不剧透: PASS | status=200, count=9, ids=['1', '2', '3', '4', '5', '6', '7', '8', '9'], 含节点/结局泄露=False
[probe ] 场景3 start/POST 校验：初始节点=0、GET node 只读、auto 节点 choice 返回 400: PASS | node_id=0, type=auto, GET只读=True, choice_status=400
[probe ] 场景3 choice 节点边界：非法选择/提示推进/报警均 400 且状态不受影响: PASS | choice=99→选择无效; choice=0→选择无效; choice=abc→选择必须是数字; choice 节点 advance→当前节点不支持自动推进; 场景3 报警（无 alert_node）→当前节点不支持报警
[probe ] 场景3 非法请求后节点未被推进: PASS | node_id=2
[probe ] 报警分支真实跳转（allow_alert → alert_node）: PASS | 场景1 节点 12 选择“报警”→ status=200, node_id=23（期望 23）
[probe ] 不存在 game_id：GET/DELETE/advance/choice 均 404（无 5xx）: PASS | statuses=[404, 404, 404, 404]
[probe ] 结局节点上的 advance/choice 均 400（防止结局后再推进）: PASS | is_ending=True, advance=400(当前节点不支持自动推进), choice=400(当前节点不支持选择)
[http  ] 场景通关 9/9；协议探测 7/7 PASS
```

### 9.4 审计边界说明

- 本次审计**未修改**任何场景/结局业务数据与后端源码，未执行 git commit；
  仅新增 `_audit/theater_walk.py` 与 `_audit/theater_graph.md` 两个文件（位于仓库根 `_audit/` 目录）。
- `_audit/` 目录当前已被 `.gitignore` 忽略（该规则由其它并发工作添加，本审计未修改 `.gitignore`），审计产物不会进入版本库。
- 审计结束时 `git status --short` 快照（本轮审计开始前工作树即非干净，以下改动均非本审计产生）：

```text
M .gitignore
 M battle-module/js/api.js
 M battle.html
 M knowledge-module/js/api.js
 M knowledge.html
 M soup-module/js/api.js
 M soup.html
 M theater-module/anti-fraud-game/api.py
 M theater-module/anti-fraud-game/battle/engine.py
 M theater-module/anti-fraud-game/battle/intent.py
 M theater-module/anti-fraud-game/battle/router.py
 M theater-module/anti-fraud-game/knowledge/engine.py
 M theater-module/anti-fraud-game/knowledge/router.py
 M theater-module/anti-fraud-game/soup/router.py
 M theater-module/js/api.js
 M theater.html
?? api-config.js
?? deploy/
?? scripts/
?? theater-module/anti-fraud-game/.env.example
?? theater-module/anti-fraud-game/Procfile
?? theater-module/anti-fraud-game/capacity.py
?? theater-module/anti-fraud-game/config.py
?? theater-module/anti-fraud-game/middleware.py
?? theater-module/anti-fraud-game/requirements-dev.txt
?? theater-module/anti-fraud-game/requirements.txt
?? theater-module/anti-fraud-game/tests/test_security_hardening.py
?? theater-module/anti-fraud-game/text_validation.py
```

- 审计期间观测到后端代码被其它并发工作更新：`theater-module/anti-fraud-game/api.py` 改写并新增 `middleware.py`（限流/安全中间件）、`config.py`、`capacity.py` 等；运行实例被该并发工作重启（`/api/health` env 由 development 变为 production），自该时点起对突发请求返回 429。本审计**未参与重启、未修改这些文件**，真实 HTTP 验证通过主动节流 + `Retry-After` 退避重试完成。
- 未重启后端、未占用 8000 端口，所有 HTTP 请求均为只读/自建临时会话（结束后已 DELETE 清理）。

