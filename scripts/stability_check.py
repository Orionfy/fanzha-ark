"""《反诈方舟》后端稳定性测试（B3 验收用）

覆盖 B3 要求的全部场景：
1. 正常启动测试（冷启动耗时、/api/health）
2. 服务重启测试（进程重启后健康恢复、旧内存会话优雅失效）
3. 前端重复/并发请求测试（多客户端并发 GET、重复操作）
4. 非法请求测试（坏 JSON、超长、非法 id、非法 Unicode，不能 5xx、不能打挂服务）
5. 后端暂时不可用 → 恢复后的重新连接测试（连接失败可预期、恢复后 200）
6. 多局游戏同时运行的隔离测试（剧场/实战营/海龟汤各多局交错，状态不串台）
7. 长时间闲置后的会话清理测试（小 TTL 实例验证后台任务回收）
8. 限流与容量闸门（429 带 Retry-After、健康检查豁免、503 容量保护）
9. 日志隐私抽查（玩家姓名/自由文本不落服务端日志）

测试会自行在 8100-8103 端口启动独立 uvicorn 进程（不影响 8000 上的演示实例），
结束后自动清理。输出 Markdown + JSON 证据到 runtime/。

用法：
    cd theater-module/anti-fraud-game
    .venv\\Scripts\\python.exe ../../scripts/stability_check.py
"""

from __future__ import annotations

import concurrent.futures
import json
import os
import socket
import subprocess
import sys
import time
import traceback
from datetime import datetime
from pathlib import Path
from typing import Any

import httpx

ROOT = Path(__file__).resolve().parents[1]
APP_DIR = ROOT / "theater-module" / "anti-fraud-game"
PYTHON = sys.executable
RUNTIME = ROOT / "runtime"
SECRET_NAME = "稳定甲"  # 后端姓名规则：2-4 个字符
SECRET_TEXT = "STABILITY_PRIVATE_TEXT_9F3A"
ORIGIN = "https://orionfy.github.io"


class Checker:
    def __init__(self) -> None:
        self.checks: list[dict[str, Any]] = []

    def record(self, group: str, name: str, ok: bool, detail: str = "") -> None:
        self.checks.append({"group": group, "name": name, "ok": bool(ok), "detail": detail})
        print(f"  [{'PASS' if ok else 'FAIL'}] {group} :: {name}" + (f" —— {detail}" if detail and not ok else ""))

    def summary(self) -> dict[str, dict[str, int]]:
        result: dict[str, dict[str, int]] = {}
        for check in self.checks:
            stats = result.setdefault(check["group"], {"total": 0, "passed": 0})
            stats["total"] += 1
            stats["passed"] += 1 if check["ok"] else 0
        return result


class Server:
    """独立 uvicorn 子进程（用于重启/TTL/限流/容量测试）。"""

    def __init__(self, port: int, env_extra: dict[str, str] | None = None, name: str = "") -> None:
        self.port = port
        self.name = name or f"server-{port}"
        self.env_extra = env_extra or {}
        self.proc: subprocess.Popen | None = None
        self.log_path = RUNTIME / f"{self.name}.log"

    @property
    def base_url(self) -> str:
        return f"http://127.0.0.1:{self.port}"

    def start(self, timeout: float = 25.0) -> float:
        RUNTIME.mkdir(parents=True, exist_ok=True)
        env = os.environ.copy()
        env.update({"APP_ENV": "production", **self.env_extra})
        env["PYTHONIOENCODING"] = "utf-8"
        self._log = open(self.log_path, "w", encoding="utf-8")
        self.proc = subprocess.Popen(
            [PYTHON, "-m", "uvicorn", "api:app", "--host", "127.0.0.1", "--port", str(self.port)],
            cwd=str(APP_DIR),
            env=env,
            stdout=self._log,
            stderr=subprocess.STDOUT,
        )
        started = time.perf_counter()
        self.wait_health(timeout)
        return (time.perf_counter() - started) * 1000

    def wait_health(self, timeout: float = 25.0) -> dict:
        deadline = time.monotonic() + timeout
        last_error = ""
        while time.monotonic() < deadline:
            try:
                resp = httpx.get(f"{self.base_url}/api/health", timeout=2.0)
                if resp.status_code == 200:
                    return resp.json()
                last_error = f"HTTP {resp.status_code}"
            except Exception as error:  # noqa: BLE001
                last_error = str(error)
            time.sleep(0.2)
        raise RuntimeError(f"{self.name} 启动失败：{last_error}\n日志：{self.log_path}")

    def stop(self) -> None:
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait(timeout=5)
        try:
            self._log.close()
        except Exception:  # noqa: BLE001
            pass

    def log_text(self) -> str:
        try:
            return self.log_path.read_text(encoding="utf-8", errors="replace")
        except FileNotFoundError:
            return ""


