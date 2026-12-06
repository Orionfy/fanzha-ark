# P4 故障注入与恢复记录（隔离实例）

- 时间：2026-12-07T02:35:57+08:00
- 实例：`http://127.0.0.1:8052`；数据库：`C:\Users\12839\Desktop\dachuang\fanzha-ark\runtime\round6\fault-data\research.sqlite3`（独立测试库，不影响公网演示数据）
- 结果：**10 PASS / 0 FAIL**

| 故障 | 注入方式 | 预期 | 实际 | 恢复 |
| --- | --- | --- | --- | --- |
| 初始启动 | start_demo.ps1 启动隔离实例 | 健康检查 200 | health_ok=True | 是 |
| 后端异常退出 | 强制结束当前监听进程 PID=23008 | 健康检查变不可用；重启后恢复且无重复监听 | killed=23008 down=True stale_pid_file=True restarted=True listeners=1 uvicorn_processes=2（venv 启动器+监听进程=2 属正常） | 是 |
| SQLite 不可用 | 将研究数据库替换为同名目录 | liveness 仍 200；readiness 503 degraded；研究接口 503 + Retry-After；恢复文件后就绪恢复 | liveness=200 readiness=503({"status":"degraded","service":"fanzha-ark-api","version":"1.0.0","env":"product) research_profile=503 retry_after=5 recovered=200 | 是 |
| 数据库写锁 | 独立连接 BEGIN IMMEDIATE 持有写锁，期间提交研究写入 | 写入在超时后返回 503 + Retry-After（而非 500）；释放后恢复 200 | locked_status=503 retry_after=5 elapsed=5.56s after_release=200 body={"detail": "研究数据服务暂时不可用，请稍后重试", "request_id": "f7590e83-922c-411b-b187-e6892468816b"} | 是 |
| 端口占用 | 独立 socket 占用 8053 后执行启动脚本 | 启动退出码 2 且提示占用，不误杀占用进程 | exit=2 listeners_after=1 | 是 |
| 错误配置 | 启动前设置 RATE_LIMIT_PER_MINUTE=not-a-number | 进程拒绝启动并输出明确配置错误 | exit=1 stderr=anzha-ark\theater-module\anti-fraud-game\config.py", line 92, in <module>
    RATE_LIMIT_PER_MINUTE: Final[int] = _int("RATE_LIMIT_PER_MINUTE", 600, minimum=1)
  File "C:\Users\12839\Desktop\dachuang\ | 是 |
| 备份文件损坏 | 构造内容非 SQLite 的备份目录后执行恢复 | 恢复被拒绝（非零退出），原数据库不被覆盖 | exit=1 db_unchanged=True | 是 |
| 恢复失败保护 | 分别执行：备份不存在恢复；后端运行中恢复 | 两次均非零退出且后端健康不受影响 | missing_exit=2 running_exit=2 health=200 | 是 |
| 网络连接中断 | 5 个客户端持续请求时强制结束监听进程（PID=42136） | 客户端得到明确连接错误（非 429）；重启后恢复；数据库完整性正常；无重复监听 | success=140 network_errors=['ConnectError', 'ConnectError', 'ConnectError', 'ConnectError', 'ConnectError'] http_errors=[] recovered=True integrity=ok uvicorn_processes=2（2 属正常） | 是 |
| 收尾清理 | 停止故障注入实例 | 端口释放、进程清理 | down=True listeners=0 | 是 |