"""GitHub Pages 线上站点验收：默认配置下前端是否直连公网后端。

与 ui_e2e_playwright.py 的区别：
- ui_e2e 用 ?api= 显式指定后端，验证「前端可指向任意后端」；
- 本脚本不带任何参数打开线上 Pages 页面，验证「公网静态站点默认就使用
  api-config.js 的 DEPLOYED_API_BASE」，即 A 组/答辩同学直接打开线上网址即可用，
  不依赖本机 127.0.0.1。

用法：
    cd theater-module/anti-fraud-game
    .venv\\Scripts\\python.exe ../../scripts/verify_pages_live.py \
        --pages-url https://orionfy.github.io/fanzha-ark \
        --screenshots ../../docs/screenshots
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

import httpx
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError

MODULES = [
    ("theater.html", "闯关剧场", ".scenario-card", 9),
    ("battle.html", "话术实战营", ".script-card", 5),
    ("soup.html", "反诈海龟汤", ".puzzle-card, .soup-puzzle-card", 6),
    ("knowledge.html", "反诈知识库", "[class*='topic-card']", 10),
]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pages-url", default="https://orionfy.github.io/fanzha-ark")
    parser.add_argument("--screenshots", default="docs/screenshots")
    parser.add_argument("--output", default="")
    parser.add_argument("--output-json", default="")
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[1]
    runtime = root / "runtime"
    runtime.mkdir(exist_ok=True)
    stamp = datetime.now().astimezone().isoformat(timespec="seconds")
    output = Path(args.output) if args.output else runtime / "pages_live_verification.md"
    output_json = Path(args.output_json) if args.output_json else runtime / "pages_live_verification.json"
    screenshots = Path(args.screenshots)
    screenshots.mkdir(parents=True, exist_ok=True)
    pages_url = args.pages_url.rstrip("/")

    # 先从线上读取默认部署后端地址（以真实线上文件为准）
    config_text = httpx.get(f"{pages_url}/api-config.js", timeout=30, follow_redirects=True).text
    match = re.search(r"DEPLOYED_API_BASE\s*=\s*'([^']+)'", config_text)
    deployed = match.group(1) if match else ""
    api_host = urlparse(deployed).hostname or ""
    print(f"线上 DEPLOYED_API_BASE = {deployed}")

    results: list[dict] = []

    def record(name: str, ok: bool, detail: str) -> None:
        results.append({"name": name, "ok": bool(ok), "detail": detail})
        print(f"  [{'PASS' if ok else 'FAIL'}] {name} —— {detail}")

    record("线上 api-config.js 可访问且声明公网后端",
           bool(deployed.startswith("https://")), f"DEPLOYED_API_BASE={deployed}")

    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True)
        for page_name, label, selector, expected in MODULES:
            context = browser.new_context(viewport={"width": 1280, "height": 900})
            page = context.new_page()
            api_requests: list[dict] = []
            console_errors: list[str] = []
            bad_responses: list[dict] = []
            page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
            page.on("response", lambda resp: api_requests.append(
                {"url": resp.url, "status": resp.status}
            ) if "/api/" in resp.url else None)
            page.on("response", lambda resp: bad_responses.append(
                {"url": resp.url, "status": resp.status}
            ) if resp.status >= 400 else None)
            try:
                page.goto(f"{pages_url}/{page_name}", wait_until="domcontentloaded", timeout=60000)
                # 公网隧道路由存在冷启动延迟：显式等待列表卡片渲染（最多 25s）而不是只看固定 2.5s
                page.wait_for_selector(selector, timeout=25000)
                page.wait_for_timeout(500)
                config = page.evaluate(
                    "() => window.ARK_API_CONFIG ? {baseUrl: window.ARK_API_CONFIG.baseUrl, "
                    "source: window.ARK_API_CONFIG.source} : null"
                )
                record(f"{label}：页面加载后 API base 为公网默认地址",
                       bool(config) and config.get("baseUrl") == deployed and config.get("source") == "deployed",
                       f"config={config}")
                count = page.locator(selector).count()
                record(f"{label}：列表数据来自公网后端（{expected} 条）", count == expected,
                       f"选择器 {selector} 命中 {count} 条")
                api_failed = [req for req in api_requests if req["status"] >= 400]
                wrong_host = [req for req in api_requests if api_host not in req["url"]]
                loopback = [req for req in api_requests if "127.0.0.1" in req["url"] or "localhost" in req["url"]]
                record(f"{label}：/api/ 请求全部发往公网后端且无失败",
                       len(api_requests) > 0 and not api_failed and not wrong_host and not loopback,
                       f"api请求={len(api_requests)} 失败={len(api_failed)} 错误域名={len(wrong_host)} "
                       f"回环={len(loopback)} 示例={api_requests[:2]}")
                # 浏览器自动请求 /favicon.ico 的 404 属静态站点缺图标（A 组资源项），单独记录不混入 JS 报错
                js_console_errors = [msg for msg in console_errors if "Failed to load resource" not in msg]
                record(f"{label}：无未捕获 JS 报错", not js_console_errors,
                       f"console.error={js_console_errors[:3]}")
                static_4xx = [item for item in bad_responses
                              if "favicon" not in item["url"] and "/api/" not in item["url"]]
                record(f"{label}：无非 favicon 静态资源 4xx", not static_4xx,
                       f"favicon 404 属已知轻微问题；其它静态 4xx={static_4xx[:3]}")
                shot = screenshots / f"pages_live_{page_name.replace('.html', '')}.png"
                page.screenshot(path=str(shot), full_page=True)
                record(f"{label}：线上截图已保存", shot.exists() and shot.stat().st_size > 10000,
                       f"{shot} ({shot.stat().st_size if shot.exists() else 0} bytes)")
            except PlaywrightTimeoutError as error:
                record(f"{label}：页面加载", False, f"超时：{error}")
            finally:
                context.close()
        browser.close()

    total = len(results)
    passed = sum(1 for item in results if item["ok"])
    lines = [
        "# GitHub Pages 线上站点验收（B1 前端接入公网后端）",
        "",
        f"- 执行时间：{stamp}",
        f"- 线上站点：{pages_url}",
        f"- 默认后端：{deployed}（来自线上 api-config.js，未使用 ?api= 覆盖）",
        f"- 检查项：{total} 项，通过 {passed} 项，失败 {total - passed} 项",
        "",
        "| 检查项 | 结果 | 证据 |",
        "| --- | --- | --- |",
    ]
    for item in results:
        lines.append(f"| {item['name']} | {'✅ 通过' if item['ok'] else '❌ 失败'} | {item['detail'].replace('|', '/')[:400]} |")
    lines += ["", "## 截图", ""]
    import os as _os
    rel_shots = _os.path.relpath(screenshots.resolve(), output.parent.resolve()).replace("\\", "/")
    for page_name, label, _, _ in MODULES:
        lines.append(f"![{label}]({rel_shots}/pages_live_{page_name.replace('.html', '')}.png)")
        lines.append("")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text("\n".join(lines), encoding="utf-8")
    output_json.write_text(json.dumps({
        "generated_at": stamp, "pages_url": pages_url, "deployed_api": deployed,
        "total": total, "passed": passed, "checks": results,
    }, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"\n结果：{passed}/{total} 通过")
    print(f"报告：{output}")
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
