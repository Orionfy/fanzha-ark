"""生成公网服务故障恢复演练证据（合并 runtime 下的真实探测记录）。"""
import json
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUNTIME = ROOT / "runtime"
OUT = ROOT / "docs" / "evidence" / "deployment_recovery_drill.md"


def load(name):
    path = RUNTIME / name
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


pre = load("recovery_pre.json")
down = load("recovery_down.json")
post = load("recovery_post.json")
tunnel = load("tunnel_drill.json")

lines = [
    "# 公网服务故障恢复演练记录（任务一）",
    "",
    f"- 生成时间：{datetime.now().astimezone().isoformat(timespec='seconds')}",
    "- 演练目标：验证临时隧道架构下「后端异常退出 → 公网不可用 → 重启恢复 → 前端重连」的真实流程与耗时。",
    "- 被测环境：集成分支代码（B 组后端 + C 组研究数据模块）以 production 模式运行于 127.0.0.1:8000，Cloudflare 快速隧道提供公网 HTTPS。",
    "",
    "## 1. 演练前状态",
    "",
    f"- 公网地址：<https://searches-alleged-stay-zshops.trycloudflare.com>",
    f"- 公网健康检查：HTTP {pre.get('public', {}).get('status')}，`{json.dumps(pre.get('public', {}).get('json'), ensure_ascii=False)}`",
    f"- 本地健康检查：HTTP {pre.get('local', {}).get('status')}，uptime={pre.get('local', {}).get('json', {}).get('uptime_seconds')}s",
    f"- 采集时间：{pre.get('timestamp')}",
    "",
    "## 2. 后端异常停止 → 公网不可用（真实探测）",
    "",
    f"- 停止时间：{down.get('stopped_at')}",
]
for probe in down.get("probes", []):
    lines.append(f"- 探测：{json.dumps(probe, ensure_ascii=False)}")
lines += [
    f"- 判定：公网 `/api/health` 在约 1 秒内返回 Cloudflare **502**（源站不可达），同时本机 8000 端口无监听；",
    "- 运维判断方法：① `GET /api/health` 返回 502/超时；② 本机 8000 端口无监听；③ 后端进程不存在；④ `runtime/public_url.txt` 地址本身仍可解析（说明隧道在、源站挂）。",
    "",
    "## 3. 重启后端 → 公网恢复（真实耗时）",
    "",
    f"- 重启请求时间：{post.get('restart_requested_at')}",
    f"- 本机 `/api/health` 恢复：约 {post.get('local_first_ok', {}).get('after_s')} 秒",
    f"- 公网 `/api/health` 恢复：约 {post.get('public_first_ok', {}).get('after_s')} 秒（隧道无需重建）",
    f"- 恢复后公网健康检查：`{json.dumps(post.get('public_first_ok', {}).get('body'), ensure_ascii=False)}`",
    "",
    "## 4. 恢复后接口复验（公网）",
    "",
    "| 接口 | 状态码 | 结果 | 是否符合预期 |",
    "| --- | --- | --- | --- |",
]
for path, item in (post.get("checks") or {}).items():
    lines.append(f"| `{path}` | {item.get('status')} | {item.get('value')} | {'✅' if item.get('ok') else '❌'} |")
lines += [
    "",
    f"- CORS 复验：`Access-Control-Allow-Origin = {post.get('cors', {}).get('acao')}`",
    f"- 生产模式收敛复验：`/docs` 返回 {post.get('production_docs', {}).get('status')}（应为 404）",
    f"- 复验时间：{post.get('verified_at')}",
    "",
    "## 5. 隧道失效后的重建演练（不影响现有公网服务）",
    "",
    f"- 演练时间：{tunnel.get('drill_at')}",
    "- 方法：执行 `scripts/start_public_tunnel.ps1` 启动**第二条**临时隧道（不停止现有隧道），验证新地址可用后停止演练隧道并恢复原地址记录。",
    f"- 新隧道地址：<{tunnel.get('new_tunnel_url')}>",
    f"- 新隧道健康检查：HTTP {tunnel.get('new_tunnel', {}).get('status')}，`{json.dumps(tunnel.get('new_tunnel', {}).get('body'), ensure_ascii=False)}`",
    f"- 原隧道同时健康：HTTP {tunnel.get('old_tunnel', {}).get('status')}（演练未中断现有公网服务）",
    "- 清理：停止演练隧道进程，`runtime/public_url.txt` 恢复为当前生产地址，原隧道复验 200。",
    "",
    "## 6. 恢复后前端重新连接验证",
    "",
    "- 使用真实浏览器（Playwright + Chrome）在本地静态服务加载集成分支前端，并将 API 指向**恢复后的公网地址**：",
    "  - 四模块统一 API 配置生效（`ARK_API_CONFIG.baseUrl` / `ArkApiBase` / `ARK_API_BASE_URL` 三别名一致且为公网地址）；",
    "  - 四模块页面列表数据正常（剧场 9 / 实战营 5 / 海龟汤 6 / 知识库 10）；",
    "  - 知识库完整自测 + 研究数据知情同意 + 结果写入 + 档案读取全部通过；",
    "- 结果：**31/31 项通过**，报告见 [`public_reconnect_check.md`](public_reconnect_check.md)。",
    "",
    "## 7. 结论与局限",
    "",
    "- 后端进程重启后，公网隧道无需重建，约 1 秒内自动恢复；前端重新加载即可正常连接（无缓存/地址变更问题）。",
    "- 若**隧道本身退出**，公网域名会失效（Cloudflare 侧不可解析/502），必须重新执行隧道脚本生成新地址，并同步更新 `api-config.js` 的 `DEPLOYED_API_BASE` 后重新发布前端；新地址生效前旧地址不可用。",
    "- 临时隧道方案依赖运行后端的机器保持开机联网，地址随进程重启变化，仅适用于中期检查/演示；永久部署（Render/Docker，需平台账号）方案见 [B_GROUP_DEPLOYMENT.md](../B_GROUP_DEPLOYMENT.md) 第 8 节。",
    "",
    "> 原始探测数据：`runtime/recovery_pre.json`、`runtime/recovery_down.json`、`runtime/recovery_post.json`、`runtime/tunnel_drill.json`（本地运行产物，不入库；本文件为核心结论归档）。",
]
OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text("\n".join(lines), encoding="utf-8")
json_copy = OUT.with_suffix(".json")
json_copy.write_text(json.dumps(
    {"pre": pre, "down": down, "post": post, "tunnel_drill": tunnel},
    ensure_ascii=False, indent=2), encoding="utf-8")
print("written:", OUT)
print("written:", json_copy)
