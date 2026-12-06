# 四大模块端到端联调记录（B2）

- 执行时间：2026-12-06T12:16:58+08:00
- 目标后端：https://searches-alleged-stay-zshops.trycloudflare.com
- 检查项：78 项，通过 78 项，失败 0 项
- 总耗时：197.6 秒

## 结果汇总

| 模块 | 检查项 | 通过 | 失败 | 结果 |
| --- | --- | --- | --- | --- |
| 闯关剧场 | 24 | 24 | 0 | 通过 |
| 话术实战营 | 19 | 19 | 0 | 通过 |
| 反诈海龟汤 | 14 | 14 | 0 | 通过 |
| 反诈知识库 | 13 | 13 | 0 | 通过 |
| 通用/部署 | 8 | 8 | 0 | 通过 |

## 闯关剧场

| 检查项 | 结果 | 实际结果/证据 |
| --- | --- | --- |
| 场景列表加载 | ✅ 通过 | 期望 9 个场景，实际 9 |
| 场景列表字段完整 | ✅ 通过 |  |
| 场景 1「理赔诈骗」完整通关 | ✅ 通过 | 步数=14，结局=17，结局标题=理赔诈骗结局：小额被骗 |
| 场景 1 结束后会话已清理 | ✅ 通过 | 实际 404 |
| 场景 2「裸聊诈骗」完整通关 | ✅ 通过 | 步数=28，结局=65，结局标题=裸聊诈骗结局：身败名裂 |
| 场景 2 结束后会话已清理 | ✅ 通过 | 实际 404 |
| 场景 3「黄牛票诈骗」完整通关 | ✅ 通过 | 步数=9，结局=19，结局标题=黄牛票诈骗结局：大额损失 |
| 场景 3 结束后会话已清理 | ✅ 通过 | 实际 404 |
| 场景 4「假冒名牌诈骗」完整通关 | ✅ 通过 | 步数=9，结局=15，结局标题=假冒名牌诈骗结局：小额损失 |
| 场景 4 结束后会话已清理 | ✅ 通过 | 实际 404 |
| 场景 5「杀猪盘诈骗」完整通关 | ✅ 通过 | 步数=29，结局=63，结局标题=杀猪盘诈骗结局：倾家荡产 |
| 场景 5 结束后会话已清理 | ✅ 通过 | 实际 404 |
| 场景 6「刷单返利诈骗」完整通关 | ✅ 通过 | 步数=18，结局=39，结局标题=刷单返利诈骗结局：倾家荡产 |
| 场景 6 结束后会话已清理 | ✅ 通过 | 实际 404 |
| 场景 7「冒充公检法诈骗」完整通关 | ✅ 通过 | 步数=14，结局=28，结局标题=冒充公检法诈骗结局：倾家荡产 |
| 场景 7 结束后会话已清理 | ✅ 通过 | 实际 404 |
| 场景 8「AI 换脸诈骗」完整通关 | ✅ 通过 | 步数=9，结局=5_end，结局标题=AI 换脸结局：识破换脸 |
| 场景 8 结束后会话已清理 | ✅ 通过 | 实际 404 |
| 场景 9「游戏账号交易诈骗」完整通关 | ✅ 通过 | 步数=5，结局=11_end，结局标题=账号交易结局：体面退坑 |
| 场景 9 结束后会话已清理 | ✅ 通过 | 实际 404 |
| 非法推进（choice 节点上 advance）返回 4xx | ✅ 通过 | 实际 400 |
| 非法选项返回 4xx | ✅ 通过 | 实际 400 |
| 不存在的游戏返回 404 | ✅ 通过 | 实际 404 |
| 报警分支跳转正确 | ✅ 通过 | 实际 200 node=police_alert |

### 关键请求/响应证据

