"""12月8日交接验证：HTTPS API、CORS 白名单、统一 API 配置一致性。

输出 docs/evidence/handover1208/verify.json / verify.md
"""
from __future__ import annotations

import json
import re
import socket
import ssl
import subprocess
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

import httpx

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "evidence" / "handover1208"
API_URL_FILE = ROOT / "runtime" / "public_url.txt"


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    api_file_url = API_URL_FILE.read_text(encoding="ascii").strip() if API_URL_FILE.exists() else ""
    config_text = (ROOT / "api-config.js").read_text(encoding="utf-8")
    configured = re.search(r"DEPLOYED_API_BASE\s*=\s*'([^']+)'", config_text)
    config_url = configured.group(1) if configured else ""
    api = config_url.rstrip("/")
    checks: list[dict] = []

    def record(name: str, ok: bool, detail: str = "") -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": detail})
        print(f"[{'PASS' if ok else 'FAIL'}] {name} :: {detail}")

    record("api-config.js 与 runtime/public_url.txt 一致", api and api == api_file_url,
           f"config={api} runtime={api_file_url}")
    parsed = urlparse(api)
    record("API 使用 HTTPS", parsed.scheme == "https", f"scheme={parsed.scheme}")
    record("API 为 Cloudflare 快速临时隧道（非永久部署）",
           parsed.hostname is not None and parsed.hostname.endswith(".trycloudflare.com"),
           f"host={parsed.hostname}")

    # 1) TLS 证书
    tls = {}
    try:
        context = ssl.create_default_context()
        with socket.create_connection((parsed.hostname, 443), timeout=20) as raw:
            with context.wrap_socket(raw, server_hostname=parsed.hostname) as tls_sock:
                cert = tls_sock.getpeercert()
                tls = {"version": tls_sock.version(), "notAfter": cert.get("notAfter"),
                       "issuer": dict(x[0] for x in cert.get("issuer", ()))}
        record("HTTPS 证书有效（TLS 握手成功）", True, json.dumps(tls, ensure_ascii=False))
    except Exception as error:  # noqa: BLE001
        record("HTTPS 证书有效（TLS 握手成功）", False, f"{type(error).__name__}: {error}")

    # 2) HTTP 自动跳转 HTTPS
    try:
        r = httpx.get("http://" + parsed.hostname + "/api/health", timeout=25,
                      trust_env=False, follow_redirects=False)
        record("HTTP 自动跳转 HTTPS", r.status_code in (301, 302, 307, 308),
               f"HTTP {r.status_code} Location={r.headers.get('location')}")
    except Exception as error:  # noqa: BLE001
        record("HTTP 自动跳转 HTTPS", False, f"{type(error).__name__}: {error}")

    with httpx.Client(base_url=api, timeout=30, trust_env=False) as client:
        health = client.get("/api/health")
        record("公网 /api/health 200 且 env=production",
               health.status_code == 200 and health.json().get("env") == "production",
               health.text[:180])
        ready = client.get("/api/health/ready")
        record("公网 /api/health/ready 200 ready",
               ready.status_code == 200 and ready.json().get("status") == "ready",
               ready.text[:180])
        for path, key, expected in [("/api/scenarios", "scenarios", 9),
                                    ("/api/battle/scenarios", "scenarios", 5),
                                    ("/api/soup/puzzles", "puzzles", 6),
                                    ("/api/knowledge/topics", "topics", 10)]:
            response = client.get(path)
            count = len(response.json().get(key, [])) if response.status_code == 200 else -1
            record(f"公网四模块接口 {path}", response.status_code == 200 and count == expected,
                   f"HTTP {response.status_code}, {count}/{expected}")
        notice = client.get("/api/research/notice")
        record("公网研究接口 /api/research/notice", notice.status_code == 200,
               f"HTTP {notice.status_code}, dataset={notice.json().get('dataset') if notice.status_code == 200 else 'N/A'}")

        # 3) CORS 白名单
        allowed_origins = ["https://orionfy.github.io", "http://127.0.0.1:5500", "http://localhost:5500"]
        for origin in allowed_origins:
            response = client.get("/api/scenarios", headers={"Origin": origin})
            acao = response.headers.get("access-control-allow-origin")
            record(f"CORS 允许 {origin}", acao == origin, f"ACAO={acao}")
        denied_origins = ["https://evil.example", "http://127.0.0.1:9999", "http://192.168.1.50:5500"]
        for origin in denied_origins:
            response = client.get("/api/scenarios", headers={"Origin": origin})
            acao = response.headers.get("access-control-allow-origin")
            record(f"CORS 拒绝未授权来源 {origin}", acao is None, f"ACAO={acao}")
        # 预检（知识库交卷是 JSON POST）
        preflight = client.options("/api/knowledge/quiz/submit", headers={
            "Origin": "https://orionfy.github.io",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        })
        record("CORS 预检允许 GitHub Pages POST",
               preflight.status_code == 200
               and preflight.headers.get("access-control-allow-origin") == "https://orionfy.github.io"
               and "POST" in (preflight.headers.get("access-control-allow-methods") or ""),
               f"HTTP {preflight.status_code}, ACAO={preflight.headers.get('access-control-allow-origin')}, "
               f"methods={preflight.headers.get('access-control-allow-methods')}")
        wildcard = any(
            response.headers.get("access-control-allow-origin") == "*"
            for response in (client.get("/api/scenarios", headers={"Origin": "https://evil.example"}),)
        )
        record("CORS 未使用通配符 *", not wildcard, "No ACAO=* for unknown origin")

    # 4) 统一 API 配置使用检查（静态）
    modules = {
        "theater": ("theater-module/js/api.js", "theater.html"),
        "battle": ("battle-module/js/api.js", "battle.html"),
        "soup": ("soup-module/js/api.js", "soup.html"),
        "knowledge": ("knowledge-module/js/api.js", "knowledge.html"),
    }
    for name, (api_js, html) in modules.items():
        js_text = (ROOT / api_js).read_text(encoding="utf-8")
        html_text = (ROOT / html).read_text(encoding="utf-8")
        unified = "ARK_API_CONFIG" in js_text and "377" not in js_text
        has_config_tag = "api-config.js" in html_text
        record(f"{name} 模块使用统一 API 配置且页面加载 api-config.js", unified and has_config_tag,
               f"ARK_API_CONFIG={unified}, html_tag={has_config_tag}")
        record(f"{name} 模块无硬编码 127.0.0.1:8000",
               "127.0.0.1:8000" not in js_text, "clean")

    # 5) 当前后端运行版本
    pid_file = ROOT / "runtime" / "demo" / "pids" / "backend-8000.json"
    runtime_info = {}
    if pid_file.exists():
        runtime_info = json.loads(pid_file.read_text(encoding="utf-8-sig"))
    local_health = httpx.get("http://127.0.0.1:8000/api/health", timeout=10, trust_env=False).json()
    record("后端运行中且与仓库 commit 对应", runtime_info.get("gitCommit") == subprocess.run(
        ["git", "-C", str(ROOT), "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip(),
           f"runtimeCommit={runtime_info.get('gitCommit')}, env={local_health.get('env')}, "
           f"uptime={local_health.get('uptime_seconds')}s")

    passed = sum(1 for item in checks if item["ok"])
    failed = len(checks) - passed
    report = {
        "generatedAt": datetime.now().astimezone().isoformat(timespec="seconds"),
        "apiBase": api,
        "apiConfigFile": "api-config.js",
        "runtimeUrlFile": str(API_URL_FILE),
        "backendRuntime": runtime_info,
        "tls": tls,
        "allowedOrigins": allowed_origins,
        "summary": {"pass": passed, "fail": failed},
        "checks": checks,
    }
    (OUT / "verify.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = ["# 12月8日交接验证：HTTPS API / CORS / 统一配置", "",
             f"- 时间：{report['generatedAt']}",
             f"- API Base：`{api}`（Cloudflare 快速临时隧道，**非永久部署**）",
             f"- 后端运行版本：commit `{runtime_info.get('gitCommit')}`，端口 `{runtime_info.get('port')}`，"
             f"APP_ENV=`{runtime_info.get('appEnv')}`",
             f"- 结果：**{passed} PASS / {failed} FAIL**", "",
             "| 检查项 | 结果 | 详情 |", "| --- | --- | --- |"]
    for item in checks:
        lines.append(f"| {item['name']} | {'PASS' if item['ok'] else 'FAIL'} | "
                     f"{str(item['detail']).replace('|', '/')} |")
    (OUT / "verify.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"\n===== {passed} PASS / {failed} FAIL =====")
    print(f"报告：{OUT / 'verify.md'}")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
