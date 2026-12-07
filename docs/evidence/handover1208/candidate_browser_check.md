# 12月8日候选树浏览器兼容性验证（integration + PR#9 + PR#8，本地试验合并）

- 时间：2026-12-07T13:24:42+08:00
- 前端：`http://127.0.0.1:5600`（候选合并树静态文件）；API：`http://127.0.0.1:8060`（候选合并树后端，独立数据库）
- 结果：**21 PASS / 0 FAIL**

| 检查项 | 结果 | 详情 |
| --- | --- | --- |
| A 组自测：6 道题 × 3 选项 = 18 个单选项 | PASS | radio=18 |
| A 组自测：提交后立即显示当次反馈 | PASS | mark=答对 6 / 6 题 |
| A 组自测：不把成绩写入本地练习档案 | PASS | stored_assessment=False |
| A 组自测：不向服务端提交 assessment | PASS | requests=[] |
| A 组首页本地档案存在且与自测分离 | PASS | note=这个浏览器还没有训练记录。 |
| A 组首页无未捕获 JS 错误 | PASS | errors=[] |
| C 组：知情同意操作成功 | PASS | 已点击同意并继续 |
| C 组：知识库到 5 题并显示判分/解析 | PASS | 防诈新兵 0% 正确率 5 题目总数 0 答对 5 答错 逐题回顾 回答错误 网络交友杀猪盘 网恋对象推荐“内部理财渠道”并展示盈利截图，你应该？ A 小额试水观察 你的答案 B 果断拒绝并举报 正确答案 C 请教群里其他投资者 D 借钱跟 |
| C 组：浏览器生成匿名 UUID | PASS | uuid=3b554141-70c8-461c-bbc3-5e74d35ff8d4 |
| C 组：服务端研究档案记录知识库训练 | PASS | knowledge={'started': 1, 'completed': 1, 'aborted': 0, 'correct': 0, 'total': 5, 'accuracy': 0.0} |
| C 组 PR#8 语义：情境自测不进入服务端研究档案 | PASS | latest_assessment=None |
| C 组：刷新后 UUID 保持稳定 | PASS | uuid=3b554141-70c8-461c-bbc3-5e74d35ff8d4 |
| C 组：知识库页面无未捕获 JS 错误 | PASS | errors=[] |
| theater：统一 API 配置生效且请求目标正确 | PASS | config=True, requests=['http://127.0.0.1:8060/api/scenarios', 'http://127.0.0.1:8060/api/research/notice'] |
| theater：无未捕获 JS 错误 | PASS | errors=[] |
| battle：统一 API 配置生效且请求目标正确 | PASS | config=True, requests=['http://127.0.0.1:8060/api/battle/scenarios', 'http://127.0.0.1:8060/api/research/notice'] |
| battle：无未捕获 JS 错误 | PASS | errors=[] |
| soup：统一 API 配置生效且请求目标正确 | PASS | config=True, requests=['http://127.0.0.1:8060/api/soup/puzzles', 'http://127.0.0.1:8060/api/research/notice'] |
| soup：无未捕获 JS 错误 | PASS | errors=[] |
| knowledge：统一 API 配置生效且请求目标正确 | PASS | config=True, requests=['http://127.0.0.1:8060/api/knowledge/topics', 'http://127.0.0.1:8060/api/research/notice'] |
| knowledge：无未捕获 JS 错误 | PASS | errors=[] |