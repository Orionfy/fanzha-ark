# 联合验收浏览器 UI 检查记录（A 前端 × B 后端 × C 研究数据）

- 执行时间：2026-12-06T21:57:46+08:00
- 前端静态服务：http://127.0.0.1:5500（集成分支 `integration/midterm-abc` 工作区）
- 集成后端：https://decide-representative-sussex-finding.trycloudflare.com（B 组后端 + C 组研究数据模块，SQLite 持久化）
- 浏览器：本机 Chrome（Playwright headless，1280×900）
- 检查项：36 项，通过 36 项，失败 0 项

## 四模块加载与统一配置

| 模块 | 列表条数 | API 请求数 | API base | 来源 |
| --- | --- | --- | --- | --- |
| 闯关剧场 | 9 | 3 | https://decide-representative-sussex-finding.trycloudflare.com | query |
| 话术实战营 | 5 | 2 | https://decide-representative-sussex-finding.trycloudflare.com | query |
| 反诈海龟汤 | 6 | 3 | https://decide-representative-sussex-finding.trycloudflare.com | query |
| 反诈知识库 | 10 | 3 | https://decide-representative-sussex-finding.trycloudflare.com | query |

## 检查明细

| 检查项 | 结果 | 证据 |
| --- | --- | --- |
| 集成后端健康检查 | ✅ 通过 | HTTP 200 |
| 闯关剧场：统一 API 配置生效（三别名一致） | ✅ 通过 | config={'base': 'https://decide-representative-sussex-finding.trycloudflare.com', 'aliasA': 'https://decide-representative-sussex-finding.trycloudflare.com', 'aliasC': 'https://decide-representative-sussex-finding.trycloudflare.com', 'source': 'query', 'research': True, 'progress': True} |
| 闯关剧场：数据来自集成后端（9 条） | ✅ 通过 | 选择器 .scenario-card 命中 9 |
| 闯关剧场：/api/ 请求全部指向集成后端且无 8000 回环 | ✅ 通过 | 请求=3 错误域名=[] 回环=[] |
| 闯关剧场：研究数据客户端已加载 | ✅ 通过 | ArkResearch=True |
| 闯关剧场：无未捕获 JS 错误 | ✅ 通过 | pageerror=[] console=[] |
| 话术实战营：统一 API 配置生效（三别名一致） | ✅ 通过 | config={'base': 'https://decide-representative-sussex-finding.trycloudflare.com', 'aliasA': 'https://decide-representative-sussex-finding.trycloudflare.com', 'aliasC': 'https://decide-representative-sussex-finding.trycloudflare.com', 'source': 'query', 'research': True, 'progress': True} |
| 话术实战营：数据来自集成后端（5 条） | ✅ 通过 | 选择器 .script-card 命中 5 |
| 话术实战营：/api/ 请求全部指向集成后端且无 8000 回环 | ✅ 通过 | 请求=2 错误域名=[] 回环=[] |
| 话术实战营：研究数据客户端已加载 | ✅ 通过 | ArkResearch=True |
| 话术实战营：无未捕获 JS 错误 | ✅ 通过 | pageerror=[] console=[] |
| 反诈海龟汤：统一 API 配置生效（三别名一致） | ✅ 通过 | config={'base': 'https://decide-representative-sussex-finding.trycloudflare.com', 'aliasA': 'https://decide-representative-sussex-finding.trycloudflare.com', 'aliasC': 'https://decide-representative-sussex-finding.trycloudflare.com', 'source': 'query', 'research': True, 'progress': True} |
| 反诈海龟汤：数据来自集成后端（6 条） | ✅ 通过 | 选择器 .puzzle-card 命中 6 |
| 反诈海龟汤：/api/ 请求全部指向集成后端且无 8000 回环 | ✅ 通过 | 请求=3 错误域名=[] 回环=[] |
| 反诈海龟汤：研究数据客户端已加载 | ✅ 通过 | ArkResearch=True |
| 反诈海龟汤：无未捕获 JS 错误 | ✅ 通过 | pageerror=[] console=[] |
| 反诈知识库：统一 API 配置生效（三别名一致） | ✅ 通过 | config={'base': 'https://decide-representative-sussex-finding.trycloudflare.com', 'aliasA': 'https://decide-representative-sussex-finding.trycloudflare.com', 'aliasC': 'https://decide-representative-sussex-finding.trycloudflare.com', 'source': 'query', 'research': True, 'progress': True} |
| 反诈知识库：数据来自集成后端（10 条） | ✅ 通过 | 选择器 .topic-card 命中 10 |
| 反诈知识库：/api/ 请求全部指向集成后端且无 8000 回环 | ✅ 通过 | 请求=3 错误域名=[] 回环=[] |
| 反诈知识库：研究数据客户端已加载 | ✅ 通过 | ArkResearch=True |
| 反诈知识库：无未捕获 JS 错误 | ✅ 通过 | pageerror=[] console=[] |
| 首页：统一 API 配置生效 | ✅ 通过 | config={'base': 'https://decide-representative-sussex-finding.trycloudflare.com', 'aliasA': 'https://decide-representative-sussex-finding.trycloudflare.com', 'progress': True, 'dialog': True} |
| 首页：个人档案（A 组本机学习记录）展示正常 | ✅ 通过 | values={'count': '0', 'coverage': '0/4', 'accuracy': '—'} |
| 首页：无未捕获 JS 错误 | ✅ 通过 | pageerror=[] |
| 知识库：列表加载（10 个主题） | ✅ 通过 |  |
| 知识库：主题详情浏览正常 | ✅ 通过 | 详情小节数=6 |
| 研究数据：面板加载完成且同意按钮可用 | ✅ 通过 |  |
| 研究数据：同意操作成功（面板显示已同意） | ✅ 通过 | 研究数据与隐私（自愿）  用于反诈教育平台可用性和学习过程研究。仅记录随机标识、同意状态、模块、事件、时间及适用的答题得分，不记录姓名、学号、联系方式或自由对话。拒绝不影响学习。可随时撤回并删除服务器中的相关记录。已导出并汇总的结果不能保证追回。 当前为开发测试环境。  同意参与拒绝 / 撤回并删除  已同意，可随时撤 |
| 研究数据：PUT /api/research/consent 200 | ✅ 通过 | responses=[{'url': 'https://decide-representative-sussex-finding.trycloudflare.com/api/research/consent', 'status': 200}, {'url': 'https://decide-representative-sussex-finding.trycloudflare.com/api/research/consent', 'status': 200}] |
| 知识库：自测交卷并展示结果页 | ✅ 通过 | 防诈新兵 0% 正确率 5 题目总数 0 答对 5 答错 逐题回顾 回答错误 冒充公检法 “公安局民警”来电称你涉嫌洗钱，要求转账到“安全账户”自证清白，你应该？ A 配合调查尽快转账 你的答案 B 先转一部分表诚意 C 挂断并拨打110或96110核实 正确答案 D 转账后保留凭证申诉 公检法不存在安全账户，挂断后拨 |
| 知识库：结果页包含评级与逐题复盘 | ✅ 通过 | 防诈新兵 0% 正确率 5 题目总数 0 答对 5 答错 逐题回顾 回答错误 冒充公检法 “公安局民警”来电称你涉嫌洗钱，要求转账到“安全账户”自证清白，你应该？ A 配合调查尽快转账 你的答案 B 先转一部分表诚意 C 挂断并拨打110或 |
| 研究数据：浏览器已生成匿名 UUID v4 | ✅ 通过 | uuid=743f1519-c33c-4e57-add3-df796e81e487 |
| 研究数据：知识库 started/completed 已写入研究库 | ✅ 通过 | knowledge={'started': 1, 'completed': 1, 'aborted': 0, 'correct': 0, 'total': 5, 'accuracy': 0.0} |
| 研究数据：档案正确率与训练次数可读 | ✅ 通过 | training_count=1 total=5 accuracy=0.0 |
| 研究数据：刷新后匿名 UUID 保持稳定 | ✅ 通过 | before=743f1519-c33c-4e57-add3-df796e81e487 after=743f1519-c33c-4e57-add3-df796e81e487 |
| 研究数据：刷新后知情同意状态保持 | ✅ 通过 | consent={'accepted': True, 'version': 'midterm-v1'} |

## 截图

![研究数据同意面板](../../screenshots/round3/joint_knowledge_consent.png)

![知识库自测结果页](../../screenshots/round3/joint_knowledge_result.png)

## 汇总请求统计

- 四模块页面 /api/ 请求总数：11
- 全部发往集成后端 `decide-representative-sussex-finding.trycloudflare.com`：True
- 发往旧地址 127.0.0.1:8000 的请求：0
- 未捕获 JS 错误：0；console error：0

## 结论

- 统一 API 配置（api-config.js → ARK_API_CONFIG → ArkApiBase/ARK_API_BASE_URL）在真实浏览器中生效；
- 知识库原有功能（列表/详情/自测/判分/结果页）完整可用，评分结果正常；
- 知情同意后，知识库训练事件由服务端写入 C 组研究库，个人档案可读取；
- 四模块页面无未捕获 JS 错误、无 API 失败请求、无旧地址请求。