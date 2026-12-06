# RC1 完整回归与验证记录（2026-12-07）

本轮（第五轮）真实执行的完整回归结果。所有测试均在当前工作区代码上执行，未修改/删除任何测试用例。

## 1. 静态检查

| 检查 | 命令 | 结果 |
| --- | --- | --- |
| PowerShell 语法（11 个 .ps1） | PowerShell Parser::ParseFile 遍历 scripts/*.ps1 | 11/11 通过，0 解析错误 |
| Python 语法 | `python -m py_compile scripts/demo_db_tool.py scripts/verify_public.py scripts/e2e_full_flow.py scripts/joint_ui_check.py scripts/knowledge_data_integration_check.py scripts/stability_check.py scripts/verify_pages_live.py` | 退出码 0 |
| Shell 语法 | Git Bash `bash -n deploy/verify_deployment.sh`、`deploy/start_server.sh` | 均通过 |
| YAML 语法 | PyYAML 解析 `deploy/docker-compose.yml`、`deploy/render.yaml` | 均通过 |

## 2. 后端/数据/前端测试

| 测试 | 结果 | 证据 |
| --- | --- | --- |
| 后端全量 pytest（第三轮 80 项复现） | **80 passed, 2 warnings in 3.44s** | `pytest_full.txt` |
| 前端 A 组单测 | 3 pass / 0 fail | `frontend_unit_ark.txt` |
| 前端 C 组单测 | 1 pass / 0 fail | `frontend_unit_research.txt` |
| 知识库 × C 组数据链路（28 项，含真实重启恢复） | **28/28** | `knowledge_data_integration.md/json` |

## 3. 第四轮运维脚本回归（真实执行）

| 项目 | 结果 |
| --- | --- |
| 端口 8022 启动（独立数据目录） | 成功；PID 记录 `pid=42708`，实际监听 `listenerPid=5344`，父进程关系与端口 owner 一致 |
| 重复启动保护 | 提示已在运行、退出 0、未产生重复进程 |
| stop 进程树 | 停止 8022 后监听为 0；同时 8000 演示实例不受影响（健康 200） |
| check 运行/停止状态 | 运行退出 0；停止后退出 2（明确“后端未运行”） |
| 端口被其他程序占用（8021） | 启动退出 2、提示占用 PID；占用进程前后存活（未误杀） |
| 备份/恢复边界 | 见 `backup_restore_edge_cases.log`：缺失库/缺失备份/损坏备份/运行中恢复 均按预期失败且目标数据未被破坏 |
| 正常恢复顺序 | 停止 → 自动 pre-restore 备份 → 校验 → 恢复 → 完整性/行数复查，退出 0，行数与清单一致 |
| 失败报告能力 | check/acceptance 对未运行端口退出 2；e2e_full_flow 对未运行端口退出 3 |

## 4. 隔离环境（独立目录 + 全新 venv）

- 位置：`C:\Users\12839\Desktop\dachuang\rc1-isolated\fanzha-ark`（不含 .git/.venv/runtime，从 requirements-dev.txt 全新安装）；
- 结果：check 运行 0 / 停止 2；统一验收 PASS=10 FAIL=0 SKIP=1（退出 0）；在线备份成功；停止后恢复成功（integrity ok，行数与清单一致）；恢复后重新启动健康 200；
- 证据：`isolation/setup.log`、`pip-freeze.txt`、`acceptance-*`、`backup.log`、`restore.log`、`check.json`。

## 5. Linux（WSL2 Ubuntu）运行验证

- Python 3.14.4 全新 venv 安装 requirements → 启动 uvicorn（127.0.0.1:8040）→ 健康/四模块/研究接口 200；
- `deploy/verify_deployment.sh` 对 Linux 实例 **PASS=10 FAIL=0**；
- 证据：`linux_wsl_validation.md`。

## 6. 发布候选浏览器验收

| 测试 | 结果 | 证据 |
| --- | --- | --- |
| 最小发布分支（PR #7，仅统一 API 配置）真实浏览器 | **21/21 PASS**：四模块请求全部指向公网地址、无回环、零 JS 错误、知识库完整答题、首页档案、500 错误处理 | `release_pages_validation.json`、`screenshots/release_*.png` |
| 全功能候选（集成分支前端 + 公网 API）浏览器全流程 | **36/36 PASS**：四模块、统一配置、同意、研究记录、档案、刷新后 UUID/同意保持、首页档案 | `joint_ui_public.md/json` |
| 后端重启后浏览器数据恢复 | **12/12 PASS**：停止后端→健康不可用→重启→刷新，UUID/同意/档案 completed=1 全部保持 | `browser_restart.json`、`screenshots/restart_*.png` |

## 7. 正式 Pages 现状（截止 2026-12-07 02:10）

- `https://orionfy.github.io/fanzha-ark/` 仍由 `main c31d21d` 构建；
- `api-config.js` 不存在（HTTP 404）；
- `theater-module/js/api.js` 仍硬编码 `const BASE_URL = 'http://127.0.0.1:8000';`；
- 证据：`pages_live_state.json`；
- 修复候选：PR #7（`release/pages-api-config-rc1`，commit `c40f3bc`），**未合并，等待负责人授权**。