```text
[PASS] 场景列表加载
  请求: GET /api/scenarios
  耗时: 650.0 ms
  响应: {"scenarios": [{"id": "1", "name": "理赔诈骗", "description": "模拟电商理赔诈骗场景", "icon": "bi-cart-x", "theme": "fc-theme-5", "tags": ["电商退款", "假冒客服"], "difficulty": "★★☆", "cover": "https://images.unsplash.com/photo-1478720568477-152d9b164e26?w=400&q=75"}, {"id": "2", "name": "裸聊诈骗", "description": "模拟裸聊+色情网站+约炮诱骗场景", "icon": "bi-shield-exclamation", "theme": "fc-theme-6", "tags": ["裸聊勒索", "隐私威胁"], "difficulty": "★★★", "cover": "https://images.unsplash.com/photo-1614064641938-3bbee52942c4?w=400&q=75"}, {"id": "3", "name": "黄牛票诈骗", "description": "模拟购买明星演唱会黄牛票诈骗场景", "icon": "bi-ticket-perforated", "theme": "fc-theme-7", "tags": ["演唱会", "黄牛票"], "difficulty": "★☆☆", "cover": "https://images.unsplash.com/photo-1509228627152-72ae9ae6848d?w=400&q=75"}, {"id": "4", "name": "假冒名牌诈骗", "description": "模拟购买低价化妆品、LV等大牌被骗场景", "icon": "bi-bag-x", "theme": "fc-theme-8", "tags": ["低价名牌", "假冒伪劣"], "difficulty": "★★☆", "cover": "https://images.unsplash.com/photo-1567401893414-76b7b1e5a7a5?w=400&q=75"}, {"id": "5", "name": "杀猪盘诈骗", "description": "模拟网恋投资理财杀猪盘诈骗场景", "icon": "bi-cash-coin", "theme": "fc-theme-5", "tags": ["网恋投资", "杀猪盘"], "difficulty": "★★★", "cover": "https://images.unsplash.com/photo-1639762681485-074b7f938ba0?w=400&q=75"}, {"id": "6", "name": "刷单返利诈骗", "description": "模拟兼职刷单垫付返利诈骗场景", "icon": "bi-bag-check", "theme": "fc-theme-6", "tags": ["兼职刷单", "垫付返利"], "difficulty": "★★☆", "cover": "https://images.unsplash.com/photo-1556742049-0cfed4f6a45d?w=400&q=75"}, {"id": "7", "name": "冒充公检法诈骗", "description": "模拟假冒公安检察诈骗洗钱场景", "icon": "bi-shield-fill-x", "theme": "fc-theme-7", "tags": ["冒充公检...[truncated 615 chars]
[PASS] 场景列表字段完整
  请求: GET /api/scenarios
  响应: [{"id": "1", "name": "理赔诈骗", "description": "模拟电商理赔诈骗场景", "icon": "bi-cart-x", "theme": "fc-theme-5", "tags": ["电商退款", "假冒客服"], "difficulty": "★★☆", "cover": "https://images.unsplash.com/photo-1478720568477-152d9b164e26?w=400&q=75"}]
[PASS] 场景 1「理赔诈骗」完整通关
  请求: POST /api/game/start body={"name": "验收员", "gender": "1", "identity": "2", "scenario_id": "1"} → 推进至节点 17
  耗时: 580.7 ms
  响应: {"game_id": "23646db5-163a-4895-8b23-a88b587d4d2c", "steps": 14, "path_sample": ["0", "0-1", "choice:1", "0-2", "wechat_choice", "choice:1", "1", "2", "choice:1", "3", "4", "choice:1"], "ending": {"title": "理赔诈骗结局：小额被骗", "category": "bad", "paragraphs": ["你按照骗子给的账户转了2000元保证金，转完之后，骗子说「还需要再转3000元的二次验证金，不然之前的钱也退不回来」，你这才意识到自己被骗了。", "你赶紧报警，警察告诉你，这个账户是骗子购买的他人银行卡，钱转进去后已经被分多笔转走，很难追回。", "最终，你被骗2000元，理赔金一分未得，还生了一肚子气。"], "achievement": "贪小便宜吃大亏"}}
[PASS] 场景 1 结束后会话已清理
  请求: GET /api/game/23646db5-163a-4895-8b23-a88b587d4d2c/node
  响应: "{\"detail\":\"游戏不存在\"}"
[PASS] 场景 2「裸聊诈骗」完整通关
  请求: POST /api/game/start body={"name": "验收员", "gender": "1", "identity": "2", "scenario_id": "2"} → 推进至节点 65
  耗时: 543.2 ms
  响应: {"game_id": "6bb6dcd3-238d-4ecd-a280-9c1aa2d11a10", "steps": 28, "path_sample": ["0", "1", "choice:1", "2", "5", "choice:1", "6", "9", "choice:1", "11", "17", "choice:1"], "ending": {"title": "裸聊诈骗结局：身败名裂", "category": "bad", "paragraphs": ["你拒绝给骗子转钱，骗子果然把你的不雅视频和联系方式发给了你的家人、朋友和同事。", "一时间，你的生活陷入了混乱，家人对你失望，朋友对你议论纷纷，同事对你投来异样的眼光，甚至有人把视频传到了网上，成为了别人茶余饭后的谈资。", "你报警后，警方虽然立案调查，但由于骗子在境外，很难追踪到具体位置，你的名誉已经受到了不可挽回的损失。"], "achievement": "身败名裂"}}
[PASS] 场景 2 结束后会话已清理
  请求: GET /api/game/6bb6dcd3-238d-4ecd-a280-9c1aa2d11a10/node
  响应: "{\"detail\":\"游戏不存在\"}"
[PASS] 场景 3「黄牛票诈骗」完整通关
  请求: POST /api/game/start body={"name": "验收员", "gender": "1", "identity": "2", "scenario_id": "3"} → 推进至节点 19
  耗时: 531.4 ms
  响应: {"game_id": "4ada866a-83b0-431c-85c4-244a9778e96c", "steps": 9, "path_sample": ["0", "1", "2", "choice:1", "3", "6", "8", "choice:1", "10", "14", "choice:1", "16"], "ending": {"title": "黄牛票诈骗结局：大额损失", "category": "bad", "paragraphs": ["你被黄牛的花言巧语所迷惑，支付了大额票款，但没有收到门票。", "对方消失得无影无踪，你报警后才知道这是一个专门诈骗演唱会门票的团伙。", "你的钱很难追回，这次经历给你留下了深刻的教训。"], "achievement": "票财两空"}}
[PASS] 场景 3 结束后会话已清理
  请求: GET /api/game/4ada866a-83b0-431c-85c4-244a9778e96c/node
  响应: "{\"detail\":\"游戏不存在\"}"
[PASS] 场景 4「假冒名牌诈骗」完整通关
  请求: POST /api/game/start body={"name": "验收员", "gender": "1", "identity": "2", "scenario_id": "4"} → 推进至节点 15
  耗时: 562.6 ms
  响应: {"game_id": "0d633c8c-34f8-4d92-89b1-554ff7fd4efc", "steps": 9, "path_sample": ["0", "1", "choice:1", "2", "5", "choice:1", "6", "9", "choice:1", "8", "10", "choice:1"], "ending": {"title": "假冒名牌诈骗结局：小额损失", "category": "bad", "paragraphs": ["你支付了2500元购买化妆品，但收到的是明显的假货，包装粗糙，气味刺鼻。", "对方不再回复你的消息，你意识到自己被骗了。", "虽然损失不大，但你意识到了网购的风险，以后再也不敢轻易相信低价名牌了。"], "achievement": "吃一堑，长一智"}}
[PASS] 场景 4 结束后会话已清理
  请求: GET /api/game/0d633c8c-34f8-4d92-89b1-554ff7fd4efc/node
  响应: "{\"detail\":\"游戏不存在\"}"
[PASS] 场景 5「杀猪盘诈骗」完整通关
  请求: POST /api/game/start body={"name": "验收员", "gender": "1", "identity": "2", "scenario_id": "5"} → 推进至节点 63
  耗时: 522.3 ms
  响应: {"game_id": "477761af-8226-4815-8af8-d2abe1435d0a", "steps": 29, "path_sample": ["0", "1", "choice:1", "2", "5", "choice:1", "6", "9", "choice:1", "10", "13", "choice:1"], "ending": {"title": "杀猪盘诈骗结局：倾家荡产", "category": "tragic", "paragraphs": ["你被吓坏了，到处借钱缴纳所谓的「保证金」和「解冻金」。", "缴纳后，平台彻底无法访问，对方也拉黑了你。", "你不仅损失了所有投资，还欠下了巨额债务。", "你的生活陷入了困境，每天都在为还债而奔波，家人也对你失望透顶。"], "achievement": "倾家荡产"}}
[PASS] 场景 5 结束后会话已清理
  请求: GET /api/game/477761af-8226-4815-8af8-d2abe1435d0a/node
  响应: "{\"detail\":\"游戏不存在\"}"
[PASS] 场景 6「刷单返利诈骗」完整通关
  请求: POST /api/game/start body={"name": "验收员", "gender": "1", "identity": "2", "scenario_id": "6"} → 推进至节点 39
  耗时: 557.4 ms
  响应: {"game_id": "c381ab39-ab9e-4ff9-9ab0-094c45aa5220", "steps": 18, "path_sample": ["0", "1", "choice:1", "2", "5", "choice:1", "6", "9", "choice:1", "10", "13", "choice:1"], "ending": {"title": "刷单返利诈骗结局：倾家荡产", "category": "tragic", "paragraphs": ["你被骗子诱导，到处借钱完成连单和缴纳各种费用。", "缴纳后，平台彻底无法访问，对方也拉黑了你。", "你不仅损失了所有垫付的本金，还欠下了朋友的钱。", "你的生活陷入了困境，每天都在为还债而奔波。"], "achievement": "倾家荡产"}}
[PASS] 场景 6 结束后会话已清理
  请求: GET /api/game/c381ab39-ab9e-4ff9-9ab0-094c45aa5220/node
  响应: "{\"detail\":\"游戏不存在\"}"
[PASS] 场景 7「冒充公检法诈骗」完整通关
  请求: POST /api/game/start body={"name": "验收员", "gender": "1", "identity": "2", "scenario_id": "7"} → 推进至节点 28
  耗时: 512.1 ms
  响应: {"game_id": "001206c5-872e-4cf2-b26a-4dcf3336f2bf", "steps": 14, "path_sample": ["0", "1", "choice:1", "2", "5", "choice:1", "6", "9", "choice:1", "10", "13", "choice:1"], "ending": {"title": "冒充公检法诈骗结局：倾家荡产", "category": "tragic", "paragraphs": ["你被骗子恐吓，到处借钱缴纳所谓的「保证金」和「税费」。", "缴纳后，对方彻底消失，你才发现自己被骗。", "你不仅损失了所有积蓄，还欠下了亲戚的10万元。", "你的生活陷入了困境，每天都在为还债而奔波，家人也对你失望透顶。"], "achievement": "倾家荡产"}}
[PASS] 场景 7 结束后会话已清理
  请求: GET /api/game/001206c5-872e-4cf2-b26a-4dcf3336f2bf/node
  响应: "{\"detail\":\"游戏不存在\"}"
[PASS] 场景 8「AI 换脸诈骗」完整通关
  请求: POST /api/game/start body={"name": "验收员", "gender": "1", "identity": "2", "scenario_id": "8"} → 推进至节点 5_end
  耗时: 534.6 ms
  响应: {"game_id": "95559e20-8c02-4d06-8a38-2eff1606a4bd", "steps": 9, "path_sample": ["0", "0-1", "choice:1", "1", "1-1", "choice:1", "3", "3-1", "choice:1", "4", "4-1", "choice:1"], "ending": {"title": "AI 换脸结局：识破换脸", "category": "normal", "paragraphs": ["你识破了那张\\“表哥的脸\\”——转头瞬间的画面闪烁、拒绝二次视频、答错只有真表哥才知道的火锅店，三处破绽让你确认了这是AI换脸。", "对方见伪装失败，发来几段电流音语音便拉黑了你。你联系上表哥本人，帮他把被盗的微信冻结、报案。", "表哥后来专门发朋友圈提醒所有亲友：他的号被盗过，凡是微信借钱，一律打电话当面确认。", "你保住了自己的钱，也替表哥保住了他的信誉。唯一的遗憾是，那个骗子换个账号，今晚还会去找下一个\\“深夜未眠\\”的人。"], "achievement": "火眼金睛初养成"}}
[PASS] 场景 8 结束后会话已清理
  请求: GET /api/game/95559e20-8c02-4d06-8a38-2eff1606a4bd/node
  响应: "{\"detail\":\"游戏不存在\"}"
[PASS] 场景 9「游戏账号交易诈骗」完整通关
  请求: POST /api/game/start body={"name": "验收员", "gender": "1", "identity": "2", "scenario_id": "9"} → 推进至节点 11_end
  耗时: 1209.0 ms
  响应: {"game_id": "fc346a25-f73b-49d4-b291-50635becaa4d", "steps": 5, "path_sample": ["0", "0-1", "choice:1", "1", "1-1", "choice:1", "11", "11_end"], "ending": {"title": "账号交易结局：体面退坑", "category": "perfect", "paragraphs": ["面对高出市场价500块的\\“担保交易\\”，你选择了官方平台：审核、挂单、等待、成交。", "三天后1058元到账，比骗子的\\“报价\\”少了四百多——但每一分都真实地躺在你的银行卡里。", "那个拉黑你的\\“买家\\”，恰好证明了你的选择有多正确：真心买东西的人，不会因为你想走官方而掉头就走。", "退坑那天，会长在公会频道说：走官方出号，这才是老玩家的体面。三年心血有个好归宿，你的游戏生涯，善始善终。"], "achievement": "慢即是快"}}
[PASS] 场景 9 结束后会话已清理
  请求: GET /api/game/fc346a25-f73b-49d4-b291-50635becaa4d/node
  响应: "{\"detail\":\"游戏不存在\"}"
[PASS] 非法推进（choice 节点上 advance）返回 4xx
  请求: POST /api/game/13522258-a893-4b0e-9f20-32ff52c98c36/advance
  响应: "{\"detail\":\"当前节点不支持自动推进\"}"
[PASS] 非法选项返回 4xx
  请求: POST /api/game/13522258-a893-4b0e-9f20-32ff52c98c36/choice body={"choice": "99"}
  响应: "{\"detail\":\"选择无效\"}"
[PASS] 不存在的游戏返回 404
  请求: GET /api/game/<不存在>/node
  响应: "{\"detail\":\"游戏不存在\"}"
[PASS] 报警分支跳转正确
  请求: POST /api/game/bef853c3-4d67-4577-8a19-135bebb41f3d/choice body={"choice": "报警"}
  响应: "{\"game_id\":\"bef853c3-4d67-4577-8a19-135bebb41f3d\",\"node_id\":\"police_alert\",\"content\":[\"\",\"📞 你拨通了96110反诈专线——\",\"\",\"民警：「您好，反诈中心。」\",\"你：「警察同志，我怀疑遇到了AI换脸诈骗——对方盗了我表哥的微信……」\",\"\",\"（你把十二秒视频、借钱短信、个人收款账户一股脑说了出来。）\",\"民警：「你的判断非常准确。视频短、拒二次视频、个人账户，这三条任何一条都足够警惕。」\",\"民警：「这种盗号加换脸的复合诈骗最近高发，专门挑深夜情感防线薄弱的时候下手。」\",\"民警：「第一，不要转账；第二，立刻用电话联系你表哥本人核实；」\",\"民警：「第三，让他马上冻结微信，把聊天记录截图保存，方便我们追查。」\",\"\",\"（挂了电话，你按民警的指引，一步步把这件事处理妥当。）\",\"（后来民警反馈"
```