def wait_port_free(port: int, timeout: float = 10.0) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.settimeout(0.3)
            if sock.connect_ex(("127.0.0.1", port)) != 0:
                return True
        time.sleep(0.2)
    return False


def new_game(base: str, scenario_id: str = "1", name: str = SECRET_NAME) -> dict:
    payload = {"name": name, "gender": "1", "identity": "2", "scenario_id": scenario_id}
    resp = httpx.post(f"{base}/api/game/start", json=payload, timeout=15)
    resp.raise_for_status()
    return resp.json()


def new_battle(base: str, scenario_id: str = "1") -> dict:
    resp = httpx.post(
        f"{base}/api/battle/start",
        json={"scenario_id": scenario_id, "player_name": SECRET_NAME},
        timeout=15,
    )
    resp.raise_for_status()
    return resp.json()


def new_soup(base: str, puzzle_id: str = "1") -> dict:
    resp = httpx.post(f"{base}/api/soup/start", json={"puzzle_id": puzzle_id}, timeout=15)
    resp.raise_for_status()
    return resp.json()


# ---------------------------------------------------------------------------
# 1. 正常启动 + 3. 并发重复请求 + 4. 非法请求 + 6. 多局隔离 + 服务重启
# ---------------------------------------------------------------------------
def run_main_server_tests(ck: Checker) -> None:
    group = "启动/并发/非法请求/隔离/重启"
    print(f"\n===== {group} =====")
    server = Server(8100, name="stability-main")
    try:
        startup_ms = server.start()
        ck.record(group, "后端冷启动成功（/api/health 200）", startup_ms < 20000, f"启动耗时 {startup_ms:.0f} ms")
        base = server.base_url

        # ---- 前端重复/并发请求 ----
        def one_get(path: str) -> int:
            try:
                return httpx.get(f"{base}{path}", timeout=20).status_code
            except Exception:  # noqa: BLE001
                return 0

        paths = ["/api/scenarios", "/api/battle/scenarios", "/api/soup/puzzles",
                 "/api/knowledge/topics", "/api/knowledge/quiz?count=5", "/api/health"]
        statuses: list[int] = []
        with concurrent.futures.ThreadPoolExecutor(max_workers=24) as pool:
            futures = [pool.submit(one_get, paths[i % len(paths)]) for i in range(120)]
            for future in concurrent.futures.as_completed(futures):
                statuses.append(future.result())
        ok_count = sum(1 for status in statuses if status == 200)
        ck.record(group, "并发重复请求 120 次全部 200（模拟多用户刷新）", ok_count == 120,
                  f"200 数量 {ok_count}/120，状态码分布 {sorted(set(statuses))}")

        # ---- 非法请求 ----
        bad_cases = [
            ("坏 JSON", lambda: httpx.post(f"{base}/api/game/start", content=b"{oops", timeout=10)),
            ("缺字段", lambda: httpx.post(f"{base}/api/game/start", json={"name": "x"}, timeout=10)),
            ("非法场景", lambda: httpx.post(f"{base}/api/game/start", json={
                "name": SECRET_NAME, "gender": "1", "identity": "2", "scenario_id": "999"}, timeout=10)),
            ("非法 Unicode", lambda: httpx.post(
                f"{base}/api/game/start",
                content=b'{"name":"\\ud800","gender":"1","identity":"2","scenario_id":"1"}',
                headers={"Content-Type": "application/json"}, timeout=10)),
            ("超长回复", lambda: httpx.post(f"{base}/api/battle/x/reply", json={"text": "啊" * 600}, timeout=10)),
            ("超大 body", lambda: httpx.post(f"{base}/api/battle/start", content=b"x" * 70000,
                                             headers={"Content-Type": "application/json"}, timeout=10)),
            ("不存在路由", lambda: httpx.get(f"{base}/api/nope/{SECRET_TEXT}", timeout=10)),
            ("错误方法", lambda: httpx.delete(f"{base}/api/scenarios", timeout=10)),
            ("不存在会话", lambda: httpx.get(f"{base}/api/game/{SECRET_TEXT}/node", timeout=10)),
        ]
        bad_ok = True
        details = []
        for label, call in bad_cases:
            try:
                resp = call()
                good = 400 <= resp.status_code < 500
                details.append(f"{label}={resp.status_code}")
                bad_ok = bad_ok and good
            except Exception as error:  # noqa: BLE001
                bad_ok = False
                details.append(f"{label}=EXC({error})")
        ck.record(group, "非法请求全部得到 4xx（无 5xx/无崩溃）", bad_ok, "，".join(details))
        health = httpx.get(f"{base}/api/health", timeout=10)
        ck.record(group, "非法请求后服务仍健康", health.status_code == 200, f"health={health.status_code}")

        # ---- 多局隔离：剧场 ----
        games = [new_game(base, sid) for sid in ("1", "2", "3")]
        game_ids = [game["game_id"] for game in games]
        for game in games:
            if game["type"] == "auto":
                httpx.post(f"{base}/api/game/{game['game_id']}/advance", timeout=10)
        nodes = [httpx.get(f"{base}/api/game/{gid}/node", timeout=10).json() for gid in game_ids]
        isolated = len({node["game_id"] for node in nodes}) == 3 and all(
            node["scenario_id"] == expected for node, expected in zip(nodes, ("1", "2", "3"))
        )
        ck.record(group, "剧场 3 局并行状态隔离", isolated,
                  "，".join(f"{n['game_id'][:8]}:{n['scenario_id']}:{n['node_id']}" for n in nodes))
        # 结束其中一局，其它两局不受影响
        httpx.delete(f"{base}/api/game/{game_ids[0]}", timeout=10)
        remaining = [httpx.get(f"{base}/api/game/{gid}/node", timeout=10).status_code for gid in game_ids[1:]]
        ck.record(group, "结束一局不影响其它局", remaining == [200, 200], f"其余两局状态码 {remaining}")
        for gid in game_ids[1:]:
            httpx.delete(f"{base}/api/game/{gid}", timeout=10)

        # ---- 多局隔离：实战营 + 海龟汤 ----
        battles = [new_battle(base, sid) for sid in ("1", "2")]
        replies = [
            httpx.post(f"{base}/api/battle/{b['battle_id']}/reply", json={"text": "不用了，我没兴趣"}, timeout=10).json()
            for b in battles
        ]
        battle_isolated = (
            battles[0]["battle_id"] != battles[1]["battle_id"]
            and replies[0]["scenario_id"] == "1" and replies[1]["scenario_id"] == "2"
            and replies[0]["round_no"] == 2 and replies[1]["round_no"] == 2
        )
        ck.record(group, "实战营 2 局并行状态隔离", battle_isolated,
                  f"rounds={[r['round_no'] for r in replies]} scenarios={[r['scenario_id'] for r in replies]}")
        for b in battles:
            httpx.delete(f"{base}/api/battle/{b['battle_id']}", timeout=10)

        soups = [new_soup(base, pid) for pid in ("1", "2")]
        soup_asked = [
            httpx.post(f"{base}/api/soup/{s['session_id']}/ask", json={"text": "今天天气怎么样"}, timeout=10).json()
            for s in soups
        ]
        soup_isolated = (
            soups[0]["session_id"] != soups[1]["session_id"]
            and soups[0]["puzzle_id"] == "1" and soups[1]["puzzle_id"] == "2"
            and soup_asked[0]["ask_count"] == 1 and soup_asked[1]["ask_count"] == 1
        )
        ck.record(group, "海龟汤 2 局并行状态隔离", soup_isolated,
                  f"puzzles={[s['puzzle_id'] for s in soups]} ask_counts={[a['ask_count'] for a in soup_asked]}")
        for s in soups:
            httpx.delete(f"{base}/api/soup/{s['session_id']}", timeout=10)

        # ---- 重复/并发操作同一局（不能 5xx，不能状态损坏）----
        game = new_game(base, "1")
        gid = game["game_id"]
        httpx.post(f"{base}/api/game/{gid}/advance", timeout=10)  # 到 choice 节点
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
            futures = [
                pool.submit(httpx.post, f"{base}/api/game/{gid}/choice", json={"choice": "1"}, timeout=20)
                for _ in range(8)
            ]
            statuses = [future.result().status_code for future in futures]
        state = httpx.get(f"{base}/api/game/{gid}/node", timeout=10)
        no_5xx = all(status < 500 for status in statuses)
        ck.record(group, "同一局 8 个并发选择：无 5xx、状态可读", no_5xx and state.status_code == 200,
                  f"状态码={sorted(statuses)} 当前节点={state.json().get('node_id') if state.status_code == 200 else 'N/A'}")
        httpx.delete(f"{base}/api/game/{gid}", timeout=10)

        # ---- 服务重启：旧内存会话优雅失效、服务恢复 ----
        game = new_game(base, "3")
        old_gid = game["game_id"]
        battle = new_battle(base, "1")
        old_bid = battle["battle_id"]
        server.stop()
        ck.record(group, "后端停止后端口释放", wait_port_free(8100, timeout=10), "8100 已无监听")
        unreachable = False
        try:
            # trust_env=False：绕过本机系统代理，直接验证「后端不可用时连接被拒绝」这一事实
            httpx.get(f"{base}/api/health", timeout=3, trust_env=False)
        except Exception:  # noqa: BLE001
            unreachable = True
        ck.record(group, "后端不可用时请求得到明确连接失败（预期）", unreachable, "连接被拒绝，符合预期")
        restart_ms = server.start()
        ck.record(group, "服务重启后恢复（/api/health 200）", restart_ms < 20000, f"重启耗时 {restart_ms:.0f} ms")
        health = httpx.get(f"{base}/api/health", timeout=10).json()
        ck.record(group, "重启后内存会话已清空（预期行为）",
                  health["sessions"] == {"theater": 0, "battle": 0, "soup": 0},
                  f"sessions={health['sessions']}")
        old_game = httpx.get(f"{base}/api/game/{old_gid}/node", timeout=10)
        old_battle = httpx.post(f"{base}/api/battle/{old_bid}/reply", json={"text": "在吗"}, timeout=10)
        ck.record(group, "重启后旧会话返回 404（前端提示重开，不串台）",
                  old_game.status_code == 404 and old_battle.status_code == 404,
                  f"旧剧场={old_game.status_code} 旧对战={old_battle.status_code}")
        recovered = new_game(base, "2")
        ck.record(group, "重启后新开局正常", recovered.get("game_id") is not None, f"node={recovered.get('node_id')}")

        # ---- 日志隐私抽查 ----
        log_text = server.log_text()
        leaked_name = SECRET_NAME in log_text
        leaked_text = SECRET_TEXT in log_text
        ck.record(group, "服务端日志不含玩家姓名与自由文本", not leaked_name and not leaked_text,
                  f"姓名泄露={leaked_name} 自由文本泄露={leaked_text}（日志仅记录方法/路径/状态码）")
        ck.record(group, "日志记录请求路径与状态码（可排障）",
                  "/api/health" in log_text and "200 OK" in log_text, "access log 正常")
    except Exception:  # noqa: BLE001
        ck.record(group, "主测试流程异常", False, traceback.format_exc(limit=5))
    finally:
        server.stop()
        wait_port_free(8100)


