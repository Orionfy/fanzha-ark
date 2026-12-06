# P2 数据一致性专项报告（隔离实例）

- 时间：2026-12-07T02:23:59+08:00
- 目标：`http://127.0.0.1:8050`；数据库：`C:\Users\12839\Desktop\dachuang\fanzha-ark\runtime\round6\data\research.sqlite3`（合成 UUID，无真实用户数据）
- 结果：**23 PASS / 0 FAIL**

| 检查项 | 结果 | 详情 |
| --- | --- | --- |
| 同一用户第 1 次训练提交 | PASS | HTTP 200 |
| 同一用户第 2 次训练提交 | PASS | HTTP 200 |
| 同一用户第 3 次训练提交 | PASS | HTTP 200 |
| 同一用户 3 次训练档案计数正确 | PASS | knowledge={'started': 3, 'completed': 3, 'aborted': 0, 'correct': 1, 'total': 6, 'accuracy': 0.16666666666666666} training_count=3 |
| 同一用户事件无重复（started=3, completed=3） | PASS | stats={('knowledge', 'completed'): 3, ('knowledge', 'started'): 3} |
| 同一用户每次训练 run_id 唯一（无覆盖/重复） | PASS | runs=3 |
| 10 用户并发各完成 2 次训练全部成功 | PASS | 20 次提交 |
| 多用户数据互不串扰（每用户 completed=2） | PASS | 逐 UUID 校验事件归属 |
| 拒绝同意后仍可正常答题（业务不被阻断） | PASS | HTTP 200 |
| 拒绝同意不产生研究记录 | PASS | events={} profile_completed=0 |
| 撤回前已产生研究事件 | PASS | events={('knowledge', 'completed'): 1, ('knowledge', 'started'): 1} |
| 撤回同意后研究记录被删除（现有规则） | PASS | events_after={} participant_rows=0 |
| 撤回后档案不再显示历史训练 | PASS | training_count=0 |
| 读取档案与写入事件并发无失败 | PASS | codes=[200] |
| 并发写入后档案计数准确 | PASS | 3 -> 13 |
| 后端运行中在线备份成功且 integrity=ok | PASS | rows={'events': 1418, 'participants': 153, 'server_runs': 709} |
| 备份行数与运行中数据库一致 | PASS | backup=1418 live=1418 |
| 恢复前停止后端 | PASS | exit=0 |
| 恢复备份成功 | PASS | exit=0 |
| 恢复后后端重新启动 | PASS | launcher=20608 |
| 恢复后数据与备份快照一致（用户A completed） | PASS | snapshot=13 restored=13 |
| 恢复后数据库完整性正常 | PASS | integrity=ok |
| 恢复后未混入拒绝同意用户数据 | PASS | events={} |