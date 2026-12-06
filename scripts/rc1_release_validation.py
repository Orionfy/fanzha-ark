"""RC1 最小发布分支浏览器验证（静态服务模拟 GitHub Pages，API 指向公网隧道）。

验证点：
1. 四个模块页面可加载，api-config.js 被正确加载；
2. 页面真实发出的 /api/ 请求全部指向统一公网地址，无 127.0.0.1/localhost 回环；
3. 知识库完整答题（抽题→作答→交卷→判分）；
4. 首页个人档案元素正常；
5. 无未捕获 JS 错误；
6. API 错误处理（拦截一次 500，页面不崩溃、无未捕获错误）。

用法：
    python scripts/rc1_release_validation.py --static-url http://127.0.0.1:5500 --api-base https://xxx.trycloudflare.com
输出：docs/evidence/rc1/release_pages_validation.json + 截图
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "docs" / "evidence" / "rc1"

OFFLINE_CSS = ".d-none{display:none!important}"
OFFLINE_JS = "window.bootstrap={Tooltip:function(){return{show:function(){},hide:function(){}}}};"


def install_offline_cdn(context) -> None:
    def handler(route):
        url = route.request.url
        if "cdn.jsdelivr.net" in url:
            if url.endswith(".css"):
                route.fulfill(status=200, content_type="text/css", body=OFFLINE_CSS)
            else:
                route.fulfill(status=200, content_type="application/javascript", body=OFFLINE_JS)
        else:
            route.continue_()

    context.route("**/*", handler)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--static-url", default="http://127.0.0.1:5500")
    parser.add_argument("--api-base", required=True)
    parser.add_argument("--screenshots", default=str(OUT_DIR / "screenshots"))
    args = parser.parse_args()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    shots = Path(args.screenshots)
    shots.mkdir(parents=True, exist_ok=True)
    checks: list[dict] = []

    def record(name: str, ok: bool, detail: str = "") -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": detail})
        print(f"[{'PASS' if ok else 'FAIL'}] {name} :: {detail}")

    pages = {
        "theater": ("theater.html", "/api/scenarios"),
        "battle": ("battle.html", "/api/battle/scenarios"),
        "soup": ("soup.html", "/api/soup/puzzles"),
        "knowledge": ("knowledge.html", "/api/knowledge/topics"),
    }
    static_base = args.static_url.rstrip("/")
    api_base = args.api_base.rstrip("/")
    page_requests: dict[str, list[str]] = {}

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome", headless=True)
        # 1) 四个模块：加载 + 请求目标 + 无 JS 错误
        for key, (page_name, _api_path) in pages.items():
            context = browser.new_context(viewport={"width": 1280, "height": 900})
            install_offline_cdn(context)
            page = context.new_page()
            errors: list[str] = []
            requests: list[str] = []
            page.on("pageerror", lambda exc, bucket=errors: bucket.append(str(exc)))
            page.on("request", lambda req, bucket=requests: bucket.append(req.url)
                    if "/api/" in req.url else None)
            try:
                page.goto(f"{static_base}/{page_name}?api={api_base}", wait_until="domcontentloaded", timeout=60000)
                page.wait_for_timeout(2500)
                config = page.evaluate(
                    "() => ({ configLoaded: Boolean(window.ARK_API_CONFIG), base: window.ARK_API_CONFIG && window.ARK_API_CONFIG.baseUrl })"
                ) if key == "knowledge" else page.evaluate(
                    "() => Boolean(window.ARK_API_CONFIG)"
                )
                page_requests[key] = list(requests)
                loopback = [url for url in requests if "127.0.0.1" in url or "localhost" in url]
                target_ok = bool(requests) and all(url.startswith(api_base) for url in requests)
                record(f"{key}: 页面加载且发起 API 请求", bool(requests), f"共 {len(requests)} 个 /api/ 请求")
                record(f"{key}: API 请求全部指向统一公网地址", target_ok and not loopback, f"目标={sorted(set(re.findall(r'https?://[^/]+', ' '.join(requests))))[:3]}")
                record(f"{key}: 无未捕获 JS 错误", not errors, f"errors={errors[:2]}")
                if key == "knowledge":
                    record("knowledge: api-config.js 已加载且地址正确",
                           isinstance(config, dict) and config.get("configLoaded") and config.get("base") == api_base,
                           f"config={config}")
                page.screenshot(path=str(shots / f"release_{key}.png"), full_page=False)
            except Exception as error:  # noqa: BLE001
                record(f"{key}: 页面流程", False, f"异常：{error}")
            finally:
                context.close()

        # 2) 知识库完整答题（与 joint_ui_check.py 相同的真实操作路径）
        context = browser.new_context(viewport={"width": 1280, "height": 900})
        install_offline_cdn(context)
        page = context.new_page()
        errors = []
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        try:
            page.goto(f"{static_base}/knowledge.html?api={api_base}", wait_until="domcontentloaded", timeout=60000)
            page.wait_for_timeout(2000)
            page.locator("#quizCtaBtn").click()
            page.wait_for_selector("#view-quiz-setup", state="visible", timeout=15000)
            record("knowledge: 打开自测设置页", True, "#view-quiz-setup visible")
            page.locator("#quizStartBtn").click()
            page.wait_for_selector("#view-quiz-play", state="visible", timeout=20000)
            record("knowledge: 开始答题", True, "#view-quiz-play visible")
            for index in range(5):
                page.wait_for_selector("#quizStage .quiz-option", timeout=20000)
                page.locator("#quizStage .quiz-option").first.click()
                page.wait_for_timeout(400)
            page.wait_for_selector("#view-quiz-result", state="visible", timeout=30000)
            page.wait_for_timeout(600)
            result_text = page.locator("#quizResultCard").inner_text()
            record("knowledge: 完整答题并返回判分/解析",
                   ("正确率" in result_text or "答对" in result_text) and len(result_text) > 60,
                   result_text.replace("\n", " ")[:160])
            page.screenshot(path=str(shots / "release_knowledge_result.png"), full_page=False)
            record("knowledge: 完整答题无未捕获错误", not errors, f"errors={errors[:2]}")
        except Exception as error:  # noqa: BLE001
            record("knowledge: 完整答题", False, f"异常：{error}")
        finally:
            context.close()

        # 3) 首页个人档案（A 组本机学习记录）
        context = browser.new_context(viewport={"width": 1280, "height": 900})
        install_offline_cdn(context)
        page = context.new_page()
        errors = []
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        try:
            page.goto(f"{static_base}/index.html?api={api_base}", wait_until="domcontentloaded", timeout=60000)
            page.wait_for_timeout(2000)
            has_profile = page.locator("#ark-profile-count").count() > 0
            record("index: 个人档案展示元素存在", has_profile, f"#ark-profile-count={has_profile}")
            record("index: 无未捕获 JS 错误", not errors, f"errors={errors[:2]}")
            page.screenshot(path=str(shots / "release_index.png"), full_page=False)
        except Exception as error:  # noqa: BLE001
            record("index: 首页与个人档案", False, f"异常：{error}")
        finally:
            context.close()

        # 4) API 错误处理：拦截一次 topics 请求返回 500，页面不应崩溃
        context = browser.new_context(viewport={"width": 1280, "height": 900})
        install_offline_cdn(context)
        page = context.new_page()
        errors = []
        page.on("pageerror", lambda exc: errors.append(str(exc)))

        def fail_once(route):
            if route.request.url.endswith("/api/knowledge/topics"):
                route.fulfill(status=500, content_type="application/json", body='{"detail":"injected failure"}')
            else:
                route.continue_()

        context.route("**/*", fail_once)
        try:
            page.goto(f"{static_base}/knowledge.html?api={api_base}", wait_until="domcontentloaded", timeout=60000)
            page.wait_for_timeout(3000)
            body_text = page.locator("body").inner_text()
            handled = "错误" in body_text or "失败" in body_text or "重试" in body_text or "加载" in body_text
            record("knowledge: API 500 时页面有错误提示", handled, f"body含错误提示={handled}")
            record("knowledge: API 500 时无未捕获 JS 崩溃", not errors, f"errors={errors[:2]}")
            page.screenshot(path=str(shots / "release_api_error.png"), full_page=False)
        except Exception as error:  # noqa: BLE001
            record("knowledge: API 错误处理", False, f"异常：{error}")
        finally:
            context.close()
        browser.close()

    passed = sum(1 for item in checks if item["ok"])
    failed = len(checks) - passed
    report = {
        "generatedAt": datetime.now().astimezone().isoformat(timespec="seconds"),
        "staticUrl": static_base,
        "apiBase": api_base,
        "pageRequests": page_requests,
        "summary": {"pass": passed, "fail": failed},
        "checks": checks,
    }
    (OUT_DIR / "release_pages_validation.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n===== 结果：{passed} PASS / {failed} FAIL =====")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
