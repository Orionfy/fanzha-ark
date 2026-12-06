"""公网 HTTPS 部署验收脚本（B1/B4 证据）。

检查内容：
- TLS 证书链有效性（证书主体/签发者/有效期/TLS 版本），并验证 HTTPS 请求（证书校验开启）
- 健康检查与环境（production 模式）
- 四大模块列表接口公网可达
- 生产模式收敛：/docs /redoc /openapi.json /api/games 应返回 404
- CORS：GitHub Pages 来源放行、未知来源拒绝
- HTTP → HTTPS 跳转

用法：
    cd theater-module/anti-fraud-game
    .venv\\Scripts\\python.exe ../../scripts/verify_public.py --base-url https://xxx.trycloudflare.com
"""

from __future__ import annotations

import argparse
import json
import socket
import ssl
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

import httpx

ROOT = Path(__file__).resolve().parents[1]


def tls_info(host: str, port: int = 443) -> dict:
    context = ssl.create_default_context()
    with socket.create_connection((host, port), timeout=20) as raw:
        with context.wrap_socket(raw, server_hostname=host) as tls:
            cert = tls.getpeercert()
            return {
                "tls_version": tls.version(),
                "cipher": tls.cipher()[0] if tls.cipher() else "",
                "subject": dict(item[0] for item in cert.get("subject", ())),
                "issuer": dict(item[0] for item in cert.get("issuer", ())),
                "not_before": cert.get("notBefore", ""),
                "not_after": cert.get("notAfter", ""),
            }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", required=True, help="公网 HTTPS 地址")
    parser.add_argument("--output", default="", help="Markdown 输出路径")
    parser.add_argument("--output-json", default="", help="JSON 输出路径")
    args = parser.parse_args()

    base = args.base_url.rstrip("/")
    parsed = urlparse(base)
    host = parsed.hostname or ""
    stamp = datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")
    runtime = ROOT / "runtime"
    runtime.mkdir(exist_ok=True)
    out_md = Path(args.output) if args.output else runtime / "public_https_verification.md"
    out_json = Path(args.output_json) if args.output_json else runtime / "public_https_verification.json"

    checks: list[dict] = []

    def check(name: str, ok: bool, detail: str) -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": detail})
        print(f"  [{'PASS' if ok else 'FAIL'}] {name} —— {detail}")

    print(f"目标：{base}")

    # 1) TLS
    tls: dict = {}
    try:
        tls = tls_info(host)
        cert_ok = bool(tls["subject"]) and "not_after" in tls
        check("TLS 证书握手成功（开启证书校验）", cert_ok,
              f"TLS {tls.get('tls_version')} / {tls.get('cipher')} / 主体={tls.get('subject')} / "
              f"签发者={tls.get('issuer', {}).get('commonName', '')} / 有效期至 {tls.get('not_after')}")
    except Exception as error:  # noqa: BLE001
        check("TLS 证书握手成功（开启证书校验）", False, f"异常：{error}")

    # 2) HTTPS API
    client = httpx.Client(base_url=base, timeout=45, follow_redirects=True)
    try:
        health = client.get("/api/health")
        body = health.json() if health.status_code == 200 else {}
        check("HTTPS 健康检查 200", health.status_code == 200, f"HTTP {health.status_code} {body}")
        check("生产模式运行（env=production）", body.get("env") == "production", f"env={body.get('env')}")
    except Exception as error:  # noqa: BLE001
        check("HTTPS 健康检查 200", False, f"异常：{error}")

    for path, key, expected in [
        ("/api/scenarios", "scenarios", 9),
        ("/api/battle/scenarios", "scenarios", 5),
        ("/api/soup/puzzles", "puzzles", 6),
        ("/api/knowledge/topics", "topics", 10),
    ]:
        try:
            resp = client.get(path)
            items = resp.json().get(key, []) if resp.status_code == 200 else []
            check(f"公网 {path} 返回 {expected} 条", resp.status_code == 200 and len(items) == expected,
                  f"HTTP {resp.status_code}，条数={len(items)}")
        except Exception as error:  # noqa: BLE001
            check(f"公网 {path} 返回 {expected} 条", False, f"异常：{error}")

    for path in ("/docs", "/redoc", "/openapi.json", "/api/games"):
        try:
            resp = client.get(path)
            check(f"生产模式关闭 {path}", resp.status_code == 404, f"HTTP {resp.status_code}")
        except Exception as error:  # noqa: BLE001
            check(f"生产模式关闭 {path}", False, f"异常：{error}")

    # 3) CORS
    try:
        resp = client.get("/api/scenarios", headers={"Origin": "https://orionfy.github.io"})
        allow = resp.headers.get("access-control-allow-origin")
        check("CORS 放行 GitHub Pages 来源", allow == "https://orionfy.github.io", f"ACAO={allow}")
        resp = client.get("/api/scenarios", headers={"Origin": "https://evil.example.com"})
        allow = resp.headers.get("access-control-allow-origin")
        check("CORS 拒绝未知来源", allow is None, f"ACAO={allow}")
    except Exception as error:  # noqa: BLE001
        check("CORS 检查", False, f"异常：{error}")

    # 4) HTTP → HTTPS 跳转
    try:
        http_client = httpx.Client(timeout=30, follow_redirects=False)
        plain = http_client.get(f"http://{host}/api/health")
        location = plain.headers.get("location", "")
        check("HTTP 自动跳转 HTTPS", plain.status_code in (301, 302, 307, 308) and location.startswith("https://"),
              f"HTTP {plain.status_code} Location={location}")
        http_client.close()
    except Exception as error:  # noqa: BLE001
        check("HTTP 自动跳转 HTTPS", False, f"异常：{error}")

    client.close()

    total = len(checks)
    passed = sum(1 for item in checks if item["ok"])
    lines = [
        "# 公网 HTTPS 部署验收记录（B1）",
        "",
        f"- 执行时间：{stamp}",
        f"- 公网地址：{base}",
        f"- 检查项：{total} 项，通过 {passed} 项，失败 {total - passed} 项",
        f"- 证书：TLS {tls.get('tls_version', '-')}，有效期至 {tls.get('not_after', '-')}，"
        f"签发者 {tls.get('issuer', {}).get('commonName', '-')}",
        "",
        "| 检查项 | 结果 | 证据 |",
        "| --- | --- | --- |",
    ]
    for item in checks:
        lines.append(f"| {item['name']} | {'✅ 通过' if item['ok'] else '❌ 失败'} | {item['detail'].replace('|', '/')} |")
    lines.append("")
    lines.append("```json")
    lines.append(json.dumps(tls, ensure_ascii=False, indent=2))
    lines.append("```")
    out_md.write_text("\n".join(lines), encoding="utf-8")
    out_json.write_text(json.dumps({
        "generated_at": stamp, "base_url": base, "tls": tls,
        "total": total, "passed": passed, "checks": checks,
    }, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"\n结果：{passed}/{total} 通过")
    print(f"报告：{out_md}")
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