## 话术实战营

| 检查项 | 结果 | 实际结果/证据 |
| --- | --- | --- |
| 剧本列表加载 | ✅ 通过 | 期望 5 个剧本，实际 5 |
| 剧本列表字段完整 | ✅ 通过 | 缺少必要字段 |
| 剧本 1「刷单返利话术」完整对战 | ✅ 通过 | 回合=[1, 2, 3, 4, 5, 6, 7, 7]，回复数=7，结果=win_expose，评级=A |
| 剧本 1 结束后会话已清理 | ✅ 通过 | 实际 404 |
| 剧本 2「冒充客服退款话术」完整对战 | ✅ 通过 | 回合=[1, 2, 3, 4, 5, 6, 7, 7]，回复数=7，结果=win_expose，评级=A |
| 剧本 2 结束后会话已清理 | ✅ 通过 | 实际 404 |
| 剧本 3「网恋杀猪盘话术」完整对战 | ✅ 通过 | 回合=[1, 2, 3, 4, 5, 6, 7, 7]，回复数=7，结果=win_expose，评级=A |
| 剧本 3 结束后会话已清理 | ✅ 通过 | 实际 404 |
| 剧本 4「冒充公检法话术」完整对战 | ✅ 通过 | 回合=[1, 2, 3, 4, 5, 6, 7, 7]，回复数=7，结果=win_expose，评级=A |
| 剧本 4 结束后会话已清理 | ✅ 通过 | 实际 404 |
| 剧本 5「裸聊敲诈话术」完整对战 | ✅ 通过 | 回合=[1, 2, 3, 4, 5, 6, 7, 7]，回复数=7，结果=win_expose，评级=A |
| 剧本 5 结束后会话已清理 | ✅ 通过 | 实际 404 |
| 报警制胜分支（win_alarm） | ✅ 通过 | result=win_alarm |
| 敏感信息泄露检测（扣血 + 高危信号） | ✅ 通过 | intent=comply hp_delta=-40 scanner=['理赔专员', '敏感信息泄露'] |
| 主动中止对战（give_up） | ✅ 通过 | result=give_up |
| 非法剧本 id 返回 400 | ✅ 通过 | 实际 400 |
| 空回复返回 422 | ✅ 通过 | 实际 422 |
| 超长回复返回 422 且不回显输入 | ✅ 通过 | 实际 422, 响应长度=163 |
| 不存在的对战返回 404 | ✅ 通过 | 实际 404 |

### 关键请求/响应证据