# ---------------------------------------------------------------------------
# 7. TTL 会话清理
# ---------------------------------------------------------------------------
def run_ttl_tests(ck: Checker) -> None:
    group = "会话 TTL 清理"
    print(f"\n===== {group} =====")
    server = Server(
        8101,
        env_extra={"SESSION_TTL_SECONDS": "3", "CLEANUP_INTERVAL_SECONDS": "1"},
        name="stability-ttl",
    )
    try:
        server.start()
        base = server.base_url
        game = new_game(base, "1")
        battle = new_battle(base, "1")
        soup = new_soup(base, "1")
        health = httpx.get(f"{base}/api/health", timeout=10).json()
        ck.record(group, "创建 3 类会话后计数正确", health["sessions"] == {"theater": 1, "battle": 1, "soup": 1},
                  f"sessions={health['sessions']}")
        # 活跃中的会话不应被清理
        time.sleep(1.5)
        httpx.post(f"{base}/api/soup/{soup['session_id']}/ask", json={"text": "今天天气怎么样"}, timeout=10)
        health = httpx.get(f"{base}/api/health", timeout=10).json()
        ck.record(group, "活跃会话在 TTL 内不被回收", health["sessions"]["soup"] == 1,
                  f"sessions={health['sessions']}")
        # 闲置超过 TTL（3s）后等待清理任务（1s 周期）
        time.sleep(6.0)
        health = httpx.get(f"{base}/api/health", timeout=10).json()
        ck.record(group, "闲置超过 TTL 后会话被后台任务回收",
                  health["sessions"] == {"theater": 0, "battle": 0, "soup": 0}, f"sessions={health['sessions']}")
        responses = [
            httpx.get(f"{base}/api/game/{game['game_id']}/node", timeout=10).status_code,
            httpx.post(f"{base}/api/battle/{battle['battle_id']}/reply", json={"text": "在吗"}, timeout=10).status_code,
            httpx.post(f"{base}/api/soup/{soup['session_id']}/ask", json={"text": "在吗"}, timeout=10).status_code,
        ]
        ck.record(group, "被回收会话的后续请求返回 404", responses == [404, 404, 404], f"状态码={responses}")
    except Exception:  # noqa: BLE001
        ck.record(group, "TTL 测试流程异常", False, traceback.format_exc(limit=5))
    finally:
        server.stop()
        wait_port_free(8101)


