# 知识库 × C 组研究数据链路联合验收记录

- 执行时间：2026-12-07T02:33:32+08:00
- 被测代码：集成分支 `integration/midterm-abc`（B 组后端 + C 组数据模块 + A 组前端接线）
- 运行方式：真实 Uvicorn 进程（127.0.0.1:8011，APP_ENV=production）+ 真实 SQLite（`joint_knowledge_data.sqlite3`）+ 真实进程重启
- 脚本：`scripts/knowledge_data_integration_check.py`（可重复执行，自动清理测试数据库）
- 检查项：28 项，通过 28 项，失败 0 项；总耗时 4.6s

## 结果总览

| 测试组 | 检查项 | 通过 | 失败 | 结果 |
| --- | --- | --- | --- | --- |
| 启动 | 1 | 1 | 0 | 通过 |
| 原有功能 | 2 | 2 | 0 | 通过 |
| 知情同意 | 7 | 7 | 0 | 通过 |
| 知识库 | 2 | 2 | 0 | 通过 |
| 数据写入 | 5 | 5 | 0 | 通过 |
| 异常处理 | 2 | 2 | 0 | 通过 |
| 授权导出 | 2 | 2 | 0 | 通过 |
| 重启恢复 | 4 | 4 | 0 | 通过 |
| 跨模块埋点 | 1 | 1 | 0 | 通过 |
| 兼容性 | 2 | 2 | 0 | 通过 |

## 明细

| 测试组 | 检查项 | 结果 | 证据 |
| --- | --- | --- | --- |
| 启动 | 集成后端启动成功（B+C 同进程） | ✅ 通过 | 1580 ms |
| 原有功能 | 知识库列表 10 个主题 | ✅ 通过 | 实际 10 |
| 原有功能 | 主题详情完整（套路/话术/信号/法则/案例） | ✅ 通过 |  |
| 知情同意 | 研究说明接口返回版本/环境 | ✅ 通过 | {"version": "midterm-v1", "text": "用于反诈教育平台可用性和学习过程研究。仅记录随机标识、同意状态、模块、事件、时间及适用的答题得分，不记录姓名、学号、联系方式或自由对话。拒绝不影响学习。可随时撤回并删除服务器中的相关记录。已导出并汇总的结果不能保证追回。", "dataset": "development"} |
| 知情同意 | 新匿名标识默认未同意 | ✅ 通过 |  |
| 知识库 | 未同意时仍可正常抽题（5 题，含 quiz_id） | ✅ 通过 | quiz_id=782f07cf-e686-4c5a-a79e-574442ee8d42 |
| 知识库 | 未同意时交卷判分正常（不因研究数据受限） | ✅ 通过 | status=200 |
| 知情同意 | 未同意时研究库无任何参与者/事件记录 | ✅ 通过 | snapshot={'participants': 0, 'server_runs': 0, 'events': 0, 'event_rows': [], 'duplicate_groups': 0} |
| 数据写入 | 同意后知识库答题完成并生成 started/completed | ✅ 通过 | knowledge={'started': 1, 'completed': 1, 'aborted': 0, 'correct': 5, 'total': 5, 'accuracy': 1.0} |
| 数据写入 | 服务端判分正确（全对 100 分） | ✅ 通过 | accuracy=100 rating=反诈专家 |
| 数据写入 | 档案客观题统计正确（correct/total/accuracy） | ✅ 通过 | 5/5 accuracy=1.0 |
| 数据写入 | 培训次数按 completed 统计（1 次） | ✅ 通过 | training_count=1 |
| 数据写入 | SQLite 落库：2 条事件（started/completed）且无重复 | ✅ 通过 | {'participants': 1, 'server_runs': 1, 'events': 2, 'event_rows': [('knowledge', 'started', None, None, None, 'development'), ('knowledge', 'completed', 5, 5, None, 'development')], 'duplicate_groups': 0} |
| 异常处理 | 同一 quiz_id 重复交卷被拒绝（409） | ✅ 通过 | status=409 |
| 异常处理 | 旧事件写入接口被禁止（403，事件仅由服务端记录） | ✅ 通过 | status=403 |
| 授权导出 | 无令牌/错误令牌被拒绝（403） | ✅ 通过 | no_token=403 bad=403 |
| 授权导出 | 正确令牌导出 UTF-8 BOM CSV，字段符合协议 | ✅ 通过 | status=200 rows=2 |
| 重启恢复 | 重启后档案记录完整保留（与重启前一致） | ✅ 通过 | before={'started': 1, 'completed': 1, 'aborted': 0, 'correct': 5, 'total': 5, 'accuracy': 1.0} after={'started': 1, 'completed': 1, 'aborted': 0, 'correct': 5, 'total': 5, 'accuracy': 1.0} |
| 重启恢复 | 重启后 knowledge started/completed/correct 不丢失 | ✅ 通过 | {'started': 1, 'completed': 1, 'aborted': 0, 'correct': 5, 'total': 5, 'accuracy': 1.0} |
| 重启恢复 | 重启后 CSV 导出内容一致（无重复/无错误关联） | ✅ 通过 | before_len=318 after_len=318 |
| 重启恢复 | 重启后 SQLite 事件仍为 2 条且无重复 | ✅ 通过 | events=2 |
| 跨模块埋点 | 实战营 started/completed 由服务端记录 | ✅ 通过 | battle={'started': 1, 'completed': 1, 'aborted': 0, 'correct': 0, 'total': 0, 'accuracy': None} |
| 兼容性 | 旧客户端（无 X-Anonymous-ID）仍可抽题/交卷 | ✅ 通过 | status=200 |
| 兼容性 | 旧客户端不传 quiz_id 仍可普通练习（200） | ✅ 通过 | status=200 |
| 知情同意 | 撤回同意后该标识研究记录被删除 | ✅ 通过 | snapshot={'participants': 0, 'server_runs': 0, 'events': 0, 'event_rows': [], 'duplicate_groups': 0} |
| 知情同意 | 撤回后档案不可再读取到历史研究记录 | ✅ 通过 | status=200 |
| 知情同意 | 拒绝同意用户可正常完成知识库答题 | ✅ 通过 | status=200 |
| 知情同意 | 拒绝同意用户无任何研究记录 | ✅ 通过 | {'participants': 0, 'server_runs': 0, 'events': 0, 'event_rows': [], 'duplicate_groups': 0} |