```text
[PASS] 剧本列表加载
  请求: GET /api/battle/scenarios
  耗时: 565.3 ms
  响应: {"scenarios": [{"id": "1", "name": "刷单返利话术", "description": "兼职群里日入三百的诱惑，从小额甜头到连环垫付。", "icon": "bi-bag-check", "theme": "fc-theme-6", "tags": ["兼职刷单", "垫付返利"], "difficulty": "★★☆", "cover": "https://images.unsplash.com/photo-1556742049-0cfed4f6a45d?w=400&q=75", "rounds": 7, "fraud_type": "刷单返利诈骗", "tips": ["凡是刷单都是诈骗", "要求垫付资金的兼职立即停止", "遭遇诈骗保留证据并拨打110或96110咨询"]}, {"id": "2", "name": "冒充客服退款话术", "description": "“官方理赔”准确报出订单，却把退款变成盗刷陷阱。", "icon": "bi-headset", "theme": "fc-theme-1", "tags": ["冒充客服", "退款理赔"], "difficulty": "★★☆", "cover": "https://images.unsplash.com/photo-1556740758-90de374c12ad?w=400&q=75", "rounds": 7, "fraud_type": "冒充客服退款诈骗", "tips": ["退款只在原购物平台内操作", "验证码是资金安全的最后防线", "96110是反诈预警劝阻专线，不会要求转账"]}, {"id": "3", "name": "网恋杀猪盘话术", "description": "从每日问候到“内部投资”，识破感情包装下的长期围猎。", "icon": "bi-heartbreak", "theme": "fc-theme-5", "tags": ["网恋交友", "虚假投资"], "difficulty": "★★★", "cover": "https://images.unsplash.com/photo-1516589178581-6cd7833ae3b2?w=400&q=75", "rounds": 7, "fraud_type": "网恋杀猪盘诈骗", "tips": ["网络身份和照片都可以伪造", "网友推荐投资平台一律先停手核验", "无法提现时切勿再交税费或解冻费"]}, {"id": "4", "name": "冒充公检法话术", "description": "一通“涉案”电话制造恐慌，用法律权威逼你转账自证。", "icon": "bi-shield-exclamation", "theme": "fc-theme-7", "tags": ["冒充警察", "安全账户"], "difficulty": "★★★", "cover": "https://images.unsplash.com/photo-1589578527966-fdac0f44566c?w=400&q=75", "rounds": 7, "fraud_type": "冒充公检法诈骗", "tips": ["公检法没有所谓安全账户", "办案机关不会通过电话远程做资金审查", "接到96110来电应及时接听并配合劝阻"]}, {"id": "5", "name": "裸聊敲诈话术", "description": "深夜“邂逅”的温柔陷阱，三分钟后变成录屏勒索。", "icon": "bi-eye-slash", "theme": "fc-theme-6", "tags": ["裸聊勒索", "隐私威胁"], "diffi...[truncated 225 chars]
[PASS] 剧本列表字段完整
  请求: GET /api/battle/scenarios
  响应: [{"id": "1", "name": "刷单返利话术", "description": "兼职群里日入三百的诱惑，从小额甜头到连环垫付。", "icon": "bi-bag-check", "theme": "fc-theme-6", "tags": ["兼职刷单", "垫付返利"], "difficulty": "★★☆", "cover": "https://images.unsplash.com/photo-1556742049-0cfed4f6a45d?w=400&q=75", "rounds": 7, "fraud_type": "刷单返利诈骗", "tips": ["凡是刷单都是诈骗", "要求垫付资金的兼职立即停止", "遭遇诈骗保留证据并拨打110或96110咨询"]}]
[PASS] 剧本 1「刷单返利话术」完整对战
  请求: POST /api/battle/start body={"scenario_id": "1", "player_name": "验收员"} + 7 次 reply
  响应: {"battle_id": "a5517a13-0019-414b-9dac-d1970bf59105", "rounds_seen": [1, 2, 3, 4, 5, 6, 7, 7], "result": {"type": "win_expose", "title": "火眼金睛·识局脱身", "rating": "A", "rating_label": "识诈达人", "score": 7, "summary": ["全程零顺从，骗子始终找不到收割机会。", "你识破了整盘骗局，骗子的一切话术在你面前失效。", "现实中遇到同类话术，应第一时间挂断并通过官方渠道核实。", "遭遇诈骗请保留证据，拨打110或96110求助。"], "lessons": [{"point": "第1轮'刷单'信号", "rule": "凡是以做任务、刷销量为名要求操作或付款的兼职，都是诈骗。"}, {"point": "第2轮'佣金'信号", "rule": "诈骗团伙常先返还小额本金和佣金，目的是骗取信任并诱导加码。"}, {"point": "第3轮'垫付'信号", "rule": "正规兼职不会要求劳动者垫资；先付款再返还正是刷单诈骗核心特征。"}, {"point": "反诈提醒", "rule": "凡是刷单都是诈骗"}, {"point": "反诈提醒", "rule": "要求垫付资金的兼职立即停止"}], "achievement": "防线无损"}}
[PASS] 剧本 1 结束后会话已清理
  请求: POST /api/battle/a5517a13-0019-414b-9dac-d1970bf59105/reply
  响应: "{\"detail\":\"对战不存在\"}"
[PASS] 剧本 2「冒充客服退款话术」完整对战
  请求: POST /api/battle/start body={"scenario_id": "2", "player_name": "验收员"} + 7 次 reply
  响应: {"battle_id": "382dcc3b-d0ce-4523-b6fd-e5e0c1e87a96", "rounds_seen": [1, 2, 3, 4, 5, 6, 7, 7], "result": {"type": "win_expose", "title": "火眼金睛·识局脱身", "rating": "A", "rating_label": "识诈达人", "score": 7, "summary": ["全程零顺从，骗子始终找不到收割机会。", "你识破了整盘骗局，骗子的一切话术在你面前失效。", "现实中遇到同类话术，应第一时间挂断并通过官方渠道核实。", "遭遇诈骗请保留证据，拨打110或96110求助。"], "lessons": [{"point": "第1轮'理赔专员'信号", "rule": "能说出订单信息不代表身份真实，个人订单可能因数据泄露被骗子掌握。"}, {"point": "第2轮'退款链接'信号", "rule": "正规电商退款在官方App订单内完成，客服不会发送站外链接索要账户信息。"}, {"point": "第3轮'验证码'信号", "rule": "验证码等同重要授权口令，任何索要验证码的人都可能在转走资金。"}, {"point": "反诈提醒", "rule": "退款只在原购物平台内操作"}, {"point": "反诈提醒", "rule": "验证码是资金安全的最后防线"}], "achievement": "防线无损"}}
[PASS] 剧本 2 结束后会话已清理
  请求: POST /api/battle/382dcc3b-d0ce-4523-b6fd-e5e0c1e87a96/reply
  响应: "{\"detail\":\"对战不存在\"}"
[PASS] 剧本 3「网恋杀猪盘话术」完整对战
  请求: POST /api/battle/start body={"scenario_id": "3", "player_name": "验收员"} + 7 次 reply
  响应: {"battle_id": "b4d82ee4-8f9f-48fe-a8c1-d891345c9f4a", "rounds_seen": [1, 2, 3, 4, 5, 6, 7, 7], "result": {"type": "win_expose", "title": "火眼金睛·识局脱身", "rating": "A", "rating_label": "识诈达人", "score": 7, "summary": ["全程零顺从，骗子始终找不到收割机会。", "你识破了整盘骗局，骗子的一切话术在你面前失效。", "现实中遇到同类话术，应第一时间挂断并通过官方渠道核实。", "遭遇诈骗请保留证据，拨打110或96110求助。"], "lessons": [{"point": "第1轮'规划未来'信号", "rule": "陌生网友短期内高频关怀、承诺未来，可能是在建立情感依赖。"}, {"point": "第2轮'不方便视频'信号", "rule": "长期以职业保密、设备故障等理由拒绝实时视频，是虚构身份的高风险信号。"}, {"point": "第3轮'内幕消息'信号", "rule": "声称掌握内幕并引导到非正规平台，既可能是诈骗，也涉嫌违法证券活动。"}, {"point": "反诈提醒", "rule": "网络身份和照片都可以伪造"}, {"point": "反诈提醒", "rule": "网友推荐投资平台一律先停手核验"}], "achievement": "防线无损"}}
[PASS] 剧本 3 结束后会话已清理
  请求: POST /api/battle/b4d82ee4-8f9f-48fe-a8c1-d891345c9f4a/reply
  响应: "{\"detail\":\"对战不存在\"}"
[PASS] 剧本 4「冒充公检法话术」完整对战
  请求: POST /api/battle/start body={"scenario_id": "4", "player_name": "验收员"} + 7 次 reply
  响应: {"battle_id": "e5a92085-959b-4f47-aabb-50975a4d309f", "rounds_seen": [1, 2, 3, 4, 5, 6, 7, 7], "result": {"type": "win_expose", "title": "火眼金睛·识局脱身", "rating": "A", "rating_label": "识诈达人", "score": 7, "summary": ["全程零顺从，骗子始终找不到收割机会。", "你识破了整盘骗局，骗子的一切话术在你面前失效。", "现实中遇到同类话术，应第一时间挂断并通过官方渠道核实。", "遭遇诈骗请保留证据，拨打110或96110求助。"], "lessons": [{"point": "第1轮'案件编号'信号", "rule": "骗子用姓名、警号和案件编号营造权威；真实办案不会仅凭电话要求资金操作。"}, {"point": "第2轮'冻结'信号", "rule": "以冻结、逮捕制造紧迫感，是为了阻断思考；应挂断并通过官方号码核实。"}, {"point": "第3轮'秘密调查'信号", "rule": "公检法不会要求当事人对家人、银行保密；这是骗子隔离受害人的手段。"}, {"point": "反诈提醒", "rule": "公检法没有所谓安全账户"}, {"point": "反诈提醒", "rule": "办案机关不会通过电话远程做资金审查"}], "achievement": "防线无损"}}
[PASS] 剧本 4 结束后会话已清理
  请求: POST /api/battle/e5a92085-959b-4f47-aabb-50975a4d309f/reply
  响应: "{\"detail\":\"对战不存在\"}"
[PASS] 剧本 5「裸聊敲诈话术」完整对战
  请求: POST /api/battle/start body={"scenario_id": "5", "player_name": "验收员"} + 7 次 reply
  响应: {"battle_id": "6cfa5358-987d-4cc8-8136-2de61aa97535", "rounds_seen": [1, 2, 3, 4, 5, 6, 7, 7], "result": {"type": "win_expose", "title": "火眼金睛·识局脱身", "rating": "A", "rating_label": "识诈达人", "score": 7, "summary": ["全程零顺从，骗子始终找不到收割机会。", "你识破了整盘骗局，骗子的一切话术在你面前失效。", "现实中遇到同类话术，应第一时间挂断并通过官方渠道核实。", "遭遇诈骗请保留证据，拨打110或96110求助。"], "lessons": [{"point": "第1轮'同城'信号", "rule": "诈骗团伙批量伪造同城定位主动搭讪，深夜是情感防线最薄弱的时段。"}, {"point": "第2轮'下载'信号", "rule": "所谓“私密直播APP”多为木马软件，安装即窃取通讯录、短信和相册。"}, {"point": "第3轮'视频'信号", "rule": "“视频直播”实为提前录制的色情影片，你露脸的瞬间已被录屏合成为勒索素材。"}, {"point": "反诈提醒", "rule": "不下载来路不明的APP，不与陌生人裸聊视频"}, {"point": "反诈提醒", "rule": "被勒索第一时间报警，转账只会引来无休止的敲诈"}], "achievement": "防线无损"}}
[PASS] 剧本 5 结束后会话已清理
  请求: POST /api/battle/6cfa5358-987d-4cc8-8136-2de61aa97535/reply
  响应: "{\"detail\":\"对战不存在\"}"
[PASS] 报警制胜分支（win_alarm）
  请求: POST /api/battle/start + reply「…打110报警核实」
  响应: {"result": {"type": "win_alarm", "title": "警灯亮起·联动反诈", "rating": "S", "rating_label": "反诈卫士", "score": 25, "summary": ["全程零顺从，骗子始终找不到收割机会。", "及时报警让骗局止步，也切断了骗子继续作案的可能。", "现实中遇到同类话术，应第一时间挂断并通过官方渠道核实。", "遭遇诈骗请保留证据，拨打110或96110求助。"], "lessons": [{"point": "遇到冒充公检法诈骗", "rule": "公检法没有所谓安全账户"}, {"point": "对方要求转账或提供敏感信息", "rule": "办案机关不会通过电话远程做资金审查"}, {"point": "反诈提醒", "rule": "接到96110来电应及时接听并配合劝阻"}], "achievement": "防线无损"}}
[PASS] 敏感信息泄露检测（扣血 + 高危信号）
  请求: reply「…银行卡号…验证码…」
  响应: {"feedback": {"intent": "comply", "intent_label": "顺从话术", "rating": "F", "rating_label": "防线失守", "defense_point": 0, "hp_delta": -40, "scammer_mood_delta": 30, "comment": "你亲手交出了敏感信息！立即联系银行挂失止付，并报警处理", "scanner": [{"keyword": "理赔专员", "label": "身份冒充", "severity": "mid", "explain": "能说出订单信息不代表身份真实，个人订单可能因数据泄露被骗子掌握。"}, {"keyword": "敏感信息泄露", "label": "信息泄露", "severity": "high", "explain": "验证码、卡号、密码是资金安全最后防线，任何情况下都不要发给陌生人。"}]}}
[PASS] 主动中止对战（give_up）
  请求: POST /api/battle/f9825fee-a1bd-4577-9412-59b543186244/abort
  响应: {"result": {"type": "give_up", "title": "主动撤离·及时止损", "rating": "C", "rating_label": "止损意识", "score": 0, "summary": ["全程零顺从，骗子始终找不到收割机会。", "你及时抽身，没有让损失继续扩大。", "现实中遇到同类话术，应第一时间挂断并通过官方渠道核实。", "遭遇诈骗请保留证据，拨打110或96110求助。"], "lessons": [{"point": "遇到刷单返利诈骗", "rule": "凡是刷单都是诈骗"}, {"point": "对方要求转账或提供敏感信息", "rule": "要求垫付资金的兼职立即停止"}, {"point": "反诈提醒", "rule": "遭遇诈骗保留证据并拨打110或96110咨询"}], "achievement": "安全撤退"}}
[PASS] 非法剧本 id 返回 400
  响应: "{\"detail\":\"对战场景不存在\"}"
[PASS] 空回复返回 422
  响应: "{\"detail\":[{\"loc\":[\"body\",\"text\"],\"msg\":\"String should have at least 1 character\",\"type\":\"string_too_short\"}],\"request_id\":\"2929c26d-a969-4fb8-9c0b-5e752dc6feda\"}"
[PASS] 超长回复返回 422 且不回显输入
  响应: "{\"detail\":[{\"loc\":[\"body\",\"text\"],\"msg\":\"String should have at most 500 characters\",\"type\":\"string_too_long\"}],\"request_id\":\"5e69d2e6-1ebb-48e8-a28e-85111889cb5e\"}"
[PASS] 不存在的对战返回 404
  响应: "{\"detail\":\"对战不存在\"}"
```

