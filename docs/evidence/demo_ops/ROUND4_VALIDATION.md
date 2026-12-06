# 第四轮演示运维脚本实测记录

- 测试时间：2026-12-07 01:28–01:48（UTC+8）
- 代码基线：`integration/midterm-abc` @ `39f3a5e`（运行时代码）；本轮新增脚本见提交记录
- 环境：Windows 11、Windows PowerShell 5.1、Python 3.10.11、FastAPI 0.162.5 / Uvicorn 0.54.0 / Pydantic 2.14.4
- 说明：本轮同时存在两个演示实例用于隔离测试（8020 测试端口；8000 默认端口）；测试结束已迁移为 **8000 默认实例由新脚本管理**。

## 1. 验收标准逐项结果

| # | 验收项 | 实际执行 | 结果 |
| --- | --- | --- | --- |
| 1 | 服务未运行时启动 | 8020 首次启动（`start_demo.ps1 -Port 8020 -DataDir runtime\demo-test\data`），健康检查 200 | ✅ 通过 |
| 2 | 重复启动不产生重复进程 | 再次执行同一启动命令：提示“已在运行（PID=...）”，退出 0；端口监听进程不变 | ✅ 通过 |
| 3 | 检查脚本正确识别状态 | 运行中 `check_demo -Port 8020` 退出 0；停止后退出 2（后端未运行） | ✅ 通过 |
| 4 | 停止只停自己启动的进程 | `stop_demo -Port 8020` 退出 0；8020 无监听；同一时刻 8000/8001 其他服务不受影响 | ✅ 通过 |
| 5 | 停止后重新启动恢复 | 8000 默认实例：stop（退出 0）→ check（退出 2）→ start → `/api/health` 200（uptime 6s） | ✅ 通过 |
| 6 | 端口被占用时报错且不误杀 | 用独立 Python 进程占用 8021；`start_demo -Port 8021` 退出 2，提示占用 PID；占用进程前后均存活 | ✅ 通过 |
| 7 | 备份/恢复一致性 | 见 §2，恢复后档案与行数回到备份时状态，pre-restore 备份自动生成 | ✅ 通过 |
| 8 | 统一验收执行已有自动化测试 | `run_demo_acceptance.ps1`（8000）：PASS=10、FAIL=0、SKIP=1（公网未提供）、退出 0；其中 pytest `tests/test_research.py` 4 passed | ✅ 通过 |
| 9 | 失败可定位到具体步骤 | 后端未运行时验收退出 2 并保存报告；端口占用/备份缺失/恢复前未停止均有明确错误与日志路径 | ✅ 通过 |
| 10 | 新 Windows 环境启动与验收 | **无第二台 Windows 机器，未执行** | ⚠️ 未验证 |

## 2. 备份/恢复实测细节

1. 端口 8020 演示实例创建 1 条知识库研究记录（UUID `11111111-...`，completed=1）；
2. 运行中执行 `backup_demo.ps1 -Label before-second`：在线备份成功，`integrity=ok`，`events=6, participants=3, server_runs=3`（含历史种子数据），生成 manifest；
3. 追加第 2 条记录（completed=2，events=8）；
4. `stop_demo` 停止后端；
5. `restore_demo.ps1 -BackupPath <before-second>`：自动创建 pre-restore 备份（events=8），校验备份后恢复，恢复后为 `events=6`；
6. 重新启动后端，通过 HTTP 查询档案：`training_count=1, knowledge.completed=1`，与备份时一致；
7. 恢复前后 `PRAGMA integrity_check=ok`，无重复/错误关联。

证据：`backup_manifest_example.json`（备份清单样例）、`acceptance_default.json`、`check_demo_default.json`。

## 3. 统一验收输出摘要（默认 8000）

```text
[ENV] Python 环境与依赖 PASS
[LOCAL] 后端健康检查 PASS（status=ok env=production version=1.0.0）
[LOCAL] 四模块 API PASS（剧场 9 / 实战营 5 / 海龟汤 6 / 知识库 10）
[LOCAL] 知识库抽题→交卷→判分 PASS
[LOCAL] 知情同意→答题→研究记录→档案 PASS
[LOCAL] 研究数据库完整性 PASS（integrity=ok）
[INTEGRATION] tests/test_research.py PASS（4 passed）
[PUBLIC] SKIP（未提供 -PublicUrl）
结果：PASS=10 FAIL=0 SKIP=1，退出码 0
```

报告文件：`acceptance_default.md` / `.json` / `.log`、`check_demo_default.json`。

## 4. 已知限制与本轮未做事项

- 未在第二台机器验证（无设备）；
- 未引入 Docker；
- 公网快速隧道在 2026-12-07 01:46 检测时 DNS 已失效（属于隧道独立问题，不影响本机后端与验收；演示前需用 `start_public_tunnel.ps1` 重建并更新 `api-config.js`）；
- 游戏会话仍为内存态；正式研究采集未启用；未修改 A/C 组代码与数据协议。
