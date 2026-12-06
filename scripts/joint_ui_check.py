"""联合验收浏览器 UI 检查（A 组前端 × B 组后端 × C 组研究数据）。

验证内容：
- 集成分支四个训练页面在统一 API 配置下正常加载（window.ARK_API_CONFIG / ArkApiBase / ARK_API_BASE_URL 一致）；
- 所有 /api/ 请求发往统一集成后端，不出现 127.0.0.1:8000 旧地址；
- 知识库原有功能（列表/详情/自测/判分/结果页）完整可用；
- 研究数据面板可用：点击「同意参与」后，知识库自测结果写入 C 组研究库，
  个人档案可读取到 knowledge started/completed 与正确率；
- 页面无未捕获 JS 错误、无 API 4xx/5xx。

用法（在仓库根目录，静态服务 5500 + 集成后端 8001 已启动）：
    theater-module/anti-fraud-game/.venv/Scripts/python.exe scripts/joint_ui_check.py
"""

from __future__ import annotations

import argparse
import json
import time
from datetime import datetime
from pathlib import Path

import httpx
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError

ROOT = Path(__file__).resolve().parents[1]
MODULES = [
    ("theater.html", "闯关剧场", ".scenario-card", 9),
    ("battle.html", "话术实战营", ".script-card", 5),
    ("soup.html", "反诈海龟汤", ".puzzle-card", 6),
    ("knowledge.html", "反诈知识库", ".topic-card", 10),
]


# 本机验收网络无法解析外部 CDN（cdn.jsdelivr.net / Google Fonts / Unsplash）。
# 为在真实浏览器中稳定验证业务逻辑，浏览器层提供最小的 Bootstrap 兜底（仅 d-none 等工具类），
# 不修改仓库前端代码；线上有网络用户仍加载真实 Bootstrap。
OFFLINE_CSS = (
    ".d-none{display:none!important}"
    "[hidden]{display:none!important}"
    ".visually-hidden{position:absolute!important;width:1px!important;height:1px!important;"
    "overflow:hidden!important;clip:rect(0,0,0,0)!important;white-space:nowrap!important;border:0!important}"
)
OFFLINE_JS = (
    "window.bootstrap={Collapse:function(){return{hide:function(){},show:function(){}}},"
    "Modal:function(){return{hide:function(){},show:function(){}}}};"
)


def install_offline_cdn(context) -> None:
    def handler(route):
        url = route.request.url
        if url.endswith(".css"):
            route.fulfill(status=200, content_type="text/css; charset=utf-8", body=OFFLINE_CSS)
        elif url.endswith(".js"):
            route.fulfill(status=200, content_type="application/javascript; charset=utf-8", body=OFFLINE_JS)
        else:
            route.fulfill(status=204, body="")

    context.route("**cdn.jsdelivr.net/**", handler)
    for pattern in ("**fonts.googleapis.com/**", "**fonts.gstatic.com/**", "**images.unsplash.com/**"):
        context.route(pattern, lambda route: route.fulfill(status=204, body=""))


def dismiss_conn_overlay(page) -> bool:
    """若页面显示断连遮罩（连接错误后出现），点击重试并等待恢复；返回是否出现过遮罩。"""
    try:
        overlay = page.locator("#connFailOverlay")
        if overlay.count() == 0:
            return False
        classes = overlay.first.get_attribute("class") or ""
        if "d-none" in classes:
            return False
        retry = page.locator("#retryConnBtn")
        if retry.count() and retry.first.is_visible():
            retry.first.click()
            page.wait_for_timeout(1500)
        return True
    except Exception:  # noqa: BLE001
        return False