# ---------------------------------------------------------------------------
# 8a. 限流
# ---------------------------------------------------------------------------
def run_rate_limit_tests(ck: Checker) -> None:
    group = "限流"
    print(f"\n===== {group} =====")
    server = Server(
        8102,
        env_extra={"RATE_LIMIT_PER_MINUTE": "6", "RATE_LIMIT_START_PER_MINUTE": "2",
                   "RATE_LIMIT_BURST": "3"},
        name="stability-rate",
    )
    try:
        server.start()
        base = server.base_url
        statuses = [httpx.get(f"{base}/api/scenarios", timeout=10).status_code for _ in range(8)]
        ck.record(group, "超过突发额度返回 429", 429 in statuses and 200 in statuses, f"状态码序列={statuses}")
        limited = httpx.get(f"{base}/api/scenarios", timeout=10)
        retry_after = limited.headers.get("retry-after", "")
        ck.record(group, "429 响应带 Retry-After（前端可提示重试）", limited.status_code == 429 and bool(retry_after),
                  f"status={limited.status_code} Retry-After={retry_after}")
        health = httpx.get(f"{base}/api/health", timeout=10)
        ck.record(group, "健康检查不受限流影响", health.status_code == 200, f"status={health.status_code}")
        # 创建会话入口有独立额度（突发 5：2/min 速率，burst 5）——连续建局应出现 429
        start_statuses = [
            httpx.post(f"{base}/api/battle/start",
                       json={"scenario_id": "1", "player_name": SECRET_NAME}, timeout=10).status_code
            for _ in range(4)
        ]
        ck.record(group, "创建会话入口单独限流", 429 in start_statuses or 503 in start_statuses,
                  f"建局状态码={start_statuses}")
        time.sleep(11.0)  # 令牌桶按 6/min 回填，约 1 个令牌
        recovered = httpx.get(f"{base}/api/scenarios", timeout=10)
        ck.record(group, "等待后限流自动恢复", recovered.status_code == 200, f"status={recovered.status_code}")
    except Exception:  # noqa: BLE001
        ck.record(group, "限流测试流程异常", False, traceback.format_exc(limit=5))
    finally:
        server.stop()
        wait_port_free(8102)