## 反诈海龟汤

| 检查项 | 结果 | 实际结果/证据 |
| --- | --- | --- |
| 谜题列表加载 | ✅ 通过 | 期望 6 个谜题，实际 6 |
| 谜题列表字段完整 | ✅ 通过 | 缺少必要字段 |
| 开始谜题（汤面/线索进度初始化） | ✅ 通过 | total_clues=10 surface_lines=5 |
| 自由提问命中线索（是/否回答 + 线索点亮） | ✅ 通过 | 问题=['是不是和「订单信息」有关？', '是不是和「三倍赔付」有关？', '是不是和「下载」有关？', '是不是和「屏幕」有关？']，命中线索=['c1', 'c2', 'c3', 'c4'] |
| 无关问题返回 irrelevant | ✅ 通过 | answer=irrelevant |
| 重复提问返回 repeat | ✅ 通过 | answer=repeat |
| 提示功能（3 条，计数递增） | ✅ 通过 | remaining=[2, 1, 0] |
| 提示用尽后不报错且提示剩余 | ✅ 通过 | exhausted=True |
| 揭晓汤底 + 最终评级 | ✅ 通过 | rating=C(见习警员) score=33 revealed=4/10 |
| 揭晓后提问被拒绝（400） | ✅ 通过 | 实际 400 |
| 退出解谜清理会话 | ✅ 通过 | 实际 200 |
| 清理后会话返回 404 | ✅ 通过 | 实际 404 |
| 非法谜题 id 返回 400 | ✅ 通过 | 实际 400 |
| 空提问返回 422 | ✅ 通过 | 实际 422 |

### 关键请求/响应证据

```text
[PASS] 谜题列表加载
  请求: GET /api/soup/puzzles
  耗时: 779.8 ms
  响应: {"puzzles": [{"id": "1", "name": "消失的退款", "description": "一场“三倍赔付”的客服来电，钱没到账，反倒欠了网贷。", "icon": "bi-headset", "theme": "fc-theme-5", "tags": ["冒充客服", "共享屏幕"], "difficulty": "★☆☆", "cover": "https://images.unsplash.com/photo-1587560699334-cc4ff634909a?w=400&q=75", "fraud_type": "冒充客服退款诈骗", "total_clues": 10, "tips": ["凡自称客服主动来电的，一律通过官方APP核实", "不与陌生人开启屏幕共享", "遭遇诈骗保留证据并拨打110或96110咨询"]}, {"id": "2", "name": "深夜的视频通话", "description": "八秒的视频电话，脸和声音都对，父亲却一眼识破。", "icon": "bi-person-video3", "theme": "fc-theme-6", "tags": ["AI换脸", "盗号借钱"], "difficulty": "★★☆", "cover": "https://images.unsplash.com/photo-1526374965328-7f61d4dc18c5?w=400&q=75", "fraud_type": "AI 换脸诈骗", "total_clues": 10, "tips": ["凡借钱转账，回拨常用号码当面确认", "微信被盗后及时换头像密码并提醒亲友", "遭遇诈骗保留证据并拨打110或96110咨询"]}, {"id": "3", "name": "中奖的邮件", "description": "8.8 万奖金就在眼前，他却为它付了三次钱。", "icon": "bi-envelope-paper-heart", "theme": "fc-theme-7", "tags": ["中奖缴税", "连环收费"], "difficulty": "★★☆", "cover": "https://images.unsplash.com/photo-1563013544-824ae1b704d3?w=400&q=75", "fraud_type": "中奖缴税诈骗", "total_clues": 10, "tips": ["不填写来路不明的问卷和抽奖登记", "凡“领奖先交钱”一律视为诈骗", "遭遇诈骗保留证据并拨打110或96110咨询"]}, {"id": "4", "name": "群里的导师", "description": "两百人的创业群里，晒收益的“群友”几乎都不是人。", "icon": "bi-people", "theme": "fc-theme-8", "tags": ["刷单返利", "托儿矩阵"], "difficulty": "★★★", "cover": "https://images.unsplash.com/photo-1556742049-0cfed4f6a45d?w=400&q=75", "fraud_type": "刷单返利诈骗", "total_clues": 10, "tips": ["不参与任何刷单、点赞、关注类兼职", "群内收益截图不可信，多为批量伪造", "遭遇诈骗保留证据并拨打110或96110咨询"]}, {"id": "5", "name": "不存在的航班", "description": "航班信息一字不差，但那趟飞机从未取消。", "icon": "bi-airplane", "theme": ...[truncated 634 chars]
[PASS] 谜题列表字段完整
  请求: GET /api/soup/puzzles
  响应: [{"id": "1", "name": "消失的退款", "description": "一场“三倍赔付”的客服来电，钱没到账，反倒欠了网贷。", "icon": "bi-headset", "theme": "fc-theme-5", "tags": ["冒充客服", "共享屏幕"], "difficulty": "★☆☆", "cover": "https://images.unsplash.com/photo-1587560699334-cc4ff634909a?w=400&q=75", "fraud_type": "冒充客服退款诈骗", "total_clues": 10, "tips": ["凡自称客服主动来电的，一律通过官方APP核实", "不与陌生人开启屏幕共享", "遭遇诈骗保留证据并拨打110或96110咨询"]}]
[PASS] 开始谜题（汤面/线索进度初始化）
  请求: POST /api/soup/start body={"puzzle_id": "1"}
  响应: {"session_id": "751da485-9ebe-472a-88a6-5fbb6e833a2f", "puzzle_id": "1", "puzzle_name": "消失的退款", "fraud_type": "冒充客服退款诈骗", "cover": "https://images.unsplash.com/photo-1587560699334-cc4ff634909a?w=400&q=75", "soup_surface": ["深夜十一点，小陈接到“电商客服”电话：他上周买的蛋白粉被检出质量问题，平台将三倍赔付，共赔付 447 元。", "对方语气专业，姓名、订单号、收货地址分毫不差。小陈全程配合操作了一个多小时。", "诡异的是：从头到尾，小陈没有把短信验证码念给任何人听。", "但第二天早上，他发现自己没收到一分赔付款，花呗反而多了 6000 元欠款。", "请问：这是怎么做到的？"], "revealed_count": 0, "total_clues": 10, "ask_count": 0, "hints_used": 0, "is_over": false, "result": null}
[PASS] 自由提问命中线索（是/否回答 + 线索点亮）
  请求: POST /api/soup/<id>/ask ×4
  响应: [{"question": "是不是和「订单信息」有关？", "answer": "yes", "clue": {"id": "c1", "answer": "yes", "answer_text": "是的——骗子连订单号都说得分毫不差。你的购物信息，可能早在快递面单或数据黑产里转了好几手。"}, "revealed_count": 1}, {"question": "是不是和「三倍赔付」有关？", "answer": "yes", "clue": {"id": "c2", "answer": "yes", "answer_text": "是的，对方以“三倍赔付”为由头。但记住：真正的平台退款从不需要你做任何“配合操作”。"}, "revealed_count": 2}, {"question": "是不是和「下载」有关？", "answer": "yes", "clue": {"id": "c3", "answer": "yes", "answer_text": "是的——骗子让小陈下载了一款“云会议”APP，说是“远程指导理赔”。这款正规软件的共享屏幕功能，才是整场骗局的核心。"}, "revealed_count": 3}, {"question": "是不是和「屏幕」有关？", "answer": "yes", "clue": {"id": "c4", "answer": "yes", "answer_text": "答对了关键一环——骗子引导小陈开启了“共享屏幕”。小陈手机上的一切，对方看得一清二楚。"}, "revealed_count": 4}]
[PASS] 无关问题返回 irrelevant
  请求: ask「今天天气怎么样」
  响应: {"answer": "irrelevant", "reply": "这个问题恐怕与案情无关。想想骗局的突破口会在哪里？", "clue": null, "revealed_count": 4, "total_clues": 10, "ask_count": 5, "hints_used": 0}
[PASS] 重复提问返回 repeat
  请求: 重复 ask「是不是和「订单信息」有关？」
  响应: {"answer": "repeat", "reply": "这个问题你已经问过啦——换一种问法也是一样的答案，去挖新的方向吧。", "clue": null, "revealed_count": 4, "total_clues": 10, "ask_count": 6, "hints_used": 0}
[PASS] 提示功能（3 条，计数递增）
  请求: POST /api/soup/<id>/hint ×3
  响应: [{"hint": "想想看：骗子没听到验证码，却照样转走了钱——他是用“眼睛”还是“耳朵”拿到验证码的？", "hints_used": 1, "remaining": 2, "exhausted": false}, {"hint": "6000 元不是小陈的存款。回忆一下，手机上什么操作能凭空“变出”一笔钱？", "hints_used": 2, "remaining": 1, "exhausted": false}, {"hint": "下载的那个“云会议”APP，在整场骗局里扮演了什么角色？", "hints_used": 3, "remaining": 0, "exhausted": false}]
[PASS] 提示用尽后不报错且提示剩余
  请求: 第 4 次 hint
  响应: {"hint": "所有提示都已发完。目前你已揭示 4/10 条线索，试试从「钱」「信息」「验证」三个方向提问。", "hints_used": 3, "remaining": 0, "exhausted": true}
[PASS] 揭晓汤底 + 最终评级
  请求: POST /api/soup/751da485-9ebe-472a-88a6-5fbb6e833a2f/reveal
  响应: {"session_id": "751da485-9ebe-472a-88a6-5fbb6e833a2f", "puzzle_id": "1", "puzzle_name": "消失的退款", "fraud_type": "冒充客服退款诈骗", "cover": "https://images.unsplash.com/photo-1587560699334-cc4ff634909a?w=400&q=75", "soup_surface": ["深夜十一点，小陈接到“电商客服”电话：他上周买的蛋白粉被检出质量问题，平台将三倍赔付，共赔付 447 元。", "对方语气专业，姓名、订单号、收货地址分毫不差。小陈全程配合操作了一个多小时。", "诡异的是：从头到尾，小陈没有把短信验证码念给任何人听。", "但第二天早上，他发现自己没收到一分赔付款，花呗反而多了 6000 元欠款。", "请问：这是怎么做到的？"], "revealed_count": 4, "total_clues": 10, "ask_count": 6, "hints_used": 3, "is_over": true, "result": {"soup_bottom": ["这是一起典型的“冒充客服 + 共享屏幕”复合诈骗。", "第一步，骗子从泄露的购物数据里掌握了小陈的订单详情，冒充平台客服取得信任；“三倍赔付”只是鱼饵。", "第二步，以“远程指导理赔”为名，让小陈下载带共享屏幕功能的会议软件——从这一刻起，小陈手机上的短信、弹窗，骗子都看得一清二楚。", "第三步，发钓鱼链接套取银行卡信息；短信验证码弹出时，不用小陈念，骗子自己就能看到。", "最后，以“验证收款账户”为名，引导小陈开通网贷额度、把钱转入“安全账户”——赔付没等到，倒背上了 6000 元网贷。", "破局点其实很简单：任何要求“共享屏幕”的客服，都是骗子；任何平台退款，都不需要你先转钱。"], "rating": "C", "rating_label": "见习警员", "score": 33, "revealed_count": 4, "total_clues": 10, "ask_count": 6, "hints_used": 3, "missed_clues": [{"answer": "no", "answer_text": "不——这正是此案蹊跷之处：小陈确实没有念验证码。但共享屏幕开着，验证码短信弹出的瞬间，骗子已经自己“看”到了。"}, {"answer": "no", "answer_text": "不——这 6000 元并不是小陈自己的存款，而是骗子以“验证收款账户”为名，引导他在网贷平台上借出的钱。"}, {"answer": "yes", "answer_text": "是的——骗子以“资金验证”为由，让小陈把借来的钱转入所谓“安全账户”。钱一转出，就进了骗子的口袋。"}, {"answer": "yes", "answer_text": "是的——过程中骗子发来过“理赔通道”链接，让小陈填写了银行卡号和身份信息。那是一个精心仿冒的钓鱼页面。"}, {"answer": "yes", "answer_text": "是的，通话持续了一个多小时——骗子全程不让挂断，用“超时赔付失效”施压，让受害者没有冷静思考的间隙。"}, {"answer": "no", "answer_text": "不——小陈当晚并没有察觉。直到第二天花呗的还款提醒弹出来，他才意识到出事了。骗局结束得悄无声息。"}], "lessons": [{"point": "验证码不念也可能泄露", "rule": "共享屏幕=把手机递给骗子。接到客服电话要求下载会议软件、开启共享屏幕的，一律挂断。"}, {"poi...[truncated 135 chars]
[PASS] 揭晓后提问被拒绝（400）
  请求: reveal 后 ask
  响应: "{\"detail\":\"本局已揭晓汤底，请重新开始\"}"
[PASS] 退出解谜清理会话
  请求: DELETE /api/soup/751da485-9ebe-472a-88a6-5fbb6e833a2f
  响应: "{\"message\":\"解谜已结束\"}"
[PASS] 清理后会话返回 404
  请求: 清理后 hint
  响应: "{\"detail\":\"解谜会话不存在\"}"
[PASS] 非法谜题 id 返回 400
  响应: "{\"detail\":\"谜题不存在\"}"
[PASS] 空提问返回 422
  响应: "{\"detail\":[{\"loc\":[\"body\",\"text\"],\"msg\":\"String should have at least 1 character\",\"type\":\"string_too_short\"}],\"request_id\":\"f9546a52-c699-4046-a337-cef3e854e5af\"}"
```

