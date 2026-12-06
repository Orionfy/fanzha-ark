# 演示环境运行与运维说明（Windows）

本文档对应第四轮“独立运行与自动恢复工程”：把原依赖人工记忆的启动方式，整理为可复现的一键脚本。
只新增运行/运维脚本，**不修改任何业务代码、A 组前端、C 组数据协议与知识库规则**。

## 0. 最短使用路径

```powershell
# 一次性准备（如已执行过可跳过）
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/setup_backend.ps1

# 启动（默认 127.0.0.1:8000，production 模式，演示数据库）
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/start_demo.ps1

# 检查
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/check_demo.ps1

# 自动验收（可选公网地址：-PublicUrl https://...）
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/run_demo_acceptance.ps1

# 停止
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/stop_demo.ps1
```

## 1. 环境要求

| 项目 | 要求 |
| --- | --- |
| 操作系统 | Windows 10/11（脚本为 Windows PowerShell 5.1 编写并实测） |
| Python | 3.9+（实测 3.10.11）；虚拟环境位于 `theater-module/anti-fraud-game/.venv` |
| 依赖 | FastAPI / Uvicorn / Pydantic / httpx / pytest（由 `requirements*.txt` 安装） |
| 端口 | 默认后端 8000；前端静态演示 5500；端口可配置 |

## 2. 目录与运行产物（均在 `runtime/`，已 gitignore）

| 路径 | 内容 |
| --- | --- |
| `runtime/demo/data/research.sqlite3` | 演示用 C 组研究数据库（首次启动可从历史演示库种子复制） |
| `runtime/demo/logs/backend-<port>.log` / `.err.log` | 后端标准输出/错误日志 |
| `runtime/demo/pids/backend-<port>.json` | 本脚本启动的进程记录（PID、监听 PID、数据路径、版本、启动时间） |
| `runtime/demo/backups/<时间>-<标签>/` | 数据库备份 + `manifest.json`（版本/SHA256/完整性/行数） |
| `runtime/demo/acceptance/` | 统一验收的 JSON/Markdown/日志报告 |
| `runtime/demo/env.psd1`（可选） | 本地配置覆盖；模板见 `config/demo.env.example.psd1` |

数据与日志不进入 Git；备份/验收报告可作为交接材料复制到 `docs/evidence/`。

## 3. 启动：`start_demo.ps1`

```powershell
powershell -File scripts/start_demo.ps1 [-Port 8000] [-DataDir runtime\demo\test-data] [-AppEnv production] [-Reload]
```

执行步骤与保护：

1. 检查虚拟环境、Python 版本与关键依赖（不满足直接报错并给出修复命令）；
2. 检查端口：若被**其他程序**占用，明确报错并退出（**绝不结束非本脚本进程**）；若已是本演示后端，提示“已在运行”并退出 0（不产生重复进程）；
3. 初始化数据目录（不覆盖已有数据）；
4. 以 `production` 环境启动 `uvicorn api:app --host 127.0.0.1 --port <port> --proxy-headers`；
5. 写入 PID/监听 PID/日志/数据路径记录；
6. 轮询 `/api/health`（默认最多 45s）：成功打印状态；失败则输出日志尾部、清理本次进程并退出非零。

退出码：0=启动成功或已在运行；1=启动失败（含健康检查超时）；2=端口被其他程序占用；3=环境/配置错误。

## 4. 检查：`check_demo.ps1`

```powershell
powershell -File scripts/check_demo.ps1 [-Port 8000] [-AsJson] [-CheckPublic]
```

输出：Python 环境、后端进程/PID 匹配、端口监听、健康检查、运行版本（Git 提交 + API 版本 + APP_ENV）、数据目录与 SQLite 完整性/表行数、日志路径、四模块接口结果、C 组研究接口状态、**独立**的公网隧道状态。
退出码：0=全部正常；1=后端在运行但部分模块/数据失败；2=后端未运行；3=环境/配置错误。`-AsJson` 便于自动化记录。

## 5. 停止：`stop_demo.ps1`

```powershell
powershell -File scripts/stop_demo.ps1 [-Port 8000]
```

安全规则：