# ---------------------------------------------------------------------------
# 8b. 容量闸门
# ---------------------------------------------------------------------------
def run_capacity_tests(ck: Checker) -> None:
    group = "容量闸门"
    print(f"\n===== {group} =====")
    server = Server(8103, env_extra={"MAX_SESSIONS": "2"}, name="stability-capacity")
    try:
        server.start()
        base = server.base_url
        first = new_game(base, "1")
        second = new_battle(base, "1")
        third_status = httpx.post(f"{base}/api/soup/start", json={"puzzle_id": "1"}, timeout=10)
        ck.record(group, "达到会话上限后建局返回 503（内存保护）",
                  third_status.status_code == 503 and "繁忙" in third_status.text,
                  f"status={third_status.status_code} body={third_status.text[:120]}")
        httpx.delete(f"{base}/api/game/{first['game_id']}", timeout=10)
        after_release = httpx.post(f"{base}/api/soup/start", json={"puzzle_id": "1"}, timeout=10)
        ck.record(group, "释放会话后可继续建局", after_release.status_code == 200,
                  f"status={after_release.status_code}")
        httpx.delete(f"{base}/api/battle/{second['battle_id']}", timeout=10)
    except Exception:  # noqa: BLE001
        ck.record(group, "容量测试流程异常", False, traceback.format_exc(limit=5))
    finally:
        server.stop()
        wait_port_free(8103)


