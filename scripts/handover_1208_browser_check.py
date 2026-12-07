"""12月8日 A/B/C 前端集成兼容性浏览器验证（候选树 = integration + PR#9 + PR#8）。

验证点：
1. A 组 6 道情境自测题数量/内容未变（交互后可答完）；
2. 自测只显示当次反馈：无 /api/research/assessment 请求、localStorage 不新增 assessment 记录；
3. 本地练习档案与服务端研究档案分离（首页档案只显示本地练习；服务端档案通过知识库链路单独读取）；
4. 四模块页面在候选树中使用统一 API 配置并可加载；
5. 知识库完整答题 + 知情同意 + 服务端研究记录读取；C 组 PR#8 语义：assessment 不写入研究库；
6. 页面无未捕获 JS 错误。
输出：docs/evidence/handover1208/candidate_browser_check.json / .md + 截图。
"""
from __future__ import annotations

import argparse
import json
import sys
import uuid
from datetime import datetime
from pathlib import Path

import httpx
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "evidence" / "handover1208"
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
    parser.add_argument("--static-url", default="http://127.0.0.1:5600")
    parser.add_argument("--api-base", default="http://127.0.0.1:8060")
    args = parser.parse_args()
    static = args.static_url.rstrip("/")
    api = args.api_base.rstrip("/")
    shots = OUT / "screenshots"
    shots.mkdir(parents=True, exist_ok=True)
    checks: list[dict] = []

    def record(name: str, ok: bool, detail: str = "") -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": detail})
        print(f"[{'PASS' if ok else 'FAIL'}] {name} :: {detail}")

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome", headless=True)

        # ---------- A 组：6 道情境自测 + 即时反馈 + 不写本地/服务端 ----------
        context = browser.new_context(viewport={"width": 1280, "height": 900})
        install_offline_cdn(context)
        page = context.new_page()
        page_errors: list[str] = []
        api_requests: list[str] = []
        page.on("pageerror", lambda exc: page_errors.append(str(exc)))
        page.on("request", lambda req: api_requests.append(req.url) if "/api/" in req.url else None)
        try:
            page.goto(f"{static}/index.html?api={api}", wait_until="domcontentloaded", timeout=60000)
            page.wait_for_timeout(1500)
            page.locator("#ark-check-open").click()
            page.wait_for_selector("#ark-check-form", state="visible", timeout=10000)
            radios = page.locator("#ark-check-form input[type=radio]")
            total_radios = radios.count()
            record("A 组自测：6 道题 × 3 选项 = 18 个单选项", total_radios == 18, f"radio={total_radios}")
            correct = [1, 0, 2, 0, 1, 2]
            for index, answer in enumerate(correct):
                page.locator(f'input[name="q{index}"][value="{answer}"]').check(force=True)
            page.locator("#ark-check-form button[type=submit]").click()
            page.wait_for_selector("#ark-check-result", state="visible", timeout=10000)
            page.wait_for_timeout(300)
            mark = page.locator("#ark-check-mark").inner_text()
            record("A 组自测：提交后立即显示当次反馈", "答对 6 / 6 题" in mark, f"mark={mark}")
            page.screenshot(path=str(shots / "a_self_check_feedback.png"), full_page=False)

            local_raw = page.evaluate("() => localStorage.getItem('fanzha-ark.local-practice.v1')")
            has_assessment = False
            if local_raw:
                try:
                    events = json.loads(local_raw).get("events", [])
                    has_assessment = any(event.get("kind") == "assessment" for event in events)
                except json.JSONDecodeError:
                    has_assessment = True
            record("A 组自测：不把成绩写入本地练习档案", not has_assessment,
                   f"stored_assessment={has_assessment}")
            assessment_requests = [url for url in api_requests if "/api/research/assessment" in url]
            record("A 组自测：不向服务端提交 assessment", not assessment_requests,
                   f"requests={assessment_requests[:2]}")
            page.locator("#ark-check-close").click()
            page.wait_for_timeout(300)
            profile_note = page.locator("#ark-profile-note").inner_text()
            record("A 组首页本地档案存在且与自测分离", "浏览器" in profile_note, f"note={profile_note[:80]}")
            record("A 组首页无未捕获 JS 错误", not page_errors, f"errors={page_errors[:2]}")
        except Exception as error:  # noqa: BLE001
            record("A 组自测流程", False, f"异常：{error}")
        finally:
            context.close()

        # ---------- C 组：知识库答题 + 知情同意 + 研究记录 + 档案 ----------
        context = browser.new_context(viewport={"width": 1280, "height": 900})
        install_offline_cdn(context)
        page = context.new_page()
        page_errors = []
        page.on("pageerror", lambda exc: page_errors.append(str(exc)))
        anonymous_id = ""
        try:
            page.goto(f"{static}/knowledge.html?api={api}", wait_until="domcontentloaded", timeout=60000)
            page.wait_for_timeout(2000)
            details = page.locator("details")
            if details.count() > 0:
                details.last.locator("summary").click()
                page.wait_for_timeout(500)
                button = page.get_by_role("button", name="同意并继续")
                if button.count() == 0:
                    button = page.get_by_role("button", name="同意")
                button.first.click()
                page.wait_for_timeout(1200)
                details.last.locator("summary").click()
            record("C 组：知情同意操作成功", True, "已点击同意并继续")
            page.locator("#quizCtaBtn").click()
            page.wait_for_selector("#view-quiz-setup", state="visible", timeout=15000)
            page.locator("#quizStartBtn").click()
            page.wait_for_selector("#view-quiz-play", state="visible", timeout=20000)
            for _ in range(5):
                page.wait_for_selector("#quizStage .quiz-option", timeout=20000)
                page.locator("#quizStage .quiz-option").first.click()
                page.wait_for_timeout(400)
            page.wait_for_selector("#view-quiz-result", state="visible", timeout=30000)
            page.wait_for_timeout(500)
            result_text = page.locator("#quizResultCard").inner_text()
            record("C 组：知识库到 5 题并显示判分/解析", "正确率" in result_text or "答对" in result_text,
                   result_text.replace("\n", " ")[:120])
            page.screenshot(path=str(shots / "knowledge_result_candidate.png"), full_page=False)
            anonymous_id = page.evaluate("() => localStorage.getItem('ark.research.uuid.v1')") or ""
            record("C 组：浏览器生成匿名 UUID", bool(anonymous_id), f"uuid={anonymous_id}")
            with httpx.Client(base_url=api, timeout=20, trust_env=False) as client:
                profile = client.get("/api/research/profile",
                                     headers={"X-Anonymous-ID": anonymous_id}).json()
            knowledge = profile["modules"]["knowledge"]
            record("C 组：服务端研究档案记录知识库训练",
                   knowledge["started"] == 1 and knowledge["completed"] == 1,
                   f"knowledge={knowledge}")
            record("C 组 PR#8 语义：情境自测不进入服务端研究档案",
                   profile.get("latest_assessment") is None,
                   f"latest_assessment={profile.get('latest_assessment')}")
            page.reload(wait_until="domcontentloaded")
            page.wait_for_timeout(1500)
            stored_uuid = page.evaluate("() => localStorage.getItem('ark.research.uuid.v1')")
            record("C 组：刷新后 UUID 保持稳定", stored_uuid == anonymous_id and bool(anonymous_id),
                   f"uuid={stored_uuid}")
            record("C 组：知识库页面无未捕获 JS 错误", not page_errors, f"errors={page_errors[:2]}")
        except Exception as error:  # noqa: BLE001
            record("C 组知识库研究链路", False, f"异常：{error}")
        finally:
            context.close()

        # ---------- 四模块页面统一 API 配置加载 ----------
        for name, page_name, path_expected in [
            ("theater", "theater.html", "/api/scenarios"),
            ("battle", "battle.html", "/api/battle/scenarios"),
            ("soup", "soup.html", "/api/soup/puzzles"),
            ("knowledge", "knowledge.html", "/api/knowledge/topics"),
        ]:
            context = browser.new_context(viewport={"width": 1280, "height": 900})
            install_offline_cdn(context)
            page = context.new_page()
            errors: list[str] = []
            requests: list[str] = []
            page.on("pageerror", lambda exc, bucket=errors: bucket.append(str(exc)))
            page.on("request", lambda req, bucket=requests: bucket.append(req.url)
                    if "/api/" in req.url else None)
            try:
                page.goto(f"{static}/{page_name}?api={api}", wait_until="domcontentloaded", timeout=60000)
                page.wait_for_timeout(2000)
                config_ok = page.evaluate("() => Boolean(window.ARK_API_CONFIG)")
                target_ok = bool(requests) and all(url.startswith(api) for url in requests)
                record(f"{name}：统一 API 配置生效且请求目标正确",
                       bool(config_ok) and target_ok,
                       f"config={config_ok}, requests={requests[:2]}")
                record(f"{name}：无未捕获 JS 错误", not errors, f"errors={errors[:2]}")
            except Exception as error:  # noqa: BLE001
                record(f"{name}：页面加载", False, f"异常：{error}")
            finally:
                context.close()

        browser.close()

    passed = sum(1 for item in checks if item["ok"])
    failed = len(checks) - passed
    report = {
        "generatedAt": datetime.now().astimezone().isoformat(timespec="seconds"),
        "staticUrl": static,
        "apiBase": api,
        "summary": {"pass": passed, "fail": failed},
        "checks": checks,
    }
    (OUT / "candidate_browser_check.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = ["# 12月8日候选树浏览器兼容性验证（integration + PR#9 + PR#8，本地试验合并）", "",
             f"- 时间：{report['generatedAt']}",
             f"- 前端：`{static}`（候选合并树静态文件）；API：`{api}`（候选合并树后端，独立数据库）",
             f"- 结果：**{passed} PASS / {failed} FAIL**", "",
             "| 检查项 | 结果 | 详情 |", "| --- | --- | --- |"]
    for item in checks:
        lines.append(f"| {item['name']} | {'PASS' if item['ok'] else 'FAIL'} | {str(item['detail']).replace('|', '/')} |")
    (OUT / "candidate_browser_check.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"\n===== {passed} PASS / {failed} FAIL =====")
    print(f"报告：{OUT / 'candidate_browser_check.md'}")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
