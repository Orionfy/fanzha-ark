# 后端部署方案（B组）

本项目后端是纯 Python FastAPI 应用，**不依赖数据库、不依赖外部服务**，可直接运行在任何支持
Python 3.10+ 的平台上。部署必须满足：HTTPS、可访问 `/api/health`、环境变量覆盖 CORS。

## 1. 当前已实际部署：本机 Uvicorn + Cloudflare 快速隧道

这是本次 B 组任务真实落地的公网访问方式（无需账号、无需付费）：

```powershell
# 1) 启动后端（0.0.0.0:8000）
pwsh -File scripts/start_backend.ps1 -AppEnv production -TrustProxyHeaders

# 2) 另开终端启动公网 HTTPS 隧道，输出 https://xxx.trycloudflare.com
pwsh -File scripts/start_public_tunnel.ps1
```

得到公网地址后，把地址写入 `api-config.js` 的 `DEPLOYED_API_BASE`（或页面 URL 加 `?api=...` 临时验证）。

- 优点：真实公网 HTTPS、零成本、可立即演示；
- 缺点：**地址随隧道进程重启而改变**，且要求运行后端的机器保持开机联网；
- 适用：中期检查、课堂演示、阶段性验收。

## 2. 永久部署（推荐正式上线时使用）：Render / Fly.io / 云服务器

仓库已提供开箱即用的部署配置，任选其一（均需人工提供平台账号）：

| 方案 | 配置文件 | 人工操作 | 说明 |
| --- | --- | --- | --- |
| Render（推荐，免运维） | `deploy/render.yaml` | 注册 Render → Blueprint 选择仓库 | 免费实例会休眠，演示前访问 `/api/health` 预热 |
| Docker（任意云主机） | `deploy/Dockerfile` | 提供云服务器 + 域名 | `docker build -f deploy/Dockerfile -t fanzha-ark-api .` |
| Railway / Heroku 类 | `theater-module/anti-fraud-game/Procfile` | 注册平台并绑定仓库 | 平台自动识别 `$PORT` |

部署后必须检查：

1. `https://<域名>/api/health` 返回 `{"status":"ok"}`；
2. `CORS_ORIGINS` 包含 `https://orionfy.github.io`（或自定义前端域名）；
3. 生产环境设置 `APP_ENV=production`（自动关闭 `/docs`、`/redoc`、`/api/games`）；
4. 反代/平台上设置 `TRUST_PROXY_HEADERS=1`，限流才能按真实客户端 IP 区分；
5. 平台若支持健康检查，路径填 `/api/health`。

## 3. 环境变量

完整清单见 `theater-module/anti-fraud-game/.env.example`，最关键的几项：

| 变量 | 默认 | 说明 |
| --- | --- | --- |
| `APP_ENV` | `development` | `production` 关闭调试接口与 API 文档 |
| `CORS_ORIGINS` | GitHub Pages + 本机端口 | 逗号分隔；自定义前端域名必须加入 |
| `SESSION_TTL_SECONDS` | `1800` | 内存会话闲置回收阈值 |
| `MAX_SESSIONS` | `2000` | 单进程内存会话总量上限 |
| `RATE_LIMIT_PER_MINUTE` | `600` | 每 IP 每分钟普通请求上限 |
| `RATE_LIMIT_START_PER_MINUTE` | `30` | 每 IP 每分钟创建会话上限 |
| `MAX_REQUEST_BYTES` | `65536` | 请求体大小上限 |
| `TRUST_PROXY_HEADERS` | `0` | 反代后设为 1，按真实客户端 IP 限流 |

## 4. 前端接入

前端唯一的后端地址配置在仓库根目录 `api-config.js`：

- 本机打开页面 → 自动使用 `http://127.0.0.1:8000`；
- GitHub Pages / 公网访问 → 自动使用 `DEPLOYED_API_BASE`；
- 临时切换（不改代码）：页面 URL 加 `?api=https://新地址`，或控制台执行
  `ARK_API_CONFIG.setBaseUrl('https://新地址')` 后刷新。

## 5. 启动 / 重启 / 故障恢复

```powershell
# 启动
pwsh -File scripts/start_backend.ps1
# 重启：先停掉占用 8000 端口的进程，再启动
Get-NetTCPConnection -LocalPort 8000 -State Listen | ForEach-Object { Stop-Process -Id $_.OwningProcess -Force }
pwsh -File scripts/start_backend.ps1
```

