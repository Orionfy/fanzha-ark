"""由 runtime/tunnel_recovery_round3.json 生成第三轮隧道失效-重建证据（归档到 docs/evidence/round3）。"""
import json
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUNTIME = ROOT / "runtime"
OUT_DIR = ROOT / "docs" / "evidence" / "round3"
OUT_DIR.mkdir(parents=True, exist_ok=True)

data = json.loads((RUNTIME / "tunnel_recovery_round3.json").read_text(encoding="utf-8"))
old = data["old_url"]
new = data["new_url"]
old_result = data.get("old", {})
new_result = data.get("new", {})
endpoints = data.get("endpoints", {})

lines = [
    "# 第三轮：隧道失效与重建演练记录（真实事件）",
    "",
    f"- 记录时间：{datetime.now().astimezone().isoformat(timespec='seconds')}",
    "- 背景：第二轮部署的 Cloudflare 快速隧道在约 7 小时后被 Cloudflare 回收（旧域名 DNS 不再存在，HTTP 530/握手超时）。",
    "- 处置：按 `docs/B_GROUP_DEPLOYMENT.md` 的恢复流程停止失效进程、重建快速隧道、更新前端 `api-config.js`、复验公网接口。",
    "",
    "## 1. 失效现象（旧地址）",
    "",
    f"- 旧公网地址：<{old}>",
    f"- 探测结果：`{json.dumps(old_result, ensure_ascii=False)}`",
    "- 同时确认：本机 `127.0.0.1:8000/api/health` 正常（后端未挂），旧 `cloudflared` 进程仍在但 Cloudflare 边缘已回收域名（DNS 不存在、curl 返回 HTTP 530/超时）。",
    "- 判断结论：**隧道失效，需重建隧道并更换公网地址**（不是后端故障）。",
    "",
    "## 2. 重建过程（按文档执行）",
    "",
    "1. 停止失效的 cloudflared 进程；",
    "2. 执行 `scripts/start_public_tunnel.ps1`（脚本先探活本机后端 → 启动 cloudflared → 从日志解析新地址 → 写入 `runtime/public_url.txt`）；",
    "3. 首次脚本等待超时未解析到地址，随后手工前台启动 cloudflared 成功获得新地址（该情况已反馈到脚本：等待窗口已从 60s 提升至 120s 并补充提示）；",
    "4. 更新仓库根目录 `api-config.js` 的 `DEPLOYED_API_BASE` 为新地址（前端统一配置唯一来源）；",
    "5. 复验新地址 API 与四模块接口。",
    "",
    "## 3. 恢复后验证（新地址）",
    "",
    f"- 新公网地址：<{new}>",
    f"- 健康检查：`{json.dumps(new_result, ensure_ascii=False)}`",
    f"- 恢复耗时：约 {new_result.get('after_s', '—')} 秒（后端未重启，隧道重建后即恢复）。",
    "",
    "| 接口 | HTTP | 结果 |",
    "| --- | --- | --- |",
]
for path, item in endpoints.items():
    lines.append(f"| `{path}` | {item.get('status')} | {item.get('value')} |")
lines += [
    "",
    "## 4. 结论与改进",
    "",
    "- 确认快速隧道**不是**长期稳定服务：本次为真实的地址失效事件，恢复流程有效但需要人工介入并更换地址；",
    "- 恢复后 `api-config.js` 已更新、重新推送（见本轮 Git 提交），文档与演示说明同步更新；",
    "- 演示当天应提前 30 分钟检查隧道，若失效按上述步骤重建并复验；永久部署方案仍需平台账号（Render/Docker 配置已备）。",
    "",
    "> 原始探测数据：`runtime/tunnel_recovery_round3.json`（本地运行产物）；本文件为归档证据。",
]
(OUT_DIR / "tunnel_failure_recovery.md").write_text("\n".join(lines), encoding="utf-8")
(OUT_DIR / "tunnel_failure_recovery.json").write_text(
    json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
print("written:", OUT_DIR / "tunnel_failure_recovery.md")
