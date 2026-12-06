"""RC1 浏览器验收：后端重启后的数据恢复（真实浏览器 + 真实进程重启）。

流程：
1. 浏览器打开知识库页面（集成分支前端 + 指定 API），完成知情同意与 5 题自测；
2. 读取匿名 UUID 与档案（completed 应为 1）；
3. 通过 scripts/stop_demo.ps1 停止后端，确认健康检查不可用；
4. 通过 scripts/start_demo.ps1 重新启动后端，等待健康检查恢复；
5. 页面刷新后：localStorage UUID 不变、知情同意仍为已同意、档案仍能读到 completed=1（SQLite 持久化）。
输出：docs/evidence/rc1/browser_restart.json + 截图。
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

import httpx
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "docs" / "evidence" / "rc1"
PY = ROOT / "theater-module" / "anti-fraud-game" / ".venv" / "Scripts" / "python.exe"
PS = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File"]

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


def health_ok(api: str, timeout: float = 3) -> bool:
    try:
        return httpx.get(api.rstrip("/") + "/api/health", timeout=timeout, trust_env=False).status_code == 200
    except Exception:  # noqa: BLE001
        return False


def wait_health(api: str, want: bool, timeout: float = 60) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        if health_ok(api) == want:
            return True
        time.sleep(1.5)
    return False


def run_ps(script: str, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run([*PS, str(ROOT / "scripts" / script), *args],
                          capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180)


def start_ps_detached(script: str, *args: str) -> subprocess.Popen:
    """启动后端脚本必须分离进程：start_demo 会派生 uvicorn 子进程，不能等待输出管道。"""
    return subprocess.Popen([*PS, str(ROOT / "scripts" / script), *args],
                            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--static-url", default="http://127.0.0.1:5500")
    parser.add_argument("--api-base", required=True)
    parser.add_argument("--backend-port", type=int, default=8000)
    args = parser.parse_args()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    shots = OUT_DIR / "screenshots"
    shots.mkdir(parents=True, exist_ok=True)

    checks: list[dict] = []

    def record(name: str, ok: bool, detail: str = "") -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": detail})
        print(f"[{'PASS' if ok else 'FAIL'}] {name} :: {detail}")

    api = args.api_base.rstrip("/")
    static = args.static_url.rstrip("/")
    uuid = ""
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome", headless=True)
        context = browser.new_context(viewport={"width": 1280, "height": 900})
        install_offline_cdn(context)
        page = context.new_page()
        errors: list[str] = []
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        try:
            page.goto(f"{static}/knowledge.html?api={api}", wait_until="domcontentloaded", timeout=60000)
            page.wait_for_timeout(2000)
            # 知情同意
            details = page.locator("details")
            if details.count() > 0:
                details.last.locator("summary").click()
                page.wait_for_timeout(500)
                consent_button = page.get_by_role("button", name="同意并继续")
                if consent_button.count() == 0:
                    consent_button = page.get_by_role("button", name="同意")
                consent_button.first.click()
                page.wait_for_timeout(1200)
                page.locator("details").last.locator("summary").click()
                page.wait_for_timeout(300)
            record("重启前：知情同意已提交", True, "已点击同意并继续")
            # 自测 5 题
            page.locator("#quizCtaBtn").click()
            page.wait_for_selector("#view-quiz-setup", state="visible", timeout=15000)
            page.locator("#quizStartBtn").click()
            page.wait_for_selector("#view-quiz-play", state="visible", timeout=20000)
            for _ in range(5):
                page.wait_for_selector("#quizStage .quiz-option", timeout=20000)
                page.locator("#quizStage .quiz-option").first.click()
                page.wait_for_timeout(400)
            page.wait_for_selector("#view-quiz-result", state="visible", timeout=30000)
            record("重启前：完成 5 题自测", True, "")
            uuid = page.evaluate("() => localStorage.getItem('ark.research.uuid.v1')") or ""
            record("重启前：浏览器匿名 UUID 存在", bool(uuid), f"uuid={uuid}")
            with httpx.Client(timeout=20, trust_env=False) as client:
                before = client.get(api + "/api/research/profile", headers={"X-Anonymous-ID": uuid}).json()
            record("重启前：研究档案 completed=1",
                   before.get("modules", {}).get("knowledge", {}).get("completed") == 1,
                   f"profile={json.dumps(before.get('modules', {}).get('knowledge', {}), ensure_ascii=False)}")
            page.screenshot(path=str(shots / "restart_before.png"), full_page=False)

            # 停止后端
            stop = run_ps("stop_demo.ps1", "-Port", str(args.backend_port))
            record("后端停止脚本执行成功", stop.returncode == 0, f"exit={stop.returncode}")
            record("后端已停止（健康检查不可用）", wait_health(api, want=False, timeout=30), "")
            # 重新启动（分离进程，避免等待 uvicorn 子进程的输出管道）
            start_proc = start_ps_detached("start_demo.ps1")
            record("后端启动脚本已触发", start_proc.pid > 0, f"launcher pid={start_proc.pid}")
            record("后端重启后健康检查恢复", wait_health(api, want=True, timeout=90), "")
            # 刷新页面验证
            page.reload(wait_until="domcontentloaded")
            page.wait_for_timeout(2500)
            stored = page.evaluate("() => localStorage.getItem('ark.research.uuid.v1')") or ""
            record("刷新后匿名 UUID 保持稳定", stored == uuid and bool(uuid), f"uuid={stored}")
            with httpx.Client(timeout=20, trust_env=False) as client:
                consent = client.get(api + "/api/research/consent", headers={"X-Anonymous-ID": uuid}).json()
                after = client.get(api + "/api/research/profile", headers={"X-Anonymous-ID": uuid}).json()
            record("刷新后知情同意状态保持", consent.get("accepted") is True, f"consent={consent}")
            record("后端重启后研究数据仍可读取（SQLite 持久化）",
                   after.get("modules", {}).get("knowledge", {}).get("completed") == 1,
                   f"profile={json.dumps(after.get('modules', {}).get('knowledge', {}), ensure_ascii=False)}")
            record("重启恢复流程无未捕获 JS 错误", not errors, f"errors={errors[:2]}")
            page.screenshot(path=str(shots / "restart_after.png"), full_page=False)
        except Exception as error:  # noqa: BLE001
            record("浏览器重启恢复流程", False, f"异常：{error}")
        finally:
            context.close()
            browser.close()

    passed = sum(1 for item in checks if item["ok"])
    failed = len(checks) - passed
    report = {
        "generatedAt": datetime.now().astimezone().isoformat(timespec="seconds"),
        "staticUrl": static,
        "apiBase": api,
        "backendPort": args.backend_port,
        "summary": {"pass": passed, "fail": failed},
        "checks": checks,
    }
    (OUT_DIR / "browser_restart.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n===== 结果：{passed} PASS / {failed} FAIL =====")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