- 后端重启只会丢失内存中的对局会话（前端会收到 404 并提示重新开始），无持久化数据损失；
- 隧道进程独立于后端：后端重启期间公网地址仍存在，恢复后 `/api/health` 自动恢复 200；
- 隧道重启会导致公网地址变化，需同步更新 `api-config.js`。

## 6. RC1 稳定部署实际状态（2026-12-07）

**当前真实状态：仍为本机 Uvicorn（127.0.0.1:8000）+ Cloudflare 快速隧道，属临时演示部署，不是永久部署。**
当前隧道地址：`https://class-accidents-proof-careful.trycloudflare.com`（2026-12-07 重建；随时可能被回收/变化）。

本轮已完成的可执行部署适配（均已提交仓库）：

| 文件 | 用途 | 本地验证情况 |
| --- | --- | --- |
| `deploy/env.production.example` | 生产环境变量模板（无真实密钥；SQLite 持久路径、CORS、导出令牌留空） | 已用于 Linux/Windows 启动验证 |
| `deploy/Dockerfile` | 容器镜像：非 root、`/data` 持久卷、健康检查、`ARK_RESEARCH_DB=/data/research.sqlite3` | 本机无 Docker，**未构建验证**（YAML/文件路径已检查） |
| `deploy/docker-compose.yml` | 单机编排 + 命名卷 `fanzha-data:/data` | YAML 解析通过；**未运行验证**（无 Docker） |
| `deploy/systemd/fanzha-ark.service` | Linux 服务器 systemd 服务（自动重启、最小权限） | 语法人工检查；**无 Linux 服务器，未 systemctl 验证** |
| `deploy/nginx/fanzha-ark.conf` | HTTPS 反代示例（TLS 终止、健康检查免日志） | 配置人工检查；**无 nginx 服务器，未 `nginx -t` 验证** |
| `deploy/start_server.sh` | 无 systemd 时的 Linux 启动脚本（只监听 127.0.0.1） | Git Bash `bash -n` 通过；**未在真实服务器启动** |
| `deploy/verify_deployment.sh` | 部署后验证：健康/四模块/生产模式/CORS/研究接口 | **已实测 10/10 通过**（对当前公网隧道、WSL Linux 内运行） |

**Linux 运行验证（关键）：** 在 WSL2 Ubuntu（Python 3.14.4）+ 全新 venv 中从 `requirements.txt` 安装并运行后端，
`/api/health` 与四模块接口 200，`deploy/verify_deployment.sh` 10/10 通过 → 后端不依赖 Windows/开发机环境。
（WSL 与 Windows 同属一台物理机，**不等于**独立服务器或跨机器验证。）

**唯一阻塞条件：缺少一台可登录且带持久磁盘的服务器/平台账号。**
- 学校服务器：需要提供 SSH/域名/管理员权限与可写持久目录（`/var/lib/fanzha-ark`）；
- 云服务器：需要负责人授权与费用（按量/包年），并配置域名与证书（或平台提供 HTTPS）；
- Render：蓝图已备，但免费实例无持久磁盘且会休眠，正式研究数据需付费磁盘；
- 在本条件满足前，Cloudflare 快速隧道仅用于中期演示，**不得描述为永久部署**。

**拿到服务器后的部署验证流程（逐步）：**
1. 仓库部署到 `/opt/fanzha-ark`，创建 venv 并安装 requirements；
2. 复制 `env.production.example` → `/etc/fanzha-ark/env`（改 CORS 为正式前端域名、设置持久化路径）；
3. 安装 systemd 服务并启动（或 `deploy/start_server.sh` 临时方式）；
4. nginx 终止 TLS 反代 127.0.0.1:8000；
5. 运行 `./deploy/verify_deployment.sh https://<正式域名> https://orionfy.github.io`，必须 PASS=10；
6. 将正式地址写入 `api-config.js` 的 `DEPLOYED_API_BASE`，重新发布前端并做浏览器验收；
7. 配置 SQLite 定时备份（`sqlite3 .backup` 或 `scripts/demo_db_tool.py backup`）与监控。

**安全边界：** 不提交真实令牌/证书；`ARK_RESEARCH_EXPORT_TOKEN` 留空则导出默认 503；`TRUST_PROXY_HEADERS=1`；
生产关闭 `/docs`、`/redoc`、`/api/games`；研究数据目录仅服务账号可写；正式采集需 C 组与负责人合规确认。