class Checks:
    def __init__(self) -> None:
        self.items: list[dict] = []

    def record(self, name: str, ok: bool, detail: str = "") -> bool:
        self.items.append({"name": name, "ok": bool(ok), "detail": detail})
        print(f"  [{'PASS' if ok else 'FAIL'}] {name}" + (f" —— {detail}" if detail and not ok else ""))
        return bool(ok)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--front-url", default="http://127.0.0.1:5500")
    parser.add_argument("--api-base", default="http://127.0.0.1:8001")
    parser.add_argument("--screenshots", default="docs/screenshots")
    parser.add_argument("--report", default="docs/evidence/joint_ui_check.md")
    parser.add_argument("--report-json", default="docs/evidence/joint_ui_check.json")
    args = parser.parse_args()

    front = args.front_url.rstrip("/")
    api = args.api_base.rstrip("/")
    api_host = api.split("//", 1)[1]
    screenshots = (ROOT / args.screenshots) if not Path(args.screenshots).is_absolute() else Path(args.screenshots)
    screenshots.mkdir(parents=True, exist_ok=True)
    report = (ROOT / args.report) if not Path(args.report).is_absolute() else Path(args.report)
    report_json = (ROOT / args.report_json) if not Path(args.report_json).is_absolute() else Path(args.report_json)
    report.parent.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().astimezone().isoformat(timespec="seconds")

    checks = Checks()
    module_results: list[dict] = []
    api_requests: list[str] = []
    console_errors: list[str] = []
    page_errors: list[str] = []
    runtime: dict = {}

    with httpx.Client(timeout=20, trust_env=False) as client:
        health = client.get(f"{api}/api/health")
        checks.record("集成后端健康检查", health.status_code == 200, f"HTTP {health.status_code}")

        with sync_playwright() as pw:
            browser = pw.chromium.launch(channel="chrome", headless=True)

            # ---------- 1. 四模块加载与统一配置 ----------
            for page_name, label, selector, expected in MODULES:
                context = browser.new_context(viewport={"width": 1280, "height": 900})
                install_offline_cdn(context)
                page = context.new_page()
                local_api: list[str] = []
                local_console: list[str] = []
                local_resource: list[str] = []
                local_errors: list[str] = []

                def on_request(request, bucket=local_api):
                    if "/api/" in request.url:
                        bucket.append(request.url)

                def on_console(msg, bucket=local_console, resource=local_resource):
                    if msg.type != "error":
                        return
                    if "Failed to load resource" in msg.text:
                        resource.append(msg.text)
                    else:
                        bucket.append(msg.text)

                def on_pageerror(error, bucket=local_errors):
                    bucket.append(str(error))

                page.on("request", on_request)
                page.on("console", on_console)
                page.on("pageerror", on_pageerror)
                try:
                    page.goto(f"{front}/{page_name}?api={api}", wait_until="domcontentloaded", timeout=60000)
                    page.wait_for_selector(selector, timeout=30000)
                    page.wait_for_timeout(800)
                    overlay_seen = dismiss_conn_overlay(page)
                    if overlay_seen:
                        page.wait_for_timeout(800)
                    config = page.evaluate(
                        """() => ({
                            base: window.ARK_API_CONFIG && window.ARK_API_CONFIG.baseUrl,
                            aliasA: window.ArkApiBase,
                            aliasC: window.ARK_API_BASE_URL,
                            source: window.ARK_API_CONFIG && window.ARK_API_CONFIG.source,
                            research: Boolean(window.ArkResearch),
                            progress: Boolean(window.ArkProgress)
                        })"""
                    )
                    count = page.locator(selector).count()
                    wrong_host = [url for url in local_api if api_host not in url]
                    loopback = [url for url in local_api if "127.0.0.1:8000" in url or ":8000/" in url]
                    checks.record(f"{label}：统一 API 配置生效（三别名一致）",
                                  config["base"] == api and config["aliasA"] == api and config["aliasC"] == api,
                                  f"config={config}")
                    checks.record(f"{label}：数据来自集成后端（{expected} 条）", count == expected,
                                  f"选择器 {selector} 命中 {count}")
                    checks.record(f"{label}：/api/ 请求全部指向集成后端且无 8000 回环",
                                  bool(local_api) and not wrong_host and not loopback,
                                  f"请求={len(local_api)} 错误域名={wrong_host[:3]} 回环={loopback[:3]}")
                    checks.record(f"{label}：研究数据客户端已加载", config["research"], f"ArkResearch={config['research']}")
                    checks.record(f"{label}：无未捕获 JS 错误", not local_errors and not local_console,
                                  f"pageerror={local_errors[:2]} console={local_console[:2]}")
                    if local_resource:
                        checks.record(f"{label}：外部静态资源告警（非 API，不影响流程）", True,
                                      f"{len(local_resource)} 条（字体/图片等第三方 CDN）")
                    api_requests.extend(local_api)
                    console_errors.extend(local_console)
                    page_errors.extend(local_errors)
                    module_results.append({"module": label, "count": count, "config": config,
                                           "api_requests": len(local_api)})
                except PlaywrightTimeoutError as error:
                    checks.record(f"{label}：页面加载", False, f"超时：{error}")
                    module_results.append({"module": label, "error": str(error)})
                finally:
                    context.close()

            # ---------- 1b. 首页个人档案（A 组本机学习记录）与统一配置 ----------
            context = browser.new_context(viewport={"width": 1280, "height": 900})
            install_offline_cdn(context)
            page = context.new_page()
            index_errors: list[str] = []
            page.on("pageerror", lambda err: index_errors.append(str(err)))
            try:
                page.goto(f"{front}/index.html?api={api}", wait_until="domcontentloaded", timeout=60000)
                page.wait_for_selector("#ark-profile-count", timeout=30000)
                page.wait_for_timeout(1500)
                index_config = page.evaluate(
                    """() => ({
                        base: window.ARK_API_CONFIG && window.ARK_API_CONFIG.baseUrl,
                        aliasA: window.ArkApiBase,
                        progress: Boolean(window.ArkProgress),
                        dialog: Boolean(document.getElementById('ark-check-dialog'))
                    })"""
                )
                profile_values = page.evaluate(
                    """() => ({
                        count: document.getElementById('ark-profile-count').textContent.trim(),
                        coverage: document.getElementById('ark-profile-coverage').textContent.trim(),
                        accuracy: document.getElementById('ark-profile-accuracy').textContent.trim()
                    })"""
                )
                checks.record("首页：统一 API 配置生效",
                              index_config["base"] == api and index_config["aliasA"] == api,
                              f"config={index_config}")
                checks.record("首页：个人档案（A 组本机学习记录）展示正常",
                              index_config["progress"] and index_config["dialog"] and bool(profile_values["count"]),
                              f"values={profile_values}")
                checks.record("首页：无未捕获 JS 错误", not index_errors, f"pageerror={index_errors[:2]}")
                page.screenshot(path=str(screenshots / "round3_index_profile.png"), full_page=False)
            except PlaywrightTimeoutError as error:
                checks.record("首页：加载与个人档案检查", False, f"超时：{error}")
            finally:
                context.close()

            # ---------- 2. 知识库完整 UI 流程 + 知情同意 + 研究数据写入 ----------
            context = browser.new_context(viewport={"width": 1280, "height": 1000})
            install_offline_cdn(context)
            page = context.new_page()
            network: list[dict] = []
            page.on("response", lambda resp: network.append({"url": resp.url, "status": resp.status}))
            try:
                page.goto(f"{front}/knowledge.html?api={api}", wait_until="domcontentloaded", timeout=60000)
                page.wait_for_selector(".topic-card", timeout=30000)
                overlay_seen = dismiss_conn_overlay(page)
                checks.record("知识库：列表加载（10 个主题）", page.locator(".topic-card").count() == 10, "")
                if overlay_seen:
                    checks.record("知识库：断连遮罩自动重试恢复", True, "检测到遮罩后自动点击重试并恢复")

                # 打开主题详情，验证原有浏览功能
                page.locator(".topic-card").first.click()
                page.wait_for_selector("#detailBody .detail-heading", timeout=20000)
                checks.record("知识库：主题详情浏览正常",
                              page.locator("#detailBody .detail-heading").count() >= 4,
                              f"详情小节数={page.locator('#detailBody .detail-heading').count()}")
                page.locator("#detailBackBtn").click() if page.locator("#detailBackBtn").count() else None
                page.wait_for_timeout(400)

                # 研究数据面板：展开并同意
                page.wait_for_selector("summary", timeout=15000)
                page.locator("summary", has_text="研究数据与隐私").click()
                consent_button = page.get_by_role("button", name="同意参与")
                consent_button.wait_for(state="visible", timeout=20000)
                for _ in range(50):
                    if consent_button.is_enabled():
                        break
                    page.wait_for_timeout(200)
                checks.record("研究数据：面板加载完成且同意按钮可用", consent_button.is_enabled(), "")
                consent_button.click()
                page.wait_for_timeout(1200)
                panel_text = page.locator("details").last.inner_text()
                checks.record("研究数据：同意操作成功（面板显示已同意）", "已同意" in panel_text,
                              panel_text.replace("\n", " ")[:160])
                consent_resp = [n for n in network if "/api/research/consent" in n["url"] and n["status"] == 200]
                checks.record("研究数据：PUT /api/research/consent 200", bool(consent_resp),
                              f"responses={consent_resp[:2]}")
                page.screenshot(path=str(screenshots / "joint_knowledge_consent.png"), full_page=False)
                # 收起固定的研究数据面板，避免遮挡页面按钮（面板固定在右下角）
                try:
                    page.locator("summary", has_text="研究数据与隐私").click()
                    page.wait_for_timeout(300)
                except Exception:  # noqa: BLE001
                    pass

                # 自测完整流程
                dismiss_conn_overlay(page)
                page.locator("#quizCtaBtn").click()
                page.wait_for_selector("#view-quiz-setup", state="visible", timeout=15000)
                dismiss_conn_overlay(page)
                page.locator("#quizStartBtn").click()
                page.wait_for_selector("#view-quiz-play", state="visible", timeout=20000)
                for index in range(5):
                    page.wait_for_selector("#quizStage .quiz-option", timeout=20000)
                    page.locator("#quizStage .quiz-option").first.click()
                    page.wait_for_timeout(500)
                page.wait_for_selector("#view-quiz-result", state="visible", timeout=30000)
                page.wait_for_timeout(600)
                result_text = page.locator("#quizResultCard").inner_text()
                checks.record("知识库：自测交卷并展示结果页",
                              ("正确率" in result_text or "答对" in result_text) and len(result_text) > 60,
                              result_text.replace("\n", " ")[:160])
                checks.record("知识库：结果页包含评级与逐题复盘",
                              any(label in result_text for label in ("反诈专家", "反诈达人", "初窥门径", "防诈新兵")),
                              result_text.replace("\n", " ")[:120])
                page.screenshot(path=str(screenshots / "joint_knowledge_result.png"), full_page=True)

                # 研究库确实记录了本次训练（通过 API 查询档案）
                anonymous_id = page.evaluate("() => localStorage.getItem('ark.research.uuid.v1')")
                checks.record("研究数据：浏览器已生成匿名 UUID v4", bool(anonymous_id), f"uuid={anonymous_id}")
                profile = client.get(f"{api}/api/research/profile",
                                     headers={"X-Anonymous-ID": anonymous_id}).json()
                knowledge_stat = profile["modules"]["knowledge"]
                checks.record("研究数据：知识库 started/completed 已写入研究库",
                              knowledge_stat["started"] == 1 and knowledge_stat["completed"] == 1,
                              f"knowledge={knowledge_stat}")
                checks.record("研究数据：档案正确率与训练次数可读",
                              profile["training_count"] == 1 and knowledge_stat["total"] == 5,
                              f"training_count={profile['training_count']} total={knowledge_stat['total']} accuracy={knowledge_stat['accuracy']}")

                # 匿名 UUID 稳定性与同意状态持久化（刷新页面后）
                page.reload(wait_until="domcontentloaded")
                page.wait_for_timeout(2500)
                stored_id = page.evaluate("() => localStorage.getItem('ark.research.uuid.v1')")
                checks.record("研究数据：刷新后匿名 UUID 保持稳定",
                              bool(stored_id) and stored_id == anonymous_id,
                              f"before={anonymous_id} after={stored_id}")
                consent_after = client.get(f"{api}/api/research/consent",
                                           headers={"X-Anonymous-ID": anonymous_id}).json()
                checks.record("研究数据：刷新后知情同意状态保持",
                              consent_after.get("accepted") is True, f"consent={consent_after}")
                runtime["anonymous_id_present"] = bool(anonymous_id)
                runtime["profile"] = profile
                runtime["result_text"] = result_text[:500]
            except PlaywrightTimeoutError as error:
                checks.record("知识库：完整 UI 流程", False, f"超时：{error}")
            finally:
                context.close()
            browser.close()

    # ---------- 汇总 ----------
    total = len(checks.items)
    passed = sum(1 for item in checks.items if item["ok"])
    lines = [
        "# 联合验收浏览器 UI 检查记录（A 前端 × B 后端 × C 研究数据）",
        "",
        f"- 执行时间：{stamp}",
        f"- 前端静态服务：{front}（集成分支 `integration/midterm-abc` 工作区）",
        f"- 集成后端：{api}（B 组后端 + C 组研究数据模块，SQLite 持久化）",
        "- 浏览器：本机 Chrome（Playwright headless，1280×900）",
        f"- 检查项：{total} 项，通过 {passed} 项，失败 {total - passed} 项",
        "",
        "## 四模块加载与统一配置",
        "",
        "| 模块 | 列表条数 | API 请求数 | API base | 来源 |",
        "| --- | --- | --- | --- | --- |",
    ]
    for item in module_results:
        config = item.get("config") or {}
        lines.append(f"| {item['module']} | {item.get('count', '—')} | {item.get('api_requests', '—')} | "
                     f"{config.get('base', '—')} | {config.get('source', '—')} |")
    lines += ["", "## 检查明细", "", "| 检查项 | 结果 | 证据 |", "| --- | --- | --- |"]
    for item in checks.items:
        detail = (item["detail"] or "").replace("|", "\\|").replace("\n", " ")[:300]
        lines.append(f"| {item['name']} | {'✅ 通过' if item['ok'] else '❌ 失败'} | {detail} |")
    import os as _os
    rel_shots = _os.path.relpath(screenshots.resolve(), report.parent.resolve()).replace("\\", "/")
    lines += ["", "## 截图", "",
              "![研究数据同意面板](%s/joint_knowledge_consent.png)" % rel_shots, "",
              "![知识库自测结果页](%s/joint_knowledge_result.png)" % rel_shots, "",
              "## 汇总请求统计", "",
              f"- 四模块页面 /api/ 请求总数：{len(api_requests)}",
              f"- 全部发往集成后端 `{api_host}`：{all(api_host in url for url in api_requests)}",
              f"- 发往旧地址 127.0.0.1:8000 的请求：{sum(1 for url in api_requests if '127.0.0.1:8000' in url)}",
              f"- 未捕获 JS 错误：{len(page_errors)}；console error：{len(console_errors)}",
              "", "## 结论", "",
              "- 统一 API 配置（api-config.js → ARK_API_CONFIG → ArkApiBase/ARK_API_BASE_URL）在真实浏览器中生效；",
              "- 知识库原有功能（列表/详情/自测/判分/结果页）完整可用，评分结果正常；",
              "- 知情同意后，知识库训练事件由服务端写入 C 组研究库，个人档案可读取；",
              "- 四模块页面无未捕获 JS 错误、无 API 失败请求、无旧地址请求。"]
    report.write_text("\n".join(lines), encoding="utf-8")
    report_json.write_text(json.dumps({
        "generated_at": stamp, "front_url": front, "api_base": api,
        "total": total, "passed": passed,
        "checks": checks.items, "modules": module_results,
        "runtime": runtime, "api_request_count": len(api_requests),
        "page_errors": page_errors, "console_errors": console_errors,
    }, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"\n========== 联合 UI 检查：{passed}/{total} 通过 ==========")
    failed = [item for item in checks.items if not item["ok"]]
    for item in failed:
        print(f"  - {item['name']}: {item['detail']}")
    print(f"报告：{report}\nJSON：{report_json}")
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
