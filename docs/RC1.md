# Release Candidate 1（RC1）冻结记录

- RC1 标识：`rc1-midterm-20261207`
- 冻结时间：2026-12-07 02:15（UTC+8）
- 对应代码（冻结 refs，以 Git 远端为准）：
  - RC1 标签：`rc1-midterm-20261207`（指向集成分支冻结提交 `fda81df`）
  - B 组分支：`b-group/backend-deploy` = `58e2420`
  - 集成分支（全功能候选）：`integration/midterm-abc` = `fda81df`
  - 正式 Pages 最小发布候选：`release/pages-api-config-rc1` = `c40f3bc`（PR #7）
  - **main：`c31d21d`（本轮未合并，需负责人授权）**
- 前端版本：
  - 全功能候选：集成分支静态文件（`http://127.0.0.1:5500`，含统一 API 配置、C 组研究客户端/同意 UI、A 组首页与档案）
  - 正式 Pages 最小发布候选：分支 `release/pages-api-config-rc1`（commit `c40f3bc`，PR #7，**未合并**）；只修复四模块 API 连接，不含 C 组研究 UI/A 组新首页
- 后端版本：API `1.0.0`；`APP_ENV=production`；Python 3.10.11（Windows 演示）/ Python 3.14.4（WSL Linux 验证）
- 部署环境：Windows 11 本机 Uvicorn `127.0.0.1:8000` + Cloudflare 快速隧道（临时，非永久部署）
- API 地址：`https://class-accidents-proof-careful.trycloudflare.com`（临时；地址变化需更新 `api-config.js`）
- 静态前端地址：本机 `http://127.0.0.1:5500`；正式 Pages `https://orionfy.github.io/fanzha-ark/`（仍为旧版本，待 PR #7 合并）
- 数据库位置：`runtime/demo/data/research.sqlite3`（演示库，开发数据；非正式研究数据）；备份目录 `runtime/demo/backups/`
- 日志位置：`runtime/demo/logs/backend-8000.log` / `.err.log`

## 1. 验收结果（本轮真实执行）

| 类别 | 结果 | 证据 |
| --- | --- | --- |
| PowerShell 脚本语法（11 个） | 11/11 通过 | 本轮执行记录 |
| Python 脚本语法 | `py_compile` 通过 | 本轮执行记录 |
| 后端全量 pytest | **80/80 passed**（3.44s） | `docs/evidence/rc1/pytest_full.txt` |
| 前端单测（A 3 + C 1） | **4/4** | `docs/evidence/rc1/frontend_unit_*.txt` |
| 知识库×C 组数据链路（含重启恢复） | **28/28** | `docs/evidence/rc1/knowledge_data_integration.md` |
| 第四轮运维脚本回归（启动/停止/检查/重启/端口占用） | 全部通过 | 本轮执行记录（含 8022 端口 PID/进程树验证） |
| 备份/恢复边界（缺失/损坏/运行中拒绝） | 全部按预期失败并保护目标数据 | `docs/evidence/rc1/backup_restore_edge_cases.log` |
| 隔离环境（独立目录 + 全新 venv） | 验收 PASS=10/0/1 退出 0；备份、恢复、停止、重启均通过 | `docs/evidence/rc1/isolation/` |
| Linux（WSL2 Ubuntu）运行 | API/四模块 200；`verify_deployment.sh` **10/10** | `docs/evidence/rc1/linux_wsl_validation.md` |
| 最小发布分支浏览器验证（四模块映射公网 API） | **21/21 PASS** | `docs/evidence/rc1/release_pages_validation.json`、`screenshots/release_*.png` |
| 全功能浏览器验收（集成分支 + 公网 API） | **36/36 PASS**（含同意/研究数据/档案/刷新状态） | `docs/evidence/rc1/joint_ui_public.md` |
| 浏览器：后端重启后数据恢复 | **12/12 PASS** | `docs/evidence/rc1/browser_restart.json` |
| 公网部署验证脚本 | **10/10 PASS**（对当前隧道） | 本轮执行记录 + `deploy/verify_deployment.sh` |

## 2. 演示启动方法（Windows，最快路径）

```powershell
# 1) 启动后端（production，127.0.0.1:8000，演示数据）
powershell -File scripts/start_demo.ps1

# 2) 启动静态前端（仓库根目录另开终端）
python -m http.server 5500 --bind 127.0.0.1

# 3) 浏览器打开
#    本机：http://127.0.0.1:5500/index.html（自动用本机 8000）
#    公网：需隧道（见下）
powershell -File scripts/start_public_tunnel.ps1 -Port 8000
```

- 检查：`scripts/check_demo.ps1`
- 验收：`scripts/run_demo_acceptance.ps1`
- 停止：`scripts/stop_demo.ps1`
- 数据备份/恢复：`scripts/backup_demo.ps1` / `scripts/restore_demo.ps1`

## 3. 故障恢复

1. 后端异常：`check_demo.ps1` 退出码 2 → `start_demo.ps1` 重启；看 `runtime/demo/logs/backend-8000.err.log`；
2. 端口被占用：脚本报错不误杀；换端口或人工处理；
3. 数据损坏：`stop_demo.ps1` → `restore_demo.ps1 -BackupPath <最近备份>`（自动 pre-restore 备份 + 完整性校验）；
4. 隧道失效（DNS 不存在/HTTP 530）：`scripts/start_public_tunnel.ps1 -Port 8000` 重建 → 新地址写入 `api-config.js` → 重新推送前端；
5. 正式 Pages 旧版问题：合并 PR #7（需授权）后按“合并后复验”执行。

## 4. 已知限制与未完成项

1. **公网仍为 Cloudflare 临时隧道**，不是永久部署；永久部署唯一阻塞条件 = 缺少可登录且带持久磁盘的服务器/平台账号（见 `deploy/README.md` §6）；Docker/systemd/nginx 适配已完成但本机无 Docker/Linux 服务器，未构建/未 systemctl 验证；
2. **正式 GitHub Pages 仍为旧版**（`api-config.js` 404、`theater-module/js/api.js` 硬编码回环），最小修复 PR #7 已提交验证（21/21），**未合并**（需负责人授权）；
3. 最小发布 PR #7 不含 C 组研究客户端/同意 UI 与 A 组新首页，合并后正式 Pages 暂不展示研究数据面板（需 C 组确认后另发 PR）；
4. 未在第二台 Windows 机器或真实云服务器复现（WSL Linux 验证不等同跨机器）；
5. 游戏会话仍为内存态；正式研究采集未启用；`ARK_RESEARCH_EXPORT_TOKEN` 未配置（导出 503 属预期）；
6. A/C 组书面验收确认尚未取得（见 `docs/JOINT_ACCEPTANCE.md` 待确认清单）。

## 5. RC1 冻结结论

- **可冻结为“技术演示候选版本 RC1”**：集成分支全功能候选在本机 + 公网隧道环境通过了完整回归、隔离环境复现、Linux 运行验证、真实浏览器全流程与重启恢复；
- **不可标记为“正式发布/永久上线”**：正式 Pages 未合并修复、无永久部署环境、跨组确认未完成；
- 冻结动作：在集成分支打标签 `rc1-midterm-20261207`（见 Git 标签），B 分支保留全部交付代码与证据；
- 解冻条件（任一）：隧道地址变化/合并 main/更换部署环境/修改业务代码后，需重新执行 `scripts/run_demo_acceptance.ps1` 与浏览器验收并更新本记录。
