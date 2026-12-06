# 公网服务故障恢复演练记录（任务一）

- 生成时间：2026-12-06T14:09:29+08:00
- 演练目标：验证临时隧道架构下「后端异常退出 → 公网不可用 → 重启恢复 → 前端重连」的真实流程与耗时。
- 被测环境：集成分支代码（B 组后端 + C 组研究数据模块）以 production 模式运行于 127.0.0.1:8000，Cloudflare 快速隧道提供公网 HTTPS。

## 1. 演练前状态

- 公网地址：<https://searches-alleged-stay-zshops.trycloudflare.com>
- 公网健康检查：HTTP 200，`{"status": "ok", "service": "fanzha-ark-api", "version": "1.0.0", "env": "production", "uptime_seconds": 7346, "sessions": {"theater": 0, "battle": 0, "soup": 0}}`
- 本地健康检查：HTTP 200，uptime=7347s
- 采集时间：2026-12-06T14:07:33+08:00

## 2. 后端异常停止 → 公网不可用（真实探测）

- 停止时间：2026-12-06T14:07:48+08:00
- 探测：{"t": 1.04, "status": 502, "body": "<!DOCTYPE html>\n<!--[if lt IE 7]> <html class=\"no-js ie6 oldie\" lang=\"en-US\"> <![endif]-->\n<!--[if IE 7]>    <html class"}
- 判定：公网 `/api/health` 在约 1 秒内返回 Cloudflare **502**（源站不可达），同时本机 8000 端口无监听；
- 运维判断方法：① `GET /api/health` 返回 502/超时；② 本机 8000 端口无监听；③ 后端进程不存在；④ `runtime/public_url.txt` 地址本身仍可解析（说明隧道在、源站挂）。

## 3. 重启后端 → 公网恢复（真实耗时）

- 重启请求时间：2026-12-06T14:07:56+08:00
- 本机 `/api/health` 恢复：约 0.09 秒
- 公网 `/api/health` 恢复：约 0.89 秒（隧道无需重建）
- 恢复后公网健康检查：`{"status": "ok", "service": "fanzha-ark-api", "version": "1.0.0", "env": "production", "uptime_seconds": 2, "sessions": {"theater": 0, "battle": 0, "soup": 0}}`

## 4. 恢复后接口复验（公网）

| 接口 | 状态码 | 结果 | 是否符合预期 |
| --- | --- | --- | --- |
| `/api/scenarios` | 200 | 9 | ✅ |
| `/api/battle/scenarios` | 200 | 5 | ✅ |
| `/api/soup/puzzles` | 200 | 6 | ✅ |
| `/api/knowledge/topics` | 200 | 10 | ✅ |
| `/api/research/notice` | 200 | midterm-v1 | ✅ |

- CORS 复验：`Access-Control-Allow-Origin = https://orionfy.github.io`
- 生产模式收敛复验：`/docs` 返回 404（应为 404）
- 复验时间：2026-12-06T14:08:07+08:00

## 5. 隧道失效后的重建演练（不影响现有公网服务）

- 演练时间：2026-12-06T14:09:06+08:00
- 方法：执行 `scripts/start_public_tunnel.ps1` 启动**第二条**临时隧道（不停止现有隧道），验证新地址可用后停止演练隧道并恢复原地址记录。
- 新隧道地址：<https://biodiversity-anime-commerce-unwrap.trycloudflare.com>
- 新隧道健康检查：HTTP 200，`{"status": "ok", "service": "fanzha-ark-api", "version": "1.0.0", "env": "production", "uptime_seconds": 73, "sessions": {"theater": 0, "battle": 0, "soup": 0}}`
- 原隧道同时健康：HTTP 200（演练未中断现有公网服务）
- 清理：停止演练隧道进程，`runtime/public_url.txt` 恢复为当前生产地址，原隧道复验 200。

## 6. 恢复后前端重新连接验证

- 使用真实浏览器（Playwright + Chrome）在本地静态服务加载集成分支前端，并将 API 指向**恢复后的公网地址**：
  - 四模块统一 API 配置生效（`ARK_API_CONFIG.baseUrl` / `ArkApiBase` / `ARK_API_BASE_URL` 三别名一致且为公网地址）；
  - 四模块页面列表数据正常（剧场 9 / 实战营 5 / 海龟汤 6 / 知识库 10）；
  - 知识库完整自测 + 研究数据知情同意 + 结果写入 + 档案读取全部通过；
- 结果：**31/31 项通过**，报告见 [`public_reconnect_check.md`](public_reconnect_check.md)。

## 7. 结论与局限

- 后端进程重启后，公网隧道无需重建，约 1 秒内自动恢复；前端重新加载即可正常连接（无缓存/地址变更问题）。
- 若**隧道本身退出**，公网域名会失效（Cloudflare 侧不可解析/502），必须重新执行隧道脚本生成新地址，并同步更新 `api-config.js` 的 `DEPLOYED_API_BASE` 后重新发布前端；新地址生效前旧地址不可用。
- 临时隧道方案依赖运行后端的机器保持开机联网，地址随进程重启变化，仅适用于中期检查/演示；永久部署（Render/Docker，需平台账号）方案见 [B_GROUP_DEPLOYMENT.md](../B_GROUP_DEPLOYMENT.md) 第 8 节。

> 原始探测数据：`runtime/recovery_pre.json`、`runtime/recovery_down.json`、`runtime/recovery_post.json`、`runtime/tunnel_drill.json`（本地运行产物，不入库；本文件为核心结论归档）。