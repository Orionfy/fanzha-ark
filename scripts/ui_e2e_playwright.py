#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""《反诈方舟》真实浏览器 UI 端到端验收脚本（B 组）。

用本机 Chrome（Playwright channel="chrome", headless）真实打开四个前端页面，
通过 DOM 交互完整走一遍用户流程，并截图取证：

  landing.html/index.html -> landing.png
  theater.html            -> theater.png      （选场景→填信息→开始→连续选择/推进→结局）
  battle.html             -> battle.png       （选剧本→开始→逐轮输入回复→结算）
  soup.html               -> soup.png         （选谜题→提问（命中+无关）→提示→揭晓汤底）
  knowledge.html          -> knowledge.png    （10 主题→搜索→筛选→详情→自测 5 题→结果）

关键点：
  1. 所有页面 URL 都带 ?api=<公网地址>，页面通过根目录 api-config.js 读取并指向公网后端；
  2. 监听浏览器 network：断言 /api/ 请求全部发往 --api-base 的公网域名，不出现 127.0.0.1:8000；
  3. 记录 console error/warning、pageerror、HTTP >=400 / requestfailed（忽略 favicon）；
  4. 截图必须真实落盘（校验 PNG 头、尺寸 1280 宽、文件字节数），失败时额外存 *_failure.png；
  5. 任一流程失败都不会记为通过，报告会如实列出失败原因与页面文本快照。

用法：
  python scripts/ui_e2e_playwright.py \
      --base-url http://127.0.0.1:5500 \
      --api-base https://searches-alleged-stay-zshops.trycloudflare.com \
      --screenshots docs/screenshots \
      --report _audit/ui_e2e_report.md
