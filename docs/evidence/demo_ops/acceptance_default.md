# 演示环境自动验收报告

- 时间：2026-12-07 01:46:33
- 代码版本：`39f3a5e`
- 后端：`http://127.0.0.1:8000`（env=production）
- 数据：`C:\Users\12839\Desktop\dachuang\fanzha-ark\runtime\demo\data\research.sqlite3`
- 结果：PASS=10 / FAIL=0 / SKIP=1（退出码 0）

| 环境 | 检查项 | 结果 | 详情 |
| --- | --- | --- | --- |
| LOCAL | Python 环境与依赖 | PASS | Python 3.10.11；fastapi=0.162.5,uvicorn=0.54.0,pydantic=2.14.4 |
| LOCAL | 后端健康检查 | PASS | status=ok env=production version=1.0.0 uptime=21s |
| LOCAL | 剧场-场景列表 | PASS | HTTP 200，9 条 |
| LOCAL | 实战营-剧本列表 | PASS | HTTP 200，5 条 |
| LOCAL | 海龟汤-谜题列表 | PASS | HTTP 200，6 条 |
| LOCAL | 知识库-主题列表 | PASS | HTTP 200，10 条 |
| LOCAL | 知识库抽题→交卷→判分 | PASS | 2 题；accuracy=0；review=2 条 |
| LOCAL | 知情同意→答题→研究记录→档案 | PASS | quiz_id=True；submit HTTP=200；profile knowledge.completed=1；已撤回同意并清理测试记录 |
| LOCAL | 研究数据库完整性 | PASS | 路径=C:\Users\12839\Desktop\dachuang\fanzha-ark\runtime\demo\data\research.sqlite3；integrity=ok；events=4, participants=2, server_runs=2 |
| INTEGRATION | C 组数据链路自动化测试（tests/test_research.py） | PASS | 4 passed, 2 warnings in 2.94s |
| PUBLIC | 公网 API 检查 | SKIP | 未提供 -PublicUrl；公网验收需在发布后单独执行 |