- 只处理 `start_demo.ps1` 的 PID 记录，并校验进程命令行包含 `uvicorn`、`api:app` 与对应端口；
- 不结束其他 Python 程序；端口被未知进程占用时拒绝处理（退出 2）；
- 先尝试温和关闭，Windows 控制台程序忽略时再结束本次演示进程树；清理 PID 文件；
- **保留数据库与日志**；退出 0 表示已停止或本就不存在。

## 6. 备份：`backup_demo.ps1`

```powershell
powershell -File scripts/backup_demo.ps1 [-Port 8000] [-Label handover] [-Keep 10] [-DbPath <db>]
```

- 使用 SQLite 官方在线备份 API，**服务运行中也能得到一致快照**（不直接复制写入中的文件）；
- 生成 `research.sqlite3` + `manifest.json`（Git 提交、源/备份路径、大小、SHA256、integrity、表行数、环境、备份方式）；
- 默认保留最近 10 份；不涉及导出令牌/密钥；不改变 C 组数据结构与语义。

## 7. 恢复：`restore_demo.ps1`

```powershell
powershell -File scripts/stop_demo.ps1
powershell -File scripts/restore_demo.ps1 -BackupPath runtime\demo\backups\<备份目录>
powershell -File scripts/start_demo.ps1
```

流程：要求后端已停止 → **自动备份当前数据（pre-restore）** → 校验备份 integrity → 恢复 → 再次校验 integrity 与表行数。恢复目标优先使用备份清单中记录的源数据库路径，保证回到原环境。

## 8. 统一自动验收：`run_demo_acceptance.ps1`

```powershell
powershell -File scripts/run_demo_acceptance.ps1 [-Port 8000] [-PublicUrl https://...] [-SkipIntegrationTests]
```

检查项与标记：

| 标记 | 检查内容 |
| --- | --- |
| LOCAL | Python 环境、后端健康、四模块 API（9/5/6/10）、知识库抽题→交卷→判分、C 组知情同意→答题→研究记录→档案、SQLite 完整性 |
| INTEGRATION | 已有自动化测试（`tests/test_research.py`，进程内 pytest） |
| PUBLIC | 仅当显式传入 `-PublicUrl` 时检查公网健康与四模块（发布后单独验收，不能与本地混用） |

输出：逐项 PASS/FAIL/SKIP 与原因、JSON/Markdown/完整日志，退出码 0（无失败）或非 0（失败定位到具体检查项）。报告默认在 `runtime/demo/acceptance/`。

## 9. 公网隧道（独立进程，不属于 start_demo 管理）

```powershell
powershell -File scripts/start_public_tunnel.ps1 -Port 8000
```

- 隧道进程与后端进程分别管理；隧道失效时 **check_demo 仍判定后端健康**，不会误报后端故障；
- 快速隧道地址会过期/变化：地址 DNS 不存在或 HTTP 530 表示**隧道失效**（不是后端挂了）；重建后将新地址写入根目录 `api-config.js` 的 `DEPLOYED_API_BASE`；
- 临时隧道仅用于中期演示，不是永久生产部署；永久部署需平台账号（见 `deploy/README.md`）。

## 10. 常见问题

| 现象 | 原因 | 处理 |
| --- | --- | --- |
| 启动报“端口被其他程序占用” | 8000 被其他程序使用 | 换端口（`-Port 8020`）或自行确认后关闭占用者；脚本不会强杀 |
| 启动报健康检查超时 | 依赖缺失/代码异常/端口不可用 | 查看 `runtime/demo/logs/backend-<port>.err.log` 尾部 |
| check 退出 2 | 后端未运行 | `start_demo.ps1` |
| check 退出 1 | 四模块或数据库异常 | 按输出中的 FAIL 项与日志定位 |
| 恢复被拒绝 | 后端仍在运行 | 先 `stop_demo.ps1` |
| 公网打不开但本机 health 正常 | 隧道失效 | 重建隧道并更新 `api-config.js` |

## 11. 未验证与边界

- **未在第二台 Windows 机器验证**（无第二台机器）；本轮只在本机实测，新环境需按第 0 节执行并反馈；
- 未引入 Docker（Windows 演示环境无需；避免为容器化改造项目）；
- 不启用正式研究采集（`formal`），演示数据为开发/合成数据；
- 游戏会话仍为内存态（原有设计），重启后未结束对局丢失，不影响持久化研究数据；
- 不修改 A 组前端、C 组数据协议、知识库业务规则。