def write_report(ck: Checker, elapsed: float, output_md: Path, output_json: Path) -> None:
    summary = ck.summary()
    total = len(ck.checks)
    passed = sum(1 for check in ck.checks if check["ok"])
    stamp = datetime.now().astimezone().isoformat(timespec="seconds")
    lines = [
        "# 后端稳定性测试记录（B3）",
        "",
        f"- 执行时间：{stamp}",
        f"- 检查项：{total} 项，通过 {passed} 项，失败 {total - passed} 项",
        f"- 总耗时：{elapsed:.1f} 秒",
        "- 测试方式：脚本自建独立 uvicorn 子进程（8100-8103 端口，APP_ENV=production），不依赖演示实例",
        "",
        "## 结果汇总",
        "",
        "| 测试组 | 检查项 | 通过 | 失败 | 结果 |",
        "| --- | --- | --- | --- | --- |",
    ]
    for group, stats in summary.items():
        failed = stats["total"] - stats["passed"]
        lines.append(f"| {group} | {stats['total']} | {stats['passed']} | {failed} | {'通过' if failed == 0 else '未通过'} |")
    lines.append("")
    for group in summary:
        lines.append(f"## {group}")
        lines.append("")
        lines.append("| 检查项 | 结果 | 实际结果/证据 |")
        lines.append("| --- | --- | --- |")
        for check in ck.checks:
            if check["group"] != group:
                continue
            detail = (check["detail"] or "").replace("|", "\\|").replace("\n", " ")
            lines.append(f"| {check['name']} | {'✅ 通过' if check['ok'] else '❌ 失败'} | {detail[:400]} |")
        lines.append("")
    output_md.parent.mkdir(parents=True, exist_ok=True)
    output_md.write_text("\n".join(lines), encoding="utf-8")
    output_json.write_text(json.dumps({
        "generated_at": stamp,
        "total": total,
        "passed": passed,
        "elapsed_seconds": round(elapsed, 2),
        "summary": summary,
        "checks": ck.checks,
    }, ensure_ascii=False, indent=2), encoding="utf-8")


def main() -> int:
    RUNTIME.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    output_md = RUNTIME / f"stability_{stamp}.md"
    output_json = RUNTIME / f"stability_{stamp}.json"
    ck = Checker()
    started = time.perf_counter()
    try:
        run_main_server_tests(ck)
        run_ttl_tests(ck)
        run_rate_limit_tests(ck)
        run_capacity_tests(ck)
    finally:
        elapsed = time.perf_counter() - started
        write_report(ck, elapsed, output_md, output_json)

    total = len(ck.checks)
    passed = sum(1 for check in ck.checks if check["ok"])
    failed = [check for check in ck.checks if not check["ok"]]
    print(f"\n========== 稳定性测试结果：{passed}/{total} 通过，{len(failed)} 失败 ==========")
    for group, stats in ck.summary().items():
        print(f"  {group}: {stats['passed']}/{stats['total']}")
    if failed:
        print("\n失败项：")
        for item in failed:
            print(f"  - [{item['group']}] {item['name']}: {item['detail']}")
    print(f"\nMarkdown 报告：{output_md}")
    print(f"JSON 证据：{output_json}")
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