## 重启前后 SQLite 快照

```json
{
  "before_restart": {
    "participants": 1,
    "server_runs": 1,
    "events": 2,
    "event_rows": [
      [
        "knowledge",
        "started",
        null,
        null,
        null,
        "development"
      ],
      [
        "knowledge",
        "completed",
        5,
        5,
        null,
        "development"
      ]
    ],
    "duplicate_groups": 0
  },
  "after_restart": {
    "participants": 1,
    "server_runs": 1,
    "events": 2,
    "event_rows": [
      [
        "knowledge",
        "started",
        null,
        null,
        null,
        "development"
      ],
      [
        "knowledge",
        "completed",
        5,
        5,
        null,
        "development"
      ]
    ],
    "duplicate_groups": 0
  }
}
```

## 重启时间线

```text
2026-12-07T02:33:30 stopped
2026-12-07T02:33:31 restarted
重启耗时：1560.0 ms
```

## 导出 CSV 样例（脱敏研究标识，仅开发测试数据）

| participant_id | run_id | module | event_type | date_utc | dataset | correct | total | score |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| f783fef4-1add-4676-b704-36f268c6e2df | 55dfde69-5543-46d6-8035-8e0416e080cc | knowledge | started | 2026-12-06 | development |  |  |  |
| f783fef4-1add-4676-b704-36f268c6e2df | 55dfde69-5543-46d6-8035-8e0416e080cc | knowledge | completed | 2026-12-06 | development | 5 | 5 |  |

## 结论

- 知识库原有功能（列表/详情/抽题/交卷/评分）在集成后保持正常；
- 知情同意后知识库答题产生 started/completed 事件并写入 SQLite，未同意/拒绝/撤回均不写入或删除记录；
- 后端进程重启后研究记录、个人档案统计与 CSV 导出完全一致，无重复、无错误关联；
- 训练事件仅由服务端实际业务接口产生，旧写入接口被拒绝；旧客户端仍可普通练习但不形成研究记录。

> 证据 JSON：[`knowledge_data_integration.json`](knowledge_data_integration.json)