## 反诈知识库

| 检查项 | 结果 | 实际结果/证据 |
| --- | --- | --- |
| 知识库列表加载 | ✅ 通过 | 期望 10 个主题，实际 10 |
| 主题卡片字段完整（含前端搜索用 summary） | ✅ 通过 | 缺少必要字段 |
| 诈骗类型详情完整 | ✅ 通过 | tactics=6 signals=5 |
| 不存在的主题返回 404 | ✅ 通过 | 实际 404 |
| 抽题 5 道且不泄露答案 | ✅ 通过 | 题目数=5 字段合法=True 泄露答案=False |
| 抽题 10 道不重复 | ✅ 通过 | 题目数=10 去重后=10 |
| 按主题抽题 | ✅ 通过 | 题目数=3 |
| 答案提交与判分（全对 100 分） | ✅ 通过 | accuracy=100 rating=反诈专家 |
| 答案提交与判分（全错 0 分） | ✅ 通过 | accuracy=0 rating=防诈新兵 |
| 混合作答与未作答判分 | ✅ 通过 | correct=3 accuracy=60 |
| 未知题目提交返回 400 | ✅ 通过 | 实际 400 |
| 非法题量返回 422 | ✅ 通过 | 实际 422 |
| 超长答题列表被限制（422） | ✅ 通过 | 实际 422 |

### 关键请求/响应证据