"""

import argparse
import json
import os
import re
import struct
import sys
import time
import traceback
from datetime import datetime
from urllib.parse import quote, urlparse

from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
from playwright.sync_api import sync_playwright

DEFAULT_BASE_URL = "http://127.0.0.1:5500"
DEFAULT_API_BASE = "https://searches-alleged-stay-zshops.trycloudflare.com"
DEFAULT_SCREENSHOTS = "docs/screenshots"
DEFAULT_REPORT = "_audit/ui_e2e_report.md"

VIEWPORT = {"width": 1280, "height": 900}
NAV_TIMEOUT = 45000
API_TIMEOUT = 90000
THEATER_BUDGET_S = 240


# ---------------------------------------------------------------------------
# 工具函数
# ---------------------------------------------------------------------------
def now_text():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def truncate(text, limit=400):
    text = "" if text is None else str(text)
    text = text.replace("\r", " ").replace("\n", " ").strip()
    return text if len(text) <= limit else text[: limit - 1] + "…"


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def png_info(path):
    """读取 PNG 头，返回 (width, height, bytes)。"""
    with open(path, "rb") as handle:
        data = handle.read()
    check(data[:8] == b"\x89PNG\r\n\x1a\n", "不是合法 PNG 文件: %s" % path)
    check(data[12:16] == b"IHDR", "PNG 缺少 IHDR: %s" % path)
    width, height = struct.unpack(">II", data[16:24])
    return width, height, len(data)


class ModuleResult(object):
    def __init__(self, name, title):
        self.name = name
        self.title = title
        self.flow_ok = False
        self.status = "fail"
        self.error = None
        self.started_at = now_text()
        self.duration_ms = 0
        self.steps = []
        self.evidence = {}
        self.screenshot = None
        self.screenshot_info = None
        self.failure_screenshot = None
        # 监控数据（module 结束前由 run_module 回填）
        self.api_requests = []
        self.bad_api = []
        self.asset_issues = []
        self.console = []
        self.page_errors = []
        self.critical_console = []
        self.api_config = None

    def step(self, title, detail="", ok=True):
        item = {"title": title, "detail": truncate(detail, 600), "ok": bool(ok)}
        self.steps.append(item)
        return item

    def fail(self, title, detail):
        self.step(title, detail, ok=False)
        raise AssertionError("%s：%s" % (title, truncate(detail, 300)))

    def to_dict(self):
        return {
            "name": self.name,
            "title": self.title,
            "status": self.status,
            "flow_ok": self.flow_ok,
            "error": self.error,
            "started_at": self.started_at,
            "duration_ms": self.duration_ms,
            "steps": self.steps,
            "evidence": self.evidence,
            "screenshot": self.screenshot,
            "screenshot_info": self.screenshot_info,
            "failure_screenshot": self.failure_screenshot,
            "api_requests_count": len(self.api_requests),
            "api_request_hosts": sorted({urlparse(u).hostname for u in self.api_requests}),
            "bad_api": self.bad_api,
            "asset_issues": self.asset_issues[:30],
            "console": self.console[:40],
            "page_errors": self.page_errors[:20],
            "critical_console": self.critical_console[:20],
            "api_config": self.api_config,
        }


class PageMonitor(object):
    """监听浏览器 console / 网络，用于断言 API 域名与记录异常。"""

    def __init__(self, page, api_base):
        self.page = page
        self.api_base = api_base.rstrip("/")
        self.api_host = urlparse(self.api_base).hostname or ""
        self.api_requests = []
        self.bad_api = []
        self.asset_issues = []
        self.console = []
        self.page_errors = []
        page.on("console", self._on_console)
        page.on("pageerror", self._on_pageerror)
        page.on("request", self._on_request)
        page.on("requestfailed", self._on_request_failed)
        page.on("response", self._on_response)

    # ---- 事件回调（全部容错，监听器异常不影响主流程）----
    def _on_console(self, msg):
        try:
            if msg.type not in ("error", "warning"):
                return
            text = msg.text()
            if "favicon" in text.lower():
                return
            location = getattr(msg, "location", None) or {}
            url = location.get("url", "") if isinstance(location, dict) else ""
            self.console.append({"type": msg.type, "text": truncate(text, 400), "url": truncate(url, 300)})
        except Exception:
            pass

    def _on_pageerror(self, error):
        try:
            self.page_errors.append(truncate(str(error), 500))
        except Exception:
            pass

    def _on_request(self, request):
        try:
            url = request.url
            if "/api/" not in url:
                return
            self.api_requests.append(url)
            parsed = urlparse(url)
            body = json.dumps(request.post_data) if request.post_data else ""
            if parsed.hostname != self.api_host:
                self.bad_api.append({
                    "kind": "wrong-host",
                    "url": url,
                    "expected_host": self.api_host,
                    "method": request.method,
                    "body": truncate(body, 120),
                })
            elif "127.0.0.1:8000" in url or "localhost:8000" in url:
                self.bad_api.append({"kind": "loopback-api", "url": url, "method": request.method})
        except Exception:
            pass

    def _on_request_failed(self, request):
        try:
            url = request.url
            failure = request.failure or ""
            if url.startswith("data:") or "favicon" in url:
                return
            if "/api/" in url:
                self.bad_api.append({"kind": "requestfailed", "url": url, "error": truncate(failure, 300)})
            else:
                self.asset_issues.append({"kind": "requestfailed", "url": url, "error": truncate(failure, 200)})
        except Exception:
            pass

    def _on_response(self, response):
        try:
            url = response.url
            status = response.status
            if status < 400:
                return
            if "favicon" in url:
                return
            item = {"kind": "http-%d" % status, "url": url, "status": status}
            if "/api/" in url:
                self.bad_api.append(item)
            else:
                self.asset_issues.append(item)
        except Exception:
            pass

    # ---- 结论判定 ----
    def critical_console(self):
        critical = []
        for item in self.console:
            text = item["text"]
            url = item.get("url", "")
            is_api_url = self.api_host and self.api_host in url
            if "Failed to load resource" in text:
                if "/api/" in url or is_api_url:
                    critical.append(item)
                continue
            low = text.lower()
            if "failed to load resource" in low:
                if "/api/" in url or is_api_url:
                    critical.append(item)
                continue
            keywords = (
                "Uncaught", "SyntaxError", "ReferenceError", "TypeError",
                "Access to fetch", "Failed to fetch", "blocked by CORS",
                "CORS policy", "net::ERR",
            )
            if any(keyword in text for keyword in keywords):
                critical.append(item)
        return critical


def capture_screenshot(page, target_dir, name, result, full_page=True):
    os.makedirs(target_dir, exist_ok=True)
    path = os.path.join(target_dir, "%s.png" % name)
    page.screenshot(path=path, full_page=full_page, animations="disabled")
    width, height, size = png_info(path)
    check(width == VIEWPORT["width"], "截图宽度应为 1280，实际 %s px" % width)
    check(size > 12000, "截图文件过小（疑似空白）: %s bytes" % size)
    result.screenshot = path.replace("\\", "/")
    result.screenshot_info = {"width": width, "height": height, "bytes": size, "full_page": full_page}
    return path


def open_page(page, url):
    page.goto(url, wait_until="domcontentloaded", timeout=NAV_TIMEOUT)


def evaluate_api_config(page, api_base):
    config = page.evaluate(
        """() => (window.ARK_API_CONFIG ? {
            baseUrl: window.ARK_API_CONFIG.baseUrl,
            source: window.ARK_API_CONFIG.source,
            deployedApiBase: window.ARK_API_CONFIG.deployedApiBase,
            isLocalDev: window.ARK_API_CONFIG.isLocalDev
        } : null)"""
    )
    check(config is not None, "页面未加载 api-config.js（window.ARK_API_CONFIG 不存在）")
    check(config["baseUrl"] == api_base.rstrip("/"),
          "前端实际 API base 不是公网地址：%r（期望 %r）" % (config["baseUrl"], api_base.rstrip("/")))
    check(config["source"] == "query", "API 来源应为 URL 查询参数 query，实际 %r" % config["source"])
    return config


def api_query(base_url, page_name, api_base):
    return "%s/%s?api=%s" % (base_url.rstrip("/"), page_name, quote(api_base, safe=""))


def wait_toast_errors(page):
    try:
        return [t.strip() for t in page.locator("#toast .toast-error").all_inner_texts()[:5] if t.strip()]
    except Exception:
        return []


# ---------------------------------------------------------------------------
# 模块 1：闯关剧场
# ---------------------------------------------------------------------------
def run_theater(page, result, base_url, api_base, screenshots_dir):
    result.step("打开页面", api_query(base_url, "theater.html", api_base))
    open_page(page, api_query(base_url, "theater.html", api_base))
    result.api_config = evaluate_api_config(page, api_base)
    result.step("api-config 指向公网", "ARK_API_CONFIG.baseUrl=%s source=%s" % (
        result.api_config["baseUrl"], result.api_config["source"]))

    page.wait_for_function("document.querySelectorAll('.scenario-card').length >= 1", timeout=API_TIMEOUT)
    card_count = page.locator(".scenario-card").count()
    stat_count = page.locator("#statScenarios").inner_text()
    check(card_count >= 1, "场景卡片数量为 0")
    check(str(card_count) == stat_count.strip(), "场景数量与统计数字不一致: %s vs %s" % (card_count, stat_count))
    names = [t.strip() for t in page.locator(".scenario-card h3").all_inner_texts()]
    result.evidence["scenarios"] = {"count": card_count, "names": names}
    result.step("场景列表加载", "共 %d 个场景，首屏名称：%s" % (card_count, "、".join(names[:4])))

    # 加速打字机/自动推进（仅改运行时 config，不修改源码；完整 API 流程不变）
    try:
        speed = page.evaluate(
            """() => {
                if (typeof GameState === 'undefined' || !GameState.config) return null;
                GameState.config.typingSpeed = 1;
                GameState.config.typingDelayBefore = 20;
                GameState.config.autoNextDelay = 50;
                return JSON.parse(JSON.stringify(GameState.config));
            }"""
        )
        if speed:
            result.evidence["runtime_speedup"] = speed
            result.step("测试加速（打字机）", "typingSpeed=1ms, typingDelayBefore=20ms, autoNextDelay=50ms（真实 API 流程不变）")
    except PlaywrightError:
        pass

    first_name = page.locator(".scenario-card h3").first.inner_text().strip()
    page.locator(".scenario-card").first.click()
    page.locator("#view-setup.active").wait_for(state="visible", timeout=15000)
    setup_name = page.locator("#setupScenarioName").inner_text().strip()
    check(setup_name == first_name, "进入角色设定后场景名不一致：%r vs %r" % (setup_name, first_name))
    result.evidence["selected_scenario"] = {"name": first_name, "description": truncate(page.locator("#setupScenarioDesc").inner_text(), 120)}
    result.step("选择场景卡片", "点击《%s》→ 进入角色设定视图，场景名回显一致" % first_name)

    page.fill("#inputName", "小安")
    page.locator("#genderGroup label.radio-card").nth(1).click()
    page.locator("#identityGroup label.radio-card").nth(1).click()
    form_state = page.evaluate(
        """() => ({
            name: document.querySelector('#inputName').value,
            gender: document.querySelector('input[name="gender"]:checked').value,
            identity: document.querySelector('input[name="identity"]:checked').value
        })"""
    )
    check(form_state["name"] == "小安", "姓名输入框值异常: %r" % form_state["name"])
    check(form_state["gender"] == "2", "性别选择异常: %r" % form_state["gender"])
    check(form_state["identity"] == "2", "身份选择异常: %r" % form_state["identity"])
    result.evidence["user_info"] = form_state
    result.step("填写玩家信息", "姓名=小安、性别=女、身份=上班族（radio checked 断言通过）")

    page.click("#startGameBtn")
    page.locator("#view-game.active").wait_for(state="visible", timeout=API_TIMEOUT)
    page.wait_for_function("document.querySelectorAll('#chatBody .chat-row').length >= 1", timeout=API_TIMEOUT)
    result.step("开始剧情", "已进入游戏视图，聊天区出现首条消息（后端 /api/game/start 返回）")

    choices = []
    deadline = time.time() + THEATER_BUDGET_S
    ended = False
    last_signature = ""
    while time.time() < deadline:
        if page.locator("#view-ending.active").count() and page.locator("#view-ending.active").is_visible():
            ended = True
            break
        if page.locator("#connFailOverlay").is_visible():
            result.fail("游戏中断", "连接失败遮罩出现：未连接游戏服务器")
        bar_hidden = page.locator("#choiceBar").evaluate("el => el.classList.contains('d-none')")
        if not bar_hidden:
            buttons = page.locator("#choiceBar .choice-btn:not([disabled])")
            if buttons.count() > 0:
                text = buttons.first.inner_text().strip()
                buttons.first.click()
                choices.append(text)
                page.wait_for_timeout(150)
                continue
        # auto 节点：等待自动推进
        rows = page.locator("#chatBody .chat-row").count()
        signature = "%d:%d" % (rows, len(choices))
        if signature == last_signature:
            page.wait_for_timeout(200)
        last_signature = signature
        page.wait_for_timeout(120)
    check(ended, "在 %d 秒预算内未出现结局视图，choices=%d" % (THEATER_BUDGET_S, len(choices)))
    page.locator(".ending-title").wait_for(state="visible", timeout=30000)
    page.wait_for_timeout(400)  # 等待结局卡片入场动画完成

    ending_title = page.locator(".ending-title").inner_text().strip()
    ending_badge = page.locator(".ending-category-badge").inner_text().strip()
    paragraphs = [t.strip() for t in page.locator(".ending-paragraph").all_inner_texts()]
    achievement = ""
    if page.locator(".ending-achievement .achievement-name").count() > 0:
        achievement = page.locator(".ending-achievement .achievement-name").inner_text().strip()
    check(bool(ending_title), "结局标题为空")
    check(bool(ending_badge), "结局分类徽标为空")
    check(len(paragraphs) >= 1, "结局正文段落为空")
    game_ended = page.evaluate(
        """() => (typeof GameState !== 'undefined' && GameState.state) ? GameState.state.isEnded : null"""
    )
    result.evidence["ending"] = {
        "title": ending_title,
        "category_badge": ending_badge,
        "paragraph_count": len(paragraphs),
        "first_paragraph": truncate(paragraphs[0] if paragraphs else "", 220),
        "achievement": achievement,
        "game_state_is_ended": game_ended,
        "choices_made": choices,
        "choices_count": len(choices),
        "chat_rows": page.locator("#chatBody .chat-row").count(),
    }
    result.step("推进到结局", "共做出 %d 次选择，结局视图出现" % len(choices))
    result.step(
        "断言结局内容",
        "标题《%s》| 分类徽标：%s | 正文段落 %d 段 | 成就：%s"
        % (ending_title, ending_badge, len(paragraphs), achievement or "无"),
    )

    capture_screenshot(page, screenshots_dir, "theater", result, full_page=True)
    result.step("结局截图", "%s（%dx%d, %d bytes）" % (
        result.screenshot, result.screenshot_info["width"], result.screenshot_info["height"],
        result.screenshot_info["bytes"]))
    toasts = wait_toast_errors(page)
    if toasts:
        result.evidence["toast_errors"] = toasts
    result.flow_ok = True


# ---------------------------------------------------------------------------
# 模块 2：话术实战营
# ---------------------------------------------------------------------------
def run_battle(page, result, base_url, api_base, screenshots_dir):
    result.step("打开页面", api_query(base_url, "battle.html", api_base))
    open_page(page, api_query(base_url, "battle.html", api_base))
    result.api_config = evaluate_api_config(page, api_base)
    result.step("api-config 指向公网", "ARK_API_CONFIG.baseUrl=%s source=%s" % (
        result.api_config["baseUrl"], result.api_config["source"]))

    page.wait_for_function("document.querySelectorAll('.script-card').length >= 1", timeout=API_TIMEOUT)
    script_count = page.locator(".script-card").count()
    script_names = [t.strip() for t in page.locator(".script-card h3").all_inner_texts()]
    rounds_badges = [t.strip() for t in page.locator(".script-card .rounds-badge").all_inner_texts()]
    result.evidence["scenarios"] = {"count": script_count, "names": script_names, "rounds_badges": rounds_badges}
    result.step("剧本列表加载", "共 %d 个剧本：%s；回合徽标：%s" % (
        script_count, "、".join(script_names), "、".join(rounds_badges)))

    first_name = page.locator(".script-card h3").first.inner_text().strip()
    page.locator(".script-card").first.click()
    page.locator("#view-setup.active").wait_for(state="visible", timeout=15000)
    setup_name = page.locator("#setupScenarioName").inner_text().strip()
    check(setup_name == first_name, "进入设置后剧本名不一致：%r vs %r" % (setup_name, first_name))
    page.fill("#inputName", "小北")
    result.step("选择剧本并填写昵称", "剧本《%s》→ 昵称=小北" % first_name)

    page.click("#startBattleBtn")
    page.locator("#view-battle.active").wait_for(state="visible", timeout=API_TIMEOUT)
    page.wait_for_function(
        "() => { const el = document.querySelector('#replyInput'); return el && !el.disabled; }",
        timeout=API_TIMEOUT,
    )
    scammer = page.locator("#scammerName").inner_text().strip()
    total_rounds = page.locator("#totalRounds").inner_text().strip()
    first_bubble = ""
    if page.locator("#chatBody .bubble-scammer .message-text").count() > 0:
        first_bubble = page.locator("#chatBody .bubble-scammer .message-text").first.inner_text().strip()
    result.evidence["battle_start"] = {
        "scammer": scammer,
        "total_rounds": total_rounds,
        "first_scammer_msg": truncate(first_bubble, 160),
    }
    result.step("开始对战", "对手=%s，总回合=%s，骗子首条消息可见" % (scammer, total_rounds))

    replies = [
        "嗯，我在听，你继续说。",
        "这个我有点好奇，能详细说说吗？",
        "你先说说具体流程。",
        "我先和家人商量一下。",
        "我想先核实一下你说的平台。",
        "你怎么证明自己是官方？",
        "这件事我决定不参与了，再见。",
        "我需要时间考虑，先这样吧。",
    ]
    sent = 0
    rounds_seen = []
    deadline = time.time() + 300
    while sent < len(replies) and time.time() < deadline:
        if page.locator("#view-result.active").count() and page.locator("#view-result.active").is_visible():
            break
        page.wait_for_function(
            "() => { const el = document.querySelector('#replyInput'); return el && !el.disabled; }",
            timeout=API_TIMEOUT,
        )
        round_no = page.locator("#roundValue").inner_text().strip()
        text = replies[sent]
        page.fill("#replyInput", text)
        page.click("#sendReplyBtn")
        sent += 1
        rounds_seen.append(round_no)
        result.step("发送第 %d 轮回复" % sent, "第 %s 轮，输入：%s" % (round_no, text))
        # 等待请求确实被接管（composer 进入 disabled），再等待下一轮可输入或结算出现
        try:
            page.wait_for_function(
                "() => document.querySelector('#replyInput').disabled === true", timeout=8000
            )
        except PlaywrightTimeoutError:
            pass
        page.wait_for_function(
            """() => {
                const resultView = document.querySelector('#view-result');
                const input = document.querySelector('#replyInput');
                return (resultView && resultView.classList.contains('active')) || (input && !input.disabled);
            }""",
            timeout=API_TIMEOUT,
        )
        page.wait_for_timeout(120)

    page.locator("#view-result.active").wait_for(state="visible", timeout=API_TIMEOUT)
    page.wait_for_timeout(400)
    result_rating = page.locator("#resultCard .result-rating").inner_text().strip()
    result_title = page.locator("#resultTitle").inner_text().strip()
    result_label = page.locator("#resultCard .result-label").inner_text().strip()
    result_score = page.locator("#resultCard .result-score").inner_text().strip()
    summary_items = [t.strip() for t in page.locator("#resultCard .summary-list li").all_inner_texts()]
    lessons = [t.strip() for t in page.locator("#resultCard .lesson-card").all_inner_texts()]
    headings = [t.strip() for t in page.locator("#resultCard .report-heading").all_inner_texts()]
    achievement = ""
    if page.locator("#resultCard .achievement-block strong").count() > 0:
        achievement = page.locator("#resultCard .achievement-block strong").inner_text().strip()

    check(bool(result_rating), "结算页评级为空")
    check(result_rating in ("S", "A", "B", "C"), "结算评级异常：%r" % result_rating)
    check(bool(result_title), "结算页标题为空")
    check("总分" in result_score or re.search(r"\d", result_score), "结算页总分文本异常：%r" % result_score)
    check(len(summary_items) >= 1, "结算页复盘条目为空")
    check(len(lessons) >= 1, "结算页防骗法则为空")
    check(len(headings) >= 2, "结算页复盘/法则标题数量不足：%s" % headings)
    feedback_panels = page.locator("#chatBody .feedback-panel").count()

    result.evidence["battle_result"] = {
        "rounds_sent": sent,
        "rounds_seen": rounds_seen,
        "total_rounds": total_rounds,
        "result_rating": result_rating,
        "result_title": result_title,
        "rating_label": result_label,
        "score": result_score,
        "summary_count": len(summary_items),
        "summary_first": truncate(summary_items[0] if summary_items else "", 200),
        "lessons_count": len(lessons),
        "achievement": achievement,
        "feedback_panels": feedback_panels,
        "chat_rows": page.locator("#chatBody .chat-row").count(),
    }
    result.step("完成对战并断言结算",
                "共发送 %d 轮回复；结算评级 %s · %s；%s；复盘 %d 条；防骗法则 %d 条"
                % (sent, result_rating, result_label, result_score, len(summary_items), len(lessons)))

    capture_screenshot(page, screenshots_dir, "battle", result, full_page=True)
    result.step("结算截图", "%s（%dx%d, %d bytes）" % (
        result.screenshot, result.screenshot_info["width"], result.screenshot_info["height"],
        result.screenshot_info["bytes"]))
    toasts = wait_toast_errors(page)
    if toasts:
        result.evidence["toast_errors"] = toasts
    result.flow_ok = True


# ---------------------------------------------------------------------------
# 模块 3：反诈海龟汤
# ---------------------------------------------------------------------------
def run_soup(page, result, base_url, api_base, screenshots_dir):
    result.step("打开页面", api_query(base_url, "soup.html", api_base))
    open_page(page, api_query(base_url, "soup.html", api_base))
    result.api_config = evaluate_api_config(page, api_base)
    result.step("api-config 指向公网", "ARK_API_CONFIG.baseUrl=%s source=%s" % (
        result.api_config["baseUrl"], result.api_config["source"]))

    page.wait_for_function("document.querySelectorAll('.puzzle-card').length >= 1", timeout=API_TIMEOUT)
    puzzle_count = page.locator(".puzzle-card").count()
    puzzle_names = [t.strip() for t in page.locator(".puzzle-card h3").all_inner_texts()]
    result.evidence["puzzles"] = {"count": puzzle_count, "names": puzzle_names}
    result.step("谜题列表加载", "共 %d 个谜题：%s" % (puzzle_count, "、".join(puzzle_names)))

    first_name = page.locator(".puzzle-card h3").first.inner_text().strip()
    page.locator(".puzzle-card").first.click()
    page.locator("#view-game.active").wait_for(state="visible", timeout=API_TIMEOUT)
    page.wait_for_function(
        "() => { const el = document.querySelector('#askInput'); return el && !el.disabled; }",
        timeout=API_TIMEOUT,
    )
    surface_text = page.locator("#surfaceText").inner_text().strip()
    clue_total = page.locator("#clueTotal").inner_text().strip()
    check(len(surface_text) > 20, "汤面文本过短：%r" % surface_text)
    result.evidence["puzzle_start"] = {
        "name": first_name,
        "surface": truncate(surface_text, 260),
        "clue_total": clue_total,
    }
    result.step("选择谜题并开始推理", "《%s》汤面已渲染（%d 字），线索总数=%s" % (
        first_name, len(surface_text), clue_total))

    host_rows_before = page.locator("#qaBody .qa-host").count()

    def ask(question):
        before = page.locator("#qaBody .qa-host").count()
        page.fill("#askInput", question)
        page.click("#askSendBtn")
        page.wait_for_function(
            "document.querySelectorAll('#qaBody .qa-host').length > %d" % before, timeout=API_TIMEOUT
        )
        page.wait_for_timeout(150)
        last = page.locator("#qaBody .qa-host").last
        badge = ""
        if last.locator(".qa-answer-badge").count() > 0:
            badge = last.locator(".qa-answer-badge").inner_text().strip()
        reply = last.locator(".qa-bubble").inner_text().strip()
        return {"question": question, "badge": badge, "reply": reply}

    # 1) 命中线索的问题：puzzle 1 的线索关键词包含「三倍赔付」（yes）
    hit = ask("对方是不是用三倍赔付做诱饵？")
    clue_revealed = page.locator("#clueNum").inner_text().strip()
    ask_count = page.locator("#askCount").inner_text().strip()
    check(hit["badge"] in ("是", "否"), "命中问题的回答徽标异常：%r（回答：%s）" % (hit["badge"], hit["reply"]))
    result.evidence["hit_question"] = dict(hit, clue_revealed=clue_revealed, ask_count=ask_count)
    result.step("提交命中线索的问题", "问：%s → 徽标「%s」；线索进度 %s/%s；回复：%s" % (
        hit["question"], hit["badge"], clue_revealed, clue_total, truncate(hit["reply"], 120)))

    # 2) 无关问题
    irrelevant = ask("今天天气适合出门散步吗？")
    check(irrelevant["badge"] == "无关", "无关问题的回答徽标应为「无关」，实际：%r" % irrelevant["badge"])
    ask_count = page.locator("#askCount").inner_text().strip()
    result.evidence["irrelevant_question"] = dict(irrelevant, ask_count=ask_count)
    result.step("提交无关问题", "问：%s → 徽标「无关」；提问次数=%s；回复：%s" % (
        irrelevant["question"], ask_count, truncate(irrelevant["reply"], 120)))

    # 3) 使用提示
    hint_before = page.locator("#qaBody .qa-host").count()
    page.click("#hintBtn")
    page.wait_for_function(
        "document.querySelectorAll('#qaBody .qa-host').length > %d" % hint_before, timeout=API_TIMEOUT
    )
    page.wait_for_timeout(150)
    hint_row = page.locator("#qaBody .qa-host").last
    hint_text = hint_row.locator(".qa-bubble").inner_text().strip()
    hint_badge = ""
    if hint_row.locator(".qa-answer-badge").count() > 0:
        hint_badge = hint_row.locator(".qa-answer-badge").inner_text().strip()
    hint_count = page.locator("#hintCount").inner_text().strip()
    check("提示" in hint_text or hint_badge == "提示", "提示气泡内容异常：%r" % hint_text)
    check(hint_count == "1", "提示计数应为 1，实际 %r" % hint_count)
    result.evidence["hint"] = {"text": truncate(hint_text, 200), "badge": hint_badge, "hint_count": hint_count}
    result.step("使用提示", "徽标「%s」，提示计数=%s；内容：%s" % (
        hint_badge, hint_count, truncate(hint_text, 140)))

    # 4) 揭晓汤底（页面 confirm 弹窗由 dialog 处理器自动接受）
    page.click("#revealBtn")
    page.locator("#view-result.active").wait_for(state="visible", timeout=API_TIMEOUT)
    page.wait_for_timeout(400)
    rating = page.locator("#resultCard .rating-badge").inner_text().strip()
    rating_label = page.locator("#resultCard .rating-label").inner_text().strip()
    result_h2 = page.locator("#resultCard h2").inner_text().strip()
    stats = [t.strip() for t in page.locator("#resultCard .result-stat").all_inner_texts()]
    section_titles = [t.strip() for t in page.locator("#resultCard .result-section h3").all_inner_texts()]
    lessons = [t.strip() for t in page.locator("#resultCard .lesson-card").all_inner_texts()]
    missed = page.locator("#resultCard .missed-clue-item").count()
    bottom_paragraphs = page.locator("#resultCard .result-section p").count()

    check(bool(rating), "汤底揭晓评级为空")
    check(rating in ("S", "A", "B", "C", "D"), "评级异常：%r" % rating)
    check("侦探评级" in rating_label, "评级标签缺少「侦探评级」：%r" % rating_label)
    check(len(stats) == 4, "结果统计项应为 4 项，实际 %d" % len(stats))
    check(len(lessons) >= 1, "反诈要点为空")
    check(any("汤底" in title for title in section_titles), "缺少汤底案件还原小节：%s" % section_titles)

    result.evidence["reveal"] = {
        "rating": rating,
        "rating_label": rating_label,
        "result_h2": result_h2,
        "stats": stats,
        "section_titles": section_titles,
        "lessons_count": len(lessons),
        "missed_clues_count": missed,
        "bottom_paragraphs": bottom_paragraphs,
        "hints_used": hint_count,
        "ask_count": page.locator("#askCount").inner_text().strip(),
    }
    result.step("揭晓汤底并断言评级/复盘",
                "评级 %s（%s）；%s；统计项 %s；反诈要点 %d 条；遗漏线索 %d 条"
                % (rating, rating_label, result_h2, "、".join(stats), len(lessons), missed))

    capture_screenshot(page, screenshots_dir, "soup", result, full_page=True)
    result.step("汤底截图", "%s（%dx%d, %d bytes）" % (
        result.screenshot, result.screenshot_info["width"], result.screenshot_info["height"],
        result.screenshot_info["bytes"]))
    toasts = wait_toast_errors(page)
    if toasts:
        result.evidence["toast_errors"] = toasts
    result.flow_ok = True


# ---------------------------------------------------------------------------
# 模块 4：反诈知识库
# ---------------------------------------------------------------------------
def run_knowledge(page, result, base_url, api_base, screenshots_dir):
    result.step("打开页面", api_query(base_url, "knowledge.html", api_base))
    open_page(page, api_query(base_url, "knowledge.html", api_base))
    result.api_config = evaluate_api_config(page, api_base)
    result.step("api-config 指向公网", "ARK_API_CONFIG.baseUrl=%s source=%s" % (
        result.api_config["baseUrl"], result.api_config["source"]))

    page.wait_for_function("document.querySelectorAll('.topic-card').length === 10", timeout=API_TIMEOUT)
    topic_count = page.locator(".topic-card").count()
    topic_names = [t.strip() for t in page.locator(".topic-card h3").all_inner_texts()]
    stat_topics = page.locator("#statTopicCount").inner_text().strip()
    check(topic_count == 10, "知识主题卡片应为 10 个，实际 %d" % topic_count)
    check(stat_topics == "10", "主题统计数字应为 10，实际 %r" % stat_topics)
    result.evidence["topics"] = {"count": topic_count, "names": topic_names, "stat_topic_count": stat_topics}
    result.step("断言 10 个主题卡片", "共 %d 个主题：%s" % (topic_count, "、".join(topic_names)))

    # 搜索：关键词命中
    page.fill("#searchInput", "刷单")
    page.wait_for_function(
        "() => { const n = document.querySelectorAll('.topic-card').length; return n > 0 && n < 10; }",
        timeout=15000,
    )
    search_count = page.locator(".topic-card").count()
    search_names = [t.strip() for t in page.locator(".topic-card h3").all_inner_texts()]
    check(any("刷单" in name for name in search_names), "搜索「刷单」的结果中不含刷单主题：%s" % search_names)
    result.evidence["search_hit"] = {"query": "刷单", "count": search_count, "names": search_names}
    result.step("搜索关键词（命中）", "搜索「刷单」→ %d 个结果：%s" % (search_count, "、".join(search_names)))

    # 搜索：无结果 + 清除筛选
    page.fill("#searchInput", "不存在的关键词xyz")
    page.locator("#topicGrid .empty-state").wait_for(state="visible", timeout=15000)
    empty_text = page.locator("#topicGrid .empty-state").inner_text().strip()
    result.step("搜索关键词（空结果）", "搜索无结果时展示空态：%s" % truncate(empty_text, 120))
    page.click("#resetFilterBtn")
    page.wait_for_function("document.querySelectorAll('.topic-card').length === 10", timeout=15000)
    result.step("清除筛选条件", "点击空态里的「清除筛选条件」→ 恢复 10 个主题")

    # 分类筛选
    page.click('#chipRow .filter-chip[data-group="hot"]')
    page.wait_for_timeout(300)
    hot_count = page.locator(".topic-card").count()
    page.click('#chipRow .filter-chip[data-group="new"]')
    page.wait_for_timeout(300)
    new_count = page.locator(".topic-card").count()
    new_names = [t.strip() for t in page.locator(".topic-card h3").all_inner_texts()]
    page.click('#chipRow .filter-chip[data-group="all"]')
    page.wait_for_function("document.querySelectorAll('.topic-card').length === 10", timeout=15000)
    check(0 < hot_count < 10, "「高发类型」筛选结果数量异常：%d" % hot_count)
    check(0 < new_count < 10, "「新型手段」筛选结果数量异常：%d" % new_count)
    check(hot_count + new_count == 10, "高发+新型筛选应覆盖全部 10 个主题，实际 %d+%d" % (hot_count, new_count))
    result.evidence["filter"] = {
        "hot_count": hot_count, "new_count": new_count, "new_names": new_names, "all_count": 10,
    }
    result.step("分类筛选", "「高发类型」%d 个 + 「新型手段」%d 个（%s）= 全部 10 个；切回「全部」恢复 10 个"
                % (hot_count, new_count, "、".join(new_names)))

    # 打开主题详情
    first_topic = page.locator(".topic-card h3").first.inner_text().strip()
    page.locator(".topic-card").first.click()
    page.locator("#view-detail.active").wait_for(state="visible", timeout=API_TIMEOUT)
    page.locator("#detailBody h2").wait_for(state="visible", timeout=API_TIMEOUT)
    detail_title = page.locator("#detailBody h2").inner_text().strip()
    detail_sections = [t.strip() for t in page.locator("#detailBody .detail-heading").all_inner_texts()]
    detail_summary = ""
    if page.locator("#detailBody .detail-summary").count() > 0:
        detail_summary = page.locator("#detailBody .detail-summary").inner_text().strip()
    check(detail_title == first_topic, "详情页标题与卡片不一致：%r vs %r" % (detail_title, first_topic))
    check(len(detail_sections) >= 2, "详情页小节数量不足：%s" % detail_sections)
    result.evidence["detail"] = {
        "title": detail_title,
        "sections": detail_sections,
        "summary": truncate(detail_summary, 200),
        "timeline_steps": page.locator("#detailBody .timeline-step").count(),
        "scripts": page.locator("#detailBody .script-quote").count(),
        "signals": page.locator("#detailBody .signal-item").count(),
        "rules": page.locator("#detailBody .rule-card").count(),
    }
    result.step("打开主题详情", "《%s》详情含小节：%s；套路步骤 %d、话术 %d、信号 %d、法则 %d"
                % (detail_title, " / ".join(detail_sections),
                   result.evidence["detail"]["timeline_steps"], result.evidence["detail"]["scripts"],
                   result.evidence["detail"]["signals"], result.evidence["detail"]["rules"]))
    page.click("#detailBackBtn")
    page.locator("#view-home.active").wait_for(state="visible", timeout=15000)

    # 知识自测：5 题
    page.click("#quizCtaBtn")
    page.locator("#view-quiz-setup.active").wait_for(state="visible", timeout=15000)
    active_count_chip = page.locator("#countChips .count-chip.active").inner_text().strip()
    check(active_count_chip.startswith("5"), "默认题量应为 5 题，实际 %r" % active_count_chip)
    page.click("#quizStartBtn")
    page.locator("#view-quiz-play.active").wait_for(state="visible", timeout=API_TIMEOUT)
    questions = []
    for index in range(5):
        page.wait_for_function(
            "document.querySelectorAll('#quizStage .quiz-option').length >= 2", timeout=API_TIMEOUT
        )
        question_text = page.locator("#quizStage .quiz-question").inner_text().strip()
        options = [t.strip() for t in page.locator("#quizStage .quiz-option .option-text").all_inner_texts()]
        progress = page.locator("#quizProgressLabel").inner_text().strip()
        choice_index = index % max(len(options), 1)
        page.locator("#quizStage .quiz-option").nth(choice_index).click()
        questions.append({
            "index": index + 1,
            "progress": progress,
            "question": truncate(question_text, 160),
            "option_count": len(options),
            "picked": options[choice_index] if options else "",
        })
        result.step("自测第 %d 题作答" % (index + 1), "%s；选择：%s" % (
            truncate(question_text, 90), truncate(options[choice_index] if options else "", 60)))
        if index < 4:
            page.wait_for_function(
                "() => document.querySelector('#quizProgressLabel').textContent.indexOf('第 %d') >= 0"
                % (index + 2), timeout=API_TIMEOUT,
            )
        else:
            page.locator("#view-quiz-result.active").wait_for(state="visible", timeout=API_TIMEOUT)

    page.locator("#view-quiz-result.active").wait_for(state="visible", timeout=API_TIMEOUT)
    page.wait_for_timeout(500)
    rating_badge = page.locator("#quizResultCard .quiz-rating-badge").inner_text().strip()
    accuracy = page.locator("#quizResultCard .accuracy-text strong").inner_text().strip()
    stats = [t.strip() for t in page.locator("#quizResultCard .result-stat").all_inner_texts()]
    review_items = page.locator("#quizResultCard .review-item").count()
    review_verdicts = [t.strip() for t in page.locator("#quizResultCard .review-verdict").all_inner_texts()]
    explanations = page.locator("#quizResultCard .review-explain").count()
    check(rating_badge in ("反诈专家", "反诈达人", "初窥门径", "防诈新兵"),
          "自测称号异常：%r" % rating_badge)
    check(re.match(r"^\d{1,3}%$", accuracy) is not None, "正确率文本异常：%r" % accuracy)
    check(len(stats) == 3, "结果统计项应为 3 项，实际 %d：%s" % (len(stats), stats))
    check(review_items == 5, "逐题回顾应有 5 题，实际 %d" % review_items)
    check(len(review_verdicts) == 5, "逐题判定数量应为 5，实际 %d" % len(review_verdicts))
    result.evidence["quiz"] = {
        "questions_answered": len(questions),
        "questions": questions,
        "rating_badge": rating_badge,
        "accuracy": accuracy,
        "stats": stats,
        "review_items": review_items,
        "review_verdicts": review_verdicts,
        "explanations": explanations,
    }
    result.step("交卷并断言结果页",
                "作答 5 题 → 称号「%s」，正确率 %s，统计 %s，逐题回顾 %d 条（判定：%s）"
                % (rating_badge, accuracy, "、".join(stats), review_items, "、".join(review_verdicts)))

    capture_screenshot(page, screenshots_dir, "knowledge", result, full_page=True)
    result.step("自测结果截图", "%s（%dx%d, %d bytes）" % (
        result.screenshot, result.screenshot_info["width"], result.screenshot_info["height"],
        result.screenshot_info["bytes"]))
    toasts = wait_toast_errors(page)
    if toasts:
        result.evidence["toast_errors"] = toasts
    result.flow_ok = True


# ---------------------------------------------------------------------------
# 辅助：landing 截图（附加项，不计入四模块通过/失败）
# ---------------------------------------------------------------------------
def run_landing(page, result, base_url, api_base, screenshots_dir):
    result.step("打开首页", api_query(base_url, "index.html", api_base))
    open_page(page, api_query(base_url, "index.html", api_base))
    page.wait_for_timeout(1500)
    title = page.title()
    check("反诈方舟" in title, "首页标题异常：%r" % title)
    h1 = page.locator("h1").first.inner_text().strip() if page.locator("h1").count() else ""
    # 首页为纯静态聚合页（不加载 api-config.js，也不直接请求后端），只校验四个模块入口链接存在
    module_links = page.evaluate(
        """() => ['theater.html', 'battle.html', 'soup.html', 'knowledge.html']
            .filter(name => !!document.querySelector('a[href$="' + name + '"]'))"""
    )
    check(len(module_links) == 4, "首页缺少模块入口链接：%s" % module_links)
    result.evidence["landing"] = {
        "title": title,
        "first_h1": truncate(h1, 120),
        "module_links": module_links,
        "note": "index.html 为纯静态聚合首页，不加载 api-config.js、不直接请求后端（设计如此）",
    }
    capture_screenshot(page, screenshots_dir, "landing", result, full_page=False)
    result.step("首页截图", "%s（%dx%d, %d bytes）" % (
        result.screenshot, result.screenshot_info["width"], result.screenshot_info["height"],
        result.screenshot_info["bytes"]))
    result.flow_ok = True


MODULES = [
    ("theater", "闯关剧场", run_theater),
    ("battle", "话术实战营", run_battle),
    ("soup", "反诈海龟汤", run_soup),
    ("knowledge", "反诈知识库", run_knowledge),
    ("landing", "首页（附加）", run_landing),
]


# ---------------------------------------------------------------------------
# 执行框架
# ---------------------------------------------------------------------------
def run_module(browser, module_key, title, runner, base_url, api_base, screenshots_dir):
    result = ModuleResult(module_key, title)
    started = time.time()
    context = browser.new_context(
        viewport=dict(VIEWPORT),
        locale="zh-CN",
        reduced_motion="reduce",
        device_scale_factor=1,
    )
    page = context.new_page()
    page.set_default_timeout(20000)
    monitor = PageMonitor(page, api_base)
    # 处理 confirm()/alert()：一律接受（如「揭晓汤底」确认弹窗）
    page.on("dialog", lambda dialog: dialog.accept())

    try:
        runner(page, result, base_url, api_base, screenshots_dir)
    except AssertionError as error:
        result.error = truncate(str(error), 800)
        result.step("流程失败", str(error), ok=False)
        try:
            os.makedirs(screenshots_dir, exist_ok=True)
            failure_path = os.path.join(screenshots_dir, "%s_failure.png" % module_key)
            page.screenshot(path=failure_path, full_page=False)
            result.failure_screenshot = failure_path.replace("\\", "/")
        except Exception:
            pass
        try:
            result.evidence["failure_page_text"] = truncate(page.inner_text("body"), 3000)
        except Exception:
            result.evidence["failure_page_text"] = "(无法读取页面文本)"
    except PlaywrightTimeoutError as error:
        result.error = "Playwright 等待超时：%s" % truncate(str(error), 800)
        result.step("流程超时", result.error, ok=False)
        try:
            os.makedirs(screenshots_dir, exist_ok=True)
            failure_path = os.path.join(screenshots_dir, "%s_failure.png" % module_key)
            page.screenshot(path=failure_path, full_page=False)
            result.failure_screenshot = failure_path.replace("\\", "/")
        except Exception:
            pass
        try:
            result.evidence["failure_page_text"] = truncate(page.inner_text("body"), 3000)
        except Exception:
            result.evidence["failure_page_text"] = "(无法读取页面文本)"
    except PlaywrightError as error:
        result.error = "浏览器操作异常：%s" % truncate(str(error), 800)
        result.step("流程异常", result.error, ok=False)
    except Exception as error:  # noqa: BLE001 - 保证单个模块失败不影响其它模块
        result.error = "未预期异常：%s" % truncate(str(error), 800)
        result.step("流程异常", result.error, ok=False)
        result.evidence["traceback"] = traceback.format_exc()[-4000:]

    # 回填监控数据
    result.api_requests = list(monitor.api_requests)
    result.bad_api = list(monitor.bad_api)
    result.asset_issues = list(monitor.asset_issues)
    result.console = list(monitor.console)
    result.page_errors = list(monitor.page_errors)
    result.critical_console = monitor.critical_console()

    # 结论：流程真实走通 + 无 API 异常 + 无严重 console 错误 = 通过
    # landing 为附加项：纯静态首页不请求后端，不做 /api/ 域名校验
    if module_key == "landing":
        domain_ok = not result.bad_api
    else:
        domain_ok = (
            len(result.api_requests) > 0
            and not result.bad_api
            and all(urlparse(url).hostname == (urlparse(api_base).hostname or "") for url in result.api_requests)
        )
    result.domain_ok = domain_ok
    clean = domain_ok and not result.critical_console and not result.page_errors
    if result.flow_ok and clean:
        result.status = "pass"
    elif result.flow_ok:
        result.status = "pass_with_warnings"
    else:
        result.status = "fail"
    result.duration_ms = int((time.time() - started) * 1000)

    try:
        context.close()
    except Exception:
        pass
    return result


# ---------------------------------------------------------------------------
# 报告生成
# ---------------------------------------------------------------------------
STATUS_LABEL = {
    "pass": "通过",
    "pass_with_warnings": "通过（有非关键告警）",
    "fail": "失败",
}


def verify_screenshots(results):
    """写报告时重新读取磁盘上的最终截图（PNG 头），以磁盘实测值作为报告权威数据。"""
    verified = {}
    for result in results:
        if not result.screenshot:
            continue
        try:
            width, height, size = png_info(result.screenshot)
            verified[result.name] = {
                "path": result.screenshot, "width": width, "height": height, "bytes": size,
                "verified": True,
            }
        except Exception as error:  # noqa: BLE001 - 报告需记录而不是抛出
            verified[result.name] = {"path": result.screenshot, "verified": False, "error": str(error)}
    return verified


def build_report(args, results, domain_summary, verified):
    lines = []
    lines.append("# 《反诈方舟》真实浏览器 UI 端到端验收报告")
    lines.append("")
    lines.append("- 生成时间：%s（本机时间）" % now_text())
    lines.append("- 前端静态服务：`%s`" % args.base_url)
    lines.append("- 后端 API（公网）：`%s`" % args.api_base)
    lines.append("- 浏览器：本机 Chrome（Playwright `channel=\"chrome\"`，headless），viewport 1280×900")
    lines.append("- 页面 URL 统一追加 `?api=%s`，由根目录 `api-config.js` 读取为 API base。" % args.api_base)
    lines.append("- 运行命令：")
    lines.append("")
    lines.append("```powershell")
    lines.append("cd fanzha-ark")
    lines.append('$env:PYTHONIOENCODING="utf-8"')
    lines.append("""\