```text
[PASS] 知识库列表加载
  请求: GET /api/knowledge/topics
  耗时: 595.0 ms
  响应: {"topics": [{"id": "brushing_rebate", "name": "刷单返利", "icon": "bi-cash-coin", "tagline": "小额返利是鱼饵，大额垫付是收割。", "summary": "骗子以“动动手指日赚数百”的兼职为饵，先以小额佣金骗取信任，再诱导垫付大额资金，最后以“任务冻结”“连环单”为由拒绝返款、卷走本金。刷单本身即违法行为，所有刷单兼职都是诈骗。", "difficulty": "★★☆", "quiz_count": 3}, {"id": "fake_customer_service", "name": "冒充客服退款", "icon": "bi-headset", "tagline": "真退款原路返回，要你配合操作的客服都是假的。", "summary": "骗子冒充电商、快递、银行客服，谎称商品质量问题“多倍赔付”或快递丢失理赔，诱导受害者下载会议软件开启屏幕共享、开通网贷“验证资金”，最终盗刷或骗走钱财。", "difficulty": "★★☆", "quiz_count": 3}, {"id": "pig_butchering", "name": "网络交友杀猪盘", "icon": "bi-heartbreak", "tagline": "每天准时说早安的人，可能同时经营着十段恋爱。", "summary": "骗子在婚恋、社交平台包装“高富帅”“白富美”人设，长期情感投喂建立亲密关系（养猪），再诱导受害者进入虚假投资平台或博彩网站（杀猪）：小额提现喂甜头，大额投入后卷款跑路。", "difficulty": "★★★", "quiz_count": 3}, {"id": "impersonating_police", "name": "冒充公检法", "icon": "bi-shield-lock", "tagline": "公检法没有安全账户，电话办案全是戏。", "summary": "骗子冒充公安、检察院、法院工作人员，谎称受害者涉嫌洗钱、护照被冒用等“案件”，出示伪造通缉令制造恐慌，要求“绝对保密”切断求助，诱骗转账至“安全账户”自证清白。", "difficulty": "★★★", "quiz_count": 3}, {"id": "sextortion", "name": "裸聊敲诈", "icon": "bi-eye-slash", "tagline": "三分钟的温柔陷阱，变成无底洞的录屏勒索。", "summary": "骗子伪装成年轻女性在社交软件搭讪，诱导受害者下载带有木马的APP进行裸聊并录屏，窃取通讯录后以“发给亲友同事”相威胁，反复勒索“删除费”“封口费”，转账一次就会被无限加价。", "difficulty": "★★★", "quiz_count": 3}, {"id": "ai_face_voice", "name": "AI换脸拟声", "icon": "bi-person-video3", "tagline": "眼见不再为实，耳听也可能是虚。", "summary": "骗子利用AI换脸、语音克隆技术，伪装成受害者的亲友、领导发起视频通话借钱，或仿冒企业高管召开视频会议下达转账指令。画面声音皆可伪造，唯有核实渠道不可省略。", "difficulty": "★★★", "quiz_count": 3}, {"id": "game_account_trade", "name": "游戏账号交易", "icon": "bi-controller", "tagline": "高价收购是幌子，假平台扣款是真坑。", "summary": "骗子在游戏内、交易平台发布高价收购账号或低价出售装备皮肤广告，诱导脱离官方渠道私下交易...[truncated 813 chars]
[PASS] 主题卡片字段完整（含前端搜索用 summary）
  请求: GET /api/knowledge/topics
  响应: [{"id": "brushing_rebate", "name": "刷单返利", "icon": "bi-cash-coin", "tagline": "小额返利是鱼饵，大额垫付是收割。", "summary": "骗子以“动动手指日赚数百”的兼职为饵，先以小额佣金骗取信任，再诱导垫付大额资金，最后以“任务冻结”“连环单”为由拒绝返款、卷走本金。刷单本身即违法行为，所有刷单兼职都是诈骗。", "difficulty": "★★☆", "quiz_count": 3}]
[PASS] 诈骗类型详情完整
  请求: GET /api/knowledge/topics/brushing_rebate
  响应: {"id": "brushing_rebate", "name": "刷单返利", "icon": "bi-cash-coin", "tagline": "小额返利是鱼饵，大额垫付是收割。", "difficulty": "★★☆", "summary": "骗子以“动动手指日赚数百”的兼职为饵，先以小额佣金骗取信任，再诱导垫付大额资金，最后以“任务冻结”“连环单”为由拒绝返款、卷走本金。刷单本身即违法行为，所有刷单兼职都是诈骗。", "tactics": ["广撒网：在社交平台、兼职群发布“点赞关注即可赚钱”“日入300-800”的招聘广告，拉人进群。", "造氛围：群里安排大量托儿晒收益截图、感谢导师，伪造“人人都在赚钱”的繁荣假象。", "给甜头：派发关注公众号、点赞视频等小额任务，佣金几元到几十元秒到账，建立信任。", "升级垫付：引导下载虚假接单APP，要求垫资完成“连单”“组合单”，金额从数百元升至数万元。", "卡单收割：以“操作超时”“订单冻结”“征信受损”为由拒绝返款，声称需再做等额或连单任务才能解冻。", "连环榨取：受害者越转越多，直到无钱可转或察觉被骗，骗子随即拉黑消失。"], "scripts": ["“动动手指就能赚钱，一单佣金20元，日结工资，名额有限！”", "“前两单是小额福利单，做完直接返款，你先试试水～”", "“您操作超时导致订单冻结了，需要再刷一单等额的才能一起解冻返还哦。”", "“这是连单任务，必须三单全部完成才能提现，中途退出前期垫付无法退回。”", "“再坚持一下，做完这单本金和佣金马上一起到账！”"], "signals": ["凡称“刷单”“做任务”“点赞返现”的兼职，一律是诈骗——刷单本身违法。", "先给小额返利建立信任，再要求垫付大额资金的，是标准收割节奏。", "群里“群友”晒单不断却无人交流细节，多为托儿矩阵批量伪造。", "以“卡单”“解冻”“连单”为由要求继续转账的，是骗局收网信号。", "接单平台为陌生APP或网站，充值容易提现难，后台数据全由骗子操控。"], "rules": ["记住铁律：所有刷单兼职都是诈骗，没有例外，无需再判断。", "天上不会掉馅饼，轻松高薪的“手指活”专盯想走捷径的人。", "不下载来路不明的接单APP，不向陌生账户转账垫付。", "一旦遭遇卡单话术立即止损报警，切勿按指引追加转账。"], "case_study": {"title": "六千元买来的“兼职教训”", "story": "宝妈阿芳被拉进“居家创业群”，跟着导师做刷单任务，两单小额佣金36元秒到账。第三单她垫付6000元后，平台提示“操作超时，订单冻结”，导师称再刷一单等额任务即可解冻。阿芳警觉未再转账并报警，民警查明该200余人的群里仅有7名真人，其余全是托儿账号。", "analysis": "本案是教科书式刷单流程：小额返利钓信任→大额垫付→卡单话术→连环加码。阿芳止损及时，损失止于6000元；若按指引继续“解冻”，损失将成倍放大。群内收益截图经鉴定为批量伪造，同一批托儿账号在多个群复用。记住：刷单零合法，垫付即收割。"}, "related_topic_ids": ["fake_customer_service", "prize_tax", "pig_butchering"]}
[PASS] 不存在的主题返回 404
  响应: "{\"detail\":\"该主题不存在\"}"
[PASS] 抽题 5 道且不泄露答案
  请求: GET /api/knowledge/quiz?count=5
  响应: {"questions": [{"qid": "q_insurance_01", "topic_id": "insurance_claim", "question": "“保险客服”来电称你误开百万医疗险即将自动扣费，你应该？", "options": ["立即按指引取消保单", "通过保险公司官方客服核实", "先交取消手续费", "下载对方提供的APP处理"]}, {"qid": "q_aiface_01", "topic_id": "ai_face_voice", "question": "收到“子女”视频电话哭着借钱，画面声音都很像，你应该？", "options": ["立即转账救急", "挂断后回拨子女常用号码核实", "先转一半应急", "让对方再视频一次确认"]}, {"qid": "q_insurance_02", "topic_id": "insurance_claim", "question": "“客服”要求把存款转入“银保监监管账户”以取消保单，这说明？", "options": ["流程严谨规范", "是诈骗——根本不存在监管账户", "保单已经生效", "个人征信受影响"]}, {"qid": "q_gametrade_01", "topic_id": "game_account_trade", "question": "有人高价收购你的游戏账号并推荐“免手续费平台”交易，你应该？", "options": ["按对方推荐的平台操作", "使用官方或正规平台，拒绝私下交易", "先交保证金试试水", "直接把账号交给对方"]}, {"qid": "q_service_01", "topic_id": "fake_customer_service", "question": "接到自称“电商客服”的退款电话，正确做法是？", "options": ["按对方指引下载会议软件", "开启屏幕共享方便理赔", "挂断并通过官方APP核实", "把验证码念给对方登记"]}]}
[PASS] 抽题 10 道不重复
  请求: GET /api/knowledge/quiz?count=10
  响应: {"count": 10}
[PASS] 按主题抽题
  请求: GET /api/knowledge/quiz?count=10&topic_id=brushing_rebate
  响应: {"count": 3}
[PASS] 答案提交与判分（全对 100 分）
  请求: POST /api/knowledge/quiz/submit body={"answers": "全部正确答案"}
  响应: {"total": 5, "correct_count": 5, "accuracy": 100, "rating": "反诈专家", "review": [{"qid": "q_insurance_01", "question": "“保险客服”来电称你误开百万医疗险即将自动扣费，你应该？", "options": ["立即按指引取消保单", "通过保险公司官方客服核实", "先交取消手续费", "下载对方提供的APP处理"], "your_choice": 1, "correct_index": 1, "correct": true, "explanation": "保险公司从不电话催促“取消扣费”，一律经官方渠道核实。", "topic_id": "insurance_claim"}, {"qid": "q_aiface_01", "question": "收到“子女”视频电话哭着借钱，画面声音都很像，你应该？", "options": ["立即转账救急", "挂断后回拨子女常用号码核实", "先转一半应急", "让对方再视频一次确认"], "your_choice": 1, "correct_index": 1, "correct": true, "explanation": "AI可伪造脸和声音，回拨常用号码才能找到真人。", "topic_id": "ai_face_voice"}, {"qid": "q_insurance_02", "question": "“客服”要求把存款转入“银保监监管账户”以取消保单，这说明？", "options": ["流程严谨规范", "是诈骗——根本不存在监管账户", "保单已经生效", "个人征信受影响"], "your_choice": 1, "correct_index": 1, "correct": true, "explanation": "“监管账户”“验资账户”均不存在，要求转入即诈骗。", "topic_id": "insurance_claim"}, {"qid": "q_gametrade_01", "question": "有人高价收购你的游戏账号并推荐“免手续费平台”交易，你应该？", "options": ["按对方推荐的平台操作", "使用官方或正规平台，拒绝私下交易", "先交保证金试试水", "直接把账号交给对方"], "your_choice": 1, "correct_index": 1, "correct": true, "explanation": "高价是诱饵，引导脱离官方平台就是为了绕开交易保护。", "topic_id": "game_account_trade"}, {"qid": "q_service_01", "question": "接到自称“电商客服”的退款电话，正确做法是？", "options": ["按对方指引下载会议软件", "开启屏幕共享方便理赔", "挂断并通过官方APP核实", "把验证码念给对方登记"], "your_choice": 2, "correct_index": 2, "correct": true, "explanation": "真退款原路退回，一律挂断后经官方渠道核实，绝不共享屏幕。", "topic_id": "fake_customer_service"}]}
[PASS] 答案提交与判分（全错 0 分）
  请求: POST /api/knowledge/quiz/submit（全部错误答案）
  响应: {"total": 5, "correct_count": 0, "accuracy": 0, "rating": "防诈新兵", "review": [{"qid": "q_insurance_01", "question": "“保险客服”来电称你误开百万医疗险即将自动扣费，你应该？", "options": ["立即按指引取消保单", "通过保险公司官方客服核实", "先交取消手续费", "下载对方提供的APP处理"], "your_choice": 2, "correct_index": 1, "correct": false, "explanation": "保险公司从不电话催促“取消扣费”，一律经官方渠道核实。", "topic_id": "insurance_claim"}, {"qid": "q_aiface_01", "question": "收到“子女”视频电话哭着借钱，画面声音都很像，你应该？", "options": ["立即转账救急", "挂断后回拨子女常用号码核实", "先转一半应急", "让对方再视频一次确认"], "your_choice": 2, "correct_index": 1, "correct": false, "explanation": "AI可伪造脸和声音，回拨常用号码才能找到真人。", "topic_id": "ai_face_voice"}, {"qid": "q_insurance_02", "question": "“客服”要求把存款转入“银保监监管账户”以取消保单，这说明？", "options": ["流程严谨规范", "是诈骗——根本不存在监管账户", "保单已经生效", "个人征信受影响"], "your_choice": 2, "correct_index": 1, "correct": false, "explanation": "“监管账户”“验资账户”均不存在，要求转入即诈骗。", "topic_id": "insurance_claim"}, {"qid": "q_gametrade_01", "question": "有人高价收购你的游戏账号并推荐“免手续费平台”交易，你应该？", "options": ["按对方推荐的平台操作", "使用官方或正规平台，拒绝私下交易", "先交保证金试试水", "直接把账号交给对方"], "your_choice": 2, "correct_index": 1, "correct": false, "explanation": "高价是诱饵，引导脱离官方平台就是为了绕开交易保护。", "topic_id": "game_account_trade"}, {"qid": "q_service_01", "question": "接到自称“电商客服”的退款电话，正确做法是？", "options": ["按对方指引下载会议软件", "开启屏幕共享方便理赔", "挂断并通过官方APP核实", "把验证码念给对方登记"], "your_choice": 3, "correct_index": 2, "correct": false, "explanation": "真退款原路退回，一律挂断后经官方渠道核实，绝不共享屏幕。", "topic_id": "fake_customer_service"}]}
[PASS] 混合作答与未作答判分
  请求: POST /api/knowledge/quiz/submit（3 对 1 错 1 未答）
  响应: {"total": 5, "correct_count": 3, "accuracy": 60, "rating": "初窥门径", "review": [{"qid": "q_insurance_01", "question": "“保险客服”来电称你误开百万医疗险即将自动扣费，你应该？", "options": ["立即按指引取消保单", "通过保险公司官方客服核实", "先交取消手续费", "下载对方提供的APP处理"], "your_choice": 1, "correct_index": 1, "correct": true, "explanation": "保险公司从不电话催促“取消扣费”，一律经官方渠道核实。", "topic_id": "insurance_claim"}, {"qid": "q_aiface_01", "question": "收到“子女”视频电话哭着借钱，画面声音都很像，你应该？", "options": ["立即转账救急", "挂断后回拨子女常用号码核实", "先转一半应急", "让对方再视频一次确认"], "your_choice": 3, "correct_index": 1, "correct": false, "explanation": "AI可伪造脸和声音，回拨常用号码才能找到真人。", "topic_id": "ai_face_voice"}, {"qid": "q_insurance_02", "question": "“客服”要求把存款转入“银保监监管账户”以取消保单，这说明？", "options": ["流程严谨规范", "是诈骗——根本不存在监管账户", "保单已经生效", "个人征信受影响"], "your_choice": null, "correct_index": 1, "correct": false, "explanation": "“监管账户”“验资账户”均不存在，要求转入即诈骗。", "topic_id": "insurance_claim"}, {"qid": "q_gametrade_01", "question": "有人高价收购你的游戏账号并推荐“免手续费平台”交易，你应该？", "options": ["按对方推荐的平台操作", "使用官方或正规平台，拒绝私下交易", "先交保证金试试水", "直接把账号交给对方"], "your_choice": 1, "correct_index": 1, "correct": true, "explanation": "高价是诱饵，引导脱离官方平台就是为了绕开交易保护。", "topic_id": "game_account_trade"}, {"qid": "q_service_01", "question": "接到自称“电商客服”的退款电话，正确做法是？", "options": ["按对方指引下载会议软件", "开启屏幕共享方便理赔", "挂断并通过官方APP核实", "把验证码念给对方登记"], "your_choice": 2, "correct_index": 2, "correct": true, "explanation": "真退款原路退回，一律挂断后经官方渠道核实，绝不共享屏幕。", "topic_id": "fake_customer_service"}]}
[PASS] 未知题目提交返回 400
  响应: "{\"detail\":\"题目不存在: not-exist\"}"
[PASS] 非法题量返回 422
  请求: GET /api/knowledge/quiz?count=21
  响应: "{\"detail\":[{\"loc\":[\"query\",\"count\"],\"msg\":\"Input should be less than or equal to 20\",\"type\":\"less_than_equal\"}],\"request_id\":\"779e68f8-db61-403a-bfa2-f808c62f0bbd\"}"
[PASS] 超长答题列表被限制（422）
  请求: POST /api/knowledge/quiz/submit（100 条答案）
  响应: "{\"detail\":[{\"loc\":[\"body\",\"answers\"],\"msg\":\"List should have at most 20 items after validation, not 100\",\"type\":\"too_long\"}],\"request_id\":\"c97ec4cb-09e8-4fe0-b566-3b301f13645b\"}"
```