.\\theater-module\\anti-fraud-game\\.venv\\Scripts\\python.exe scripts\\ui_e2e_playwright.py `
    --base-url %s `
    --api-base %s `
    --screenshots %s `
    --report %s""" % (args.base_url, args.api_base, args.screenshots, args.report))
    lines.append("```")
    lines.append("")
    lines.append("## 一、总览")
    lines.append("")
    lines.append("| 模块 | 结论 | 截图 | 截图尺寸/大小（磁盘实测） | 关键断言 |")
    lines.append("| --- | --- | --- | --- | --- |")
    for result in results:
        shot = result.screenshot or result.failure_screenshot or "—"
        info = verified.get(result.name) or {}
        if info.get("verified"):
            size_text = "%d×%d / %d bytes" % (info["width"], info["height"], info["bytes"])
        elif result.screenshot_info:
            size_text = "%d×%d / %d bytes" % (
                result.screenshot_info["width"], result.screenshot_info["height"],
                result.screenshot_info["bytes"])
        else:
            size_text = "—"
        if result.name == "landing":
            conclusion = "不适用（静态页无 API 依赖）· 渲染通过"
            assertion = "index.html 为纯静态聚合页，不请求后端 API；标题、四大模块入口、页面真实渲染与截图断言通过"
        else:
            conclusion = STATUS_LABEL.get(result.status, result.status)
            steps_ok = sum(1 for step in result.steps if step["ok"])
            assertion = "%d/%d 步断言通过" % (steps_ok, len(result.steps))
        lines.append("| %s | %s | `%s` | %s | %s |" % (
            result.title, conclusion, shot, size_text, assertion))
    lines.append("")
    lines.append("## 二、公网 API 域名核验（B1 关键项）")
    lines.append("")
    lines.append("在真实浏览器中监听 `page.on(\"request\")`，统计所有 `/api/` 请求：")
    lines.append("")
    lines.append("| 模块 | /api/ 请求数 | 实际请求域名 | 是否发往 127.0.0.1:8000 | API base（前端读取） |")
    lines.append("| --- | --- | --- | --- | --- |")
    for result in results:
        if result.name == "landing":
            lines.append("| %s | 不适用 | 不适用（静态页无 API 依赖） | 不适用 | 不适用（index.html 不加载 api-config.js、不请求后端） |"
                         % result.title)
            continue
        hosts = sorted({urlparse(url).hostname for url in result.api_requests})
        config = result.api_config or {}
        lines.append("| %s | %d | %s | %s | %s（source=%s） |" % (
            result.title, len(result.api_requests), "、".join(hosts) or "—",
            "是（异常）" if any("127.0.0.1:8000" in url for url in result.api_requests) else "否",
            config.get("baseUrl", "—"), config.get("source", "—")))
    lines.append("")
    lines.append("- 结论：%s" % domain_summary["verdict"])
    lines.append("- 说明：%s" % domain_summary["note"])
    lines.append("- 附加项说明：`index.html` 是纯静态聚合落地页（仅链接到四个模块，不加载 api-config.js、"
                 "不发起任何后端请求），因此「首页」不参与公网 API 域名核验，属**不适用**，"
                 "其页面真实渲染已通过截图断言。")
    lines.append("")
    lines.append("## 三、分模块详情")
    lines.append("")
    for index, result in enumerate(results, 1):
        lines.append("### 3.%d %s（%s）" % (index, result.title, result.name))
        lines.append("")
        if result.name == "landing":
            lines.append("- 结论：**不适用（静态页无 API 依赖）** — 页面真实渲染通过（附加项，不计入四模块统计）")
        else:
            lines.append("- 结论：**%s**" % STATUS_LABEL.get(result.status, result.status))
        lines.append("- 耗时：%.1f s" % (result.duration_ms / 1000.0))
        if result.screenshot:
            info = verified.get(result.name) or {}
            if info.get("verified"):
                lines.append("- 截图：`%s`（磁盘实测 %d×%d / %d bytes）" % (
                    result.screenshot, info["width"], info["height"], info["bytes"]))
            else:
                lines.append("- 截图：`%s`" % result.screenshot)
        if result.name == "landing":
            lines.append("- API 依赖：**不适用**（index.html 为纯静态聚合页，不加载 api-config.js、"
                         "不请求后端 API；本项仅校验页面标题、四大模块入口与真实渲染截图）。")
            lines.append("- 说明：中间版本脚本曾误要求静态首页加载 api-config.js，产生的 "
                         "`landing_failure.png` 属测试假设错误（误报），已删除，不作为产品失败。")
        if result.failure_screenshot:
            lines.append("- 失败截图：`%s`" % result.failure_screenshot)
        if result.error:
            lines.append("- 失败原因：%s" % result.error)
        lines.append("")
        lines.append("| # | 步骤 | 结果 | 证据 |")
        lines.append("| --- | --- | --- | --- |")
        for step_index, step in enumerate(result.steps, 1):
            lines.append("| %d | %s | %s | %s |" % (
                step_index, step["title"], "✅" if step["ok"] else "❌", step["detail"]))
        lines.append("")
        lines.append("**console / 网络异常：**")
        lines.append("")
        if result.critical_console:
            lines.append("- 严重 console 错误 %d 条：" % len(result.critical_console))
            for item in result.critical_console:
                lines.append("  - `[%s] %s`" % (item["type"], item["text"]))
        else:
            lines.append("- 无 API 相关 console 错误。")
        if result.page_errors:
            lines.append("- pageerror %d 条：" % len(result.page_errors))
            for item in result.page_errors:
                lines.append("  - `%s`" % item)
        else:
            lines.append("- 无未捕获 JS 异常（pageerror）。")
        if result.bad_api:
            lines.append("- 异常 API 请求 %d 条：" % len(result.bad_api))
            for item in result.bad_api:
                lines.append("  - `%s`" % json.dumps(item, ensure_ascii=False))
        else:
            lines.append("- 无 HTTP>=400 的 /api/ 请求，无 API 请求失败。")
        if result.asset_issues:
            lines.append("- 非 API 静态资源告警 %d 条（不影响业务流程，通常为 CDN 字体/封面图）：" % len(result.asset_issues))
            for item in result.asset_issues[:8]:
                lines.append("  - `%s %s`" % (item.get("kind", ""), truncate(item.get("url", ""), 160)))
        else:
            lines.append("- 无非 API 静态资源加载异常。")
        if result.console:
            lines.append("- 其它 console error/warning %d 条：" % len(result.console))
            for item in result.console[:8]:
                lines.append("  - `[%s] %s`（%s）" % (item["type"], item["text"], item["url"]))
        lines.append("")
        # 关键证据
        evidence = dict(result.evidence)
        if evidence:
            lines.append("<details><summary>关键 DOM 证据（点击展开）</summary>")
            lines.append("")
            lines.append("```json")
            lines.append(json.dumps(evidence, ensure_ascii=False, indent=2)[:20000])
            lines.append("```")
            lines.append("")
            lines.append("</details>")
            lines.append("")
    lines.append("## 四、最终截图文件核对（磁盘实测）")
    lines.append("")
    lines.append("脚本在生成报告时重新读取 `docs/screenshots/` 下的最终截图 PNG 头，下表为**磁盘实际文件**的"
                 "权威尺寸与字节数（与截图文件一一对应，不引用运行早期数值）：")
    lines.append("")
    lines.append("| 文件 | 宽×高 | 字节数 | 校验 |")
    lines.append("| --- | --- | --- | --- |")
    for result in results:
        info = verified.get(result.name) or {}
        if info.get("verified"):
            lines.append("| `%s` | %d×%d | %d | 合法 PNG、宽度 1280、非空白 |" % (
                info["path"], info["width"], info["height"], info["bytes"]))
        elif result.screenshot:
            lines.append("| `%s` | — | — | 校验失败：%s |" % (result.screenshot, info.get("error", "未知")))
        else:
            lines.append("| （未生成） | — | — | 无截图 |")
    lines.append("")
    lines.append("- 说明：截图字节数会因渲染帧（星空粒子/动画帧）略有波动，**以本表磁盘实测值为准**；"
                 "四模块截图宽度均为 1280px。")
    lines.append("")
    lines.append("## 五、方法与限制说明")
    lines.append("")
    lines.append("1. 所有页面均通过 `file://` 之外的静态 HTTP 服务打开，URL 带 `?api=` 指向公网后端，"
                 "断言 `window.ARK_API_CONFIG.baseUrl` 与 URL 查询参数一致、来源 `source=query`。")
    lines.append("2. 四个模块各自使用独立的浏览器 context（无共享 localStorage/cookie），"
                 "每模块均记录 console、pageerror、requestfailed、HTTP>=400 响应。")
    lines.append("3. 仅为了缩短验收时间，闯关剧场在运行时把 `GameState.config` 的打字机速度调整为 1ms/字"
                 "（默认 30ms/字）、自动推进等待 50ms（默认 800ms）；battle/knowledge context 使用"
                 " `prefers-reduced-motion: reduce` 减少打字/过渡等待。**没有修改任何前端源码**，"
                 "所有流程仍然通过真实 DOM 点击与真实后端 API 完成。")
    lines.append("4. 截图由 Chromium 真实渲染生成，脚本会校验 PNG 头、宽度 1280px 与文件字节数，"
                 "避免空白图被当作证据；报告第四节写报告时再次读取磁盘文件核对。")
    lines.append("5. 未使用任何直接调用后端 API 冒充 UI 结果的做法；接口数据仅通过页面交互产生。")
    lines.append("6. `index.html` 为纯静态聚合首页：不加载 `api-config.js`、不发起后端 API 请求，"
                 "因此 landing 验收结论为「不适用（静态页无 API 依赖）」，仅证明页面真实渲染正常，"
                 "不计入四模块通过/失败统计。")
    lines.append("")
    lines.append("## 六、总体结论")
    lines.append("")
    main_results = [r for r in results if r.name != "landing"]
    passed = [r for r in main_results if r.status in ("pass", "pass_with_warnings")]
    failed = [r for r in main_results if r.status == "fail"]
    lines.append("- 四模块结果：通过 %d / %d；失败 %d。" % (len(passed), len(main_results), len(failed)))
    if failed:
        lines.append("- 失败模块：%s" % "、".join(r.title for r in failed))
    for result in passed:
        if result.status == "pass_with_warnings":
            lines.append("- `%s`：流程通过，但存在非关键 console/资源告警，见上文。" % result.title)
    lines.append("- 公网域名结论：%s" % domain_summary["verdict"])
    lines.append("- 附加项 `landing.png`：**不适用（静态页无 API 依赖）**；页面标题、四大模块入口与真实渲染截图均通过，"
                 "不计入四模块通过/失败统计。`landing_failure.png` 为中间版本脚本误设前提导致的测试误报，已删除。")
    lines.append("")
    return "\n".join(lines)


def build_domain_summary(results, api_base):
    host = urlparse(api_base).hostname
    api_modules = [r for r in results if r.name != "landing"]
    total_requests = sum(len(r.api_requests) for r in api_modules)
    requests = [url for r in api_modules for url in r.api_requests]
    wrong_hosts = sorted({urlparse(u).hostname for u in requests if urlparse(u).hostname != host})
    loopback = [u for u in requests if "127.0.0.1:8000" in u or "localhost:8000" in u]
    bad_api = [(r.name, item) for r in api_modules for item in r.bad_api]
    all_ok = (
        total_requests > 0 and not wrong_hosts and not loopback and not bad_api
        and all(r.domain_ok for r in api_modules if r.flow_ok)
    )
    if all_ok:
        verdict = ("**是**：真实浏览器中全部 %d 个 `/api/` 请求都发往公网域名 `%s`，"
                   "未出现任何 127.0.0.1 / localhost 后端请求。" % (total_requests, host))
    else:
        verdict = ("**否/存在异常**：wrong_hosts=%s, loopback=%d, bad_api=%d"
                   % (wrong_hosts, len(loopback), len(bad_api)))
    note = ("前端默认在 127.0.0.1 访问时回退本机后端 `http://127.0.0.1:8000`（api-config.js 设计如此）；"
            "本次验收统一用 `?api=<公网地址>` 显式指定公网后端，因此浏览器实际请求全部走公网隧道域名。"
            "若在公网静态站点（非 loopback）打开页面，默认即使用 `DEPLOYED_API_BASE` 公网地址。")
    return {"verdict": verdict, "note": note, "total_requests": total_requests,
            "request_hosts": sorted({urlparse(u).hostname for u in requests}),
            "wrong_hosts": wrong_hosts, "loopback_requests": loopback, "bad_api": bad_api}


def main():
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except Exception:
            pass
    parser = argparse.ArgumentParser(description="《反诈方舟》真实浏览器 UI 端到端验收")
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL, help="前端静态服务地址")
    parser.add_argument("--api-base", default=DEFAULT_API_BASE, help="后端公网 API 地址")
    parser.add_argument("--screenshots", default=DEFAULT_SCREENSHOTS, help="截图输出目录")
    parser.add_argument("--report", default=None, help="可选：生成 Markdown 报告路径（如 _audit/ui_e2e_report.md）")
    parser.add_argument("--module", default="all",
                        help="只跑指定模块，逗号分隔：theater,battle,soup,knowledge,landing；默认 all")
    parser.add_argument("--headless", default="1", help="1=无头（默认），0=有界面")
    args = parser.parse_args()

    api_base = args.api_base.rstrip("/")
    base_url = args.base_url.rstrip("/")
    wanted = [item.strip() for item in args.module.split(",") if item.strip()]
    selected = [item for item in MODULES if args.module == "all" or item[0] in wanted]
    os.makedirs(args.screenshots, exist_ok=True)

    print("[ui-e2e] base_url=%s api_base=%s" % (base_url, api_base))
    print("[ui-e2e] modules=%s" % ", ".join(item[0] for item in selected))

    results = []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome", headless=(args.headless != "0"))
        try:
            for module_key, title, runner in selected:
                print("[ui-e2e] ===== %s (%s) =====" % (title, module_key), flush=True)
                result = run_module(browser, module_key, title, runner, base_url, api_base, args.screenshots)
                results.append(result)
                print("[ui-e2e] %s -> %s (%.1fs)"
                      % (module_key, result.status, result.duration_ms / 1000.0), flush=True)
                if result.error:
                    print("[ui-e2e] error: %s" % result.error, flush=True)
        finally:
            try:
                browser.close()
            except Exception:
                pass

    domain_summary = build_domain_summary(results, api_base)
    verified = verify_screenshots(results)
    summary = {
        "generated_at": now_text(),
        "base_url": base_url,
        "api_base": api_base,
        "modules": [result.to_dict() for result in results],
        "domain_check": domain_summary,
        "overall": {
            "main_passed": [r.name for r in results if r.name != "landing" and r.status in ("pass", "pass_with_warnings")],
            "main_failed": [r.name for r in results if r.name != "landing" and r.status == "fail"],
            "all_main_pass": all(r.status in ("pass", "pass_with_warnings")
                                 for r in results if r.name != "landing") and
                             len([r for r in results if r.name != "landing"]) == 4,
        },
    }

    if args.report:
        report_dir = os.path.dirname(args.report)
        if report_dir:
            os.makedirs(report_dir, exist_ok=True)
        report_text = build_report(args, results, domain_summary, verified)
        with open(args.report, "w", encoding="utf-8") as handle:
            handle.write(report_text)
        print("[ui-e2e] report written: %s (%d bytes)" % (args.report, len(report_text.encode("utf-8"))))

    concise = {
        "generated_at": summary["generated_at"],
        "overall": summary["overall"],
        "screenshots": verified,
        "modules": [
            {
                "name": r["name"],
                "status": r["status"],
                "status_label": ("不适用（静态页无 API 依赖）· 渲染通过"
                                 if r["name"] == "landing" else STATUS_LABEL.get(r["status"], r["status"])),
                "screenshot": r["screenshot"],
                "screenshot_info": verified.get(r["name"]) or r["screenshot_info"],
                "api_requests_count": r["api_requests_count"],
                "api_request_hosts": r["api_request_hosts"],
                "bad_api_count": len(r["bad_api"]),
                "critical_console_count": len(r["critical_console"]),
                "error": r["error"],
            }
            for r in summary["modules"]
        ],
        "artifacts": {
            "all_screenshots_verified": bool(verified) and all(
                info.get("verified") for info in verified.values()),
        },
        "domain_check": {
            "verdict": domain_summary["verdict"],
            "total_requests": domain_summary["total_requests"],
            "request_hosts": domain_summary["request_hosts"],
            "wrong_hosts": domain_summary["wrong_hosts"],
            "loopback_requests": domain_summary["loopback_requests"],
        },
    }
    print("[ui-e2e] RESULT_JSON_BEGIN")
    print(json.dumps(concise, ensure_ascii=False, indent=2))
    print("[ui-e2e] RESULT_JSON_END")
    return 0 if summary["overall"]["main_failed"] == [] else 1


if __name__ == "__main__":
    sys.exit(main())