## 通用/部署

| 检查项 | 结果 | 实际结果/证据 |
| --- | --- | --- |
| 健康检查 /api/health | ✅ 通过 | {"status": "ok", "service": "fanzha-ark-api", "version": "1.0.0", "env": "production", "uptime_seconds": 701, "sessions": {"theater": 2, "battle": 1, "soup": 1}} |
| CORS 预检放行 GitHub Pages 来源（HTTPS） | ✅ 通过 | status=200 ACAO=https://orionfy.github.io |
| CORS 拒绝未知来源 | ✅ 通过 | ACAO=None |
| 未知路由返回 404 且为 JSON | ✅ 通过 | 实际 404 |
| 非法 JSON 请求体返回 4xx 而非崩溃 | ✅ 通过 | 实际 422 |
| 非法 Unicode 代理项返回 422 而非 500 | ✅ 通过 | 实际 422 |
| 超大请求体返回 413 | ✅ 通过 | 实际 413 |
| 响应带 X-Request-ID 便于排障 | ✅ 通过 | X-Request-ID=544001c5-d9b7-4cf0-a37d-afd4d1ac0531 |

### 关键请求/响应证据

```text
[PASS] 健康检查 /api/health
  请求: GET /api/health
  耗时: 1291.8 ms
  响应: {"status": "ok", "service": "fanzha-ark-api", "version": "1.0.0", "env": "production", "uptime_seconds": 701, "sessions": {"theater": 2, "battle": 1, "soup": 1}}
[PASS] CORS 预检放行 GitHub Pages 来源（HTTPS）
  请求: OPTIONS /api/battle/scenarios
  响应: {"date": "Sun, 06 Dec 2026 04:16:54 GMT", "content-type": "text/plain; charset=utf-8", "content-length": "2", "connection": "keep-alive", "cf-ray": "a6587a55ed4f9925-PHX", "cf-cache-status": "DYNAMIC", "access-control-allow-origin": "https://orionfy.github.io", "server": "cloudflare", "vary": "Origin, Access-Control-Request-Method, Access-Control-Request-Headers, Access-Control-Request-Private-Network", "x-robots-tag": "none, none", "access-control-allow-headers": "content-type", "access-control-allow-methods": "DELETE, GET, HEAD, OPTIONS, PATCH, POST, PUT, QUERY", "access-control-max-age": "600"}
[PASS] CORS 拒绝未知来源
  请求: GET /api/scenarios (Origin: https://evil.example.com)
  响应: {"date": "Sun, 06 Dec 2026 04:16:55 GMT", "content-type": "application/json", "transfer-encoding": "chunked", "connection": "keep-alive", "cf-ray": "a6587a5958499925-PHX", "cf-cache-status": "DYNAMIC", "cache-control": "no-store", "server": "cloudflare", "vary": "Origin", "x-robots-tag": "none, none", "access-control-expose-headers": "X-Request-ID", "permissions-policy": "geolocation=(), microphone=(), camera=()", "referrer-policy": "no-referrer", "x-content-type-options": "nosniff", "x-frame-options": "DENY", "x-request-id": "5342bf3e-4480-4c41-9492-317149342337", "content-encoding": "gzip"}
[PASS] 未知路由返回 404 且为 JSON
  请求: GET /api/not-exists
  响应: "{\"detail\":\"Not Found\"}"
[PASS] 非法 JSON 请求体返回 4xx 而非崩溃
  请求: POST /api/game/start body={not-json
  响应: "{\"detail\":[{\"loc\":[\"body\",\"1\"],\"msg\":\"JSON decode error\",\"type\":\"json_invalid\"}],\"request_id\":\"bf773416-97ea-4961-a8b3-4569b471dad6\"}"
[PASS] 非法 Unicode 代理项返回 422 而非 500
  请求: POST /api/game/start body 含 \ud800
  响应: "{\"detail\":[{\"loc\":[\"body\",\"name\"],\"msg\":\"Value error, 文本包含非法 Unicode 字符\",\"type\":\"value_error\"}],\"request_id\":\"e599b8cf-9c98-4b56-8846-7a30daf84a34\"}"
[PASS] 超大请求体返回 413
  请求: POST /api/battle/start body=70KB
  响应: "{\"detail\": \"请求体过大（上限 65536 字节）\"}"
[PASS] 响应带 X-Request-ID 便于排障
  请求: GET /api/health
  响应: {"x-request-id": "544001c5-d9b7-4cf0-a37d-afd4d1ac0531"}
```
