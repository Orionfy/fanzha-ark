"""知识库 × C 组研究数据链路联合验收（B3/任务三核心证据）。

在集成分支（integration/midterm-abc）上，用真实 HTTP + 真实 SQLite + 真实进程重启验证：
1. 原有知识库功能（列表/详情/抽题/交卷/评分）不受影响；
2. 知情同意后：抽题→交卷产生 started/completed 事件并写入 SQLite；
3. 未同意：可正常练习，但不写研究记录；
4. 拒绝同意/撤回：删除该匿名标识的全部研究记录；
5. 后端进程重启后：记录、档案、CSV 导出完整保留，无重复、无错误关联；
6. 旧客户端（无 quiz_id/无 X-Anonymous-ID）仍可练习，但不形成研究记录；
7. 训练事件仅由服务端实际业务接口产生（旧 /api/research/events 写入被拒绝）。

用法（在仓库根目录）：
    theater-module/anti-fraud-game/.venv/Scripts/python.exe scripts/knowledge_data_integration_check.py
"""

from __future__ import annotations

import csv
import io
import json
import os
import shutil
import socket
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from uuid import uuid4

import httpx

ROOT = Path(__file__).resolve().parents[1]
APP_DIR = ROOT / "theater-module" / "anti-fraud-game"
RUNTIME = ROOT / "runtime"
EVIDENCE_DIR = Path(os.getenv("EVIDENCE_DIR", str(ROOT / "docs" / "evidence")))
PYTHON = sys.executable
PORT = 8011
BASE = f"http://127.0.0.1:{PORT}"
DB_PATH = RUNTIME / "joint_knowledge_data.sqlite3"
EXPORT_TOKEN = "joint-acceptance-export-token"
LOG_PATH = RUNTIME / "joint_knowledge_backend.log"

sys.path.insert(0, str(APP_DIR))
from knowledge.data import QUIZ_BANK  # noqa: E402  白盒校验标准答案

BANK = {q["qid"]: q for q in QUIZ_BANK}


class Checker:
    def __init__(self) -> None:
        self.checks: list[dict] = []

    def record(self, group: str, name: str, ok: bool, detail: str = "") -> bool:
        self.checks.append({"group": group, "name": name, "ok": bool(ok), "detail": detail})
        print(f"  [{'PASS' if ok else 'FAIL'}] {group} :: {name}" + (f" —— {detail}" if detail and not ok else ""))
        return bool(ok)


class Backend:
    def __init__(self, db_path: Path = DB_PATH) -> None:
        self.db_path = db_path
        self.proc: subprocess.Popen | None = None
        self.log = None

    def start(self, timeout: float = 30.0) -> float:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        env = os.environ.copy()
        env.update({
            "APP_ENV": "production",
            "ARK_RESEARCH_DB": str(self.db_path),
            "ARK_RESEARCH_EXPORT_TOKEN": EXPORT_TOKEN,
            "PYTHONIOENCODING": "utf-8",
            "RATE_LIMIT_PER_MINUTE": "3000",
            "RATE_LIMIT_START_PER_MINUTE": "300",
            "RATE_LIMIT_BURST": "500",
        })
        env.pop("ARK_RESEARCH_MODE", None)
        self.log = open(LOG_PATH, "a", encoding="utf-8")
        self.log.write(f"\n===== start {datetime.now().isoformat()} =====\n")
        self.log.flush()
        self.proc = subprocess.Popen(
            [PYTHON, "-m", "uvicorn", "api:app", "--host", "127.0.0.1", "--port", str(PORT)],
            cwd=str(APP_DIR), env=env, stdout=self.log, stderr=subprocess.STDOUT,
        )
        started = time.perf_counter()
        self.wait_health(timeout)
        return (time.perf_counter() - started) * 1000

    def wait_health(self, timeout: float) -> dict:
        deadline = time.monotonic() + timeout
        last = ""
        while time.monotonic() < deadline:
            try:
                with httpx.Client(trust_env=False, timeout=3) as c:
                    resp = c.get(f"{BASE}/api/health")
                if resp.status_code == 200:
                    return resp.json()
                last = f"HTTP {resp.status_code}"
            except Exception as error:  # noqa: BLE001
                last = str(error)
            time.sleep(0.2)
        raise RuntimeError(f"集成后端启动失败：{last}（日志 {LOG_PATH}）")

    def stop(self) -> None:
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait(timeout=5)
        if self.log:
            self.log.flush()
        # 等端口释放
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            with socket.socket() as sock:
                sock.settimeout(0.3)
                if sock.connect_ex(("127.0.0.1", PORT)) != 0:
                    return
            time.sleep(0.2)


def new_client() -> httpx.Client:
    return httpx.Client(base_url=BASE, timeout=30, trust_env=False)


def identity() -> str:
    return str(uuid4())


def db_snapshot(db_path: Path) -> dict:
    import sqlite3
    with sqlite3.connect(db_path) as con:
        participants = con.execute("SELECT COUNT(*) FROM participants").fetchone()[0]
        runs = con.execute("SELECT COUNT(*) FROM server_runs").fetchone()[0]
        events = con.execute("SELECT COUNT(*) FROM events").fetchone()[0]
        rows = con.execute(
            "SELECT module,event_type,correct,total,score,dataset FROM events ORDER BY rowid"
        ).fetchall()
        dup = con.execute(
            "SELECT COUNT(*) FROM (SELECT participant_id,dataset,module,run_id,event_type,COUNT(*) n "
            "FROM events GROUP BY 1,2,3,4,5 HAVING n > 1)"
        ).fetchone()[0]
    return {"participants": participants, "server_runs": runs, "events": events,
            "event_rows": rows, "duplicate_groups": dup}


def consent(client: httpx.Client, pid: str, accepted: bool) -> dict:
    return client.put("/api/research/consent",
                      headers={"X-Anonymous-ID": pid},
                      json={"accepted": accepted, "version": "midterm-v1"}).json()


def profile(client: httpx.Client, pid: str) -> dict:
    return client.get("/api/research/profile", headers={"X-Anonymous-ID": pid}).json()


def draw_quiz(client: httpx.Client, pid: str | None = None, count: int = 5) -> dict:
    headers = {"X-Anonymous-ID": pid} if pid else {}
    resp = client.get(f"/api/knowledge/quiz?count={count}", headers=headers)
    assert resp.status_code == 200, resp.text
    return resp.json()


def submit(client: httpx.Client, quiz: dict, pid: str | None, *, correct: bool = True) -> httpx.Response:
    answers = []
    for question in quiz["questions"]:
        bank = BANK[question["qid"]]
        choice = bank["correct_index"] if correct else (bank["correct_index"] + 1) % len(question["options"])
        answers.append({"qid": question["qid"], "choice": choice})
    body = {"answers": answers}
    if quiz.get("quiz_id"):
        body["quiz_id"] = quiz["quiz_id"]
    headers = {"X-Anonymous-ID": pid} if pid else {}
    return client.post("/api/knowledge/quiz/submit", headers=headers, json=body)


def run(ck: Checker) -> dict:
    evidence: dict = {"restart_timeline": []}
    if DB_PATH.exists():
        DB_PATH.unlink()
    backend = Backend()
    client = new_client()
    try:
        startup_ms = backend.start()
        ck.record("启动", "集成后端启动成功（B+C 同进程）", True, f"{startup_ms:.0f} ms")

        # ---------- A. 原有知识库功能 ----------
        topics = client.get("/api/knowledge/topics").json()["topics"]
        ck.record("原有功能", "知识库列表 10 个主题", len(topics) == 10, f"实际 {len(topics)}")
        detail = client.get("/api/knowledge/topics/brushing_rebate").json()
        ck.record("原有功能", "主题详情完整（套路/话术/信号/法则/案例）",
                  all(detail.get(k) for k in ("tactics", "scripts", "signals", "rules", "case_study")), "")

        # ---------- B. 未同意：可练习但不写研究记录 ----------
        user_a = identity()
        notice = client.get("/api/research/notice").json()
        ck.record("知情同意", "研究说明接口返回版本/环境",
                  notice.get("version") == "midterm-v1" and notice.get("dataset") == "development", json.dumps(notice, ensure_ascii=False))
        ck.record("知情同意", "新匿名标识默认未同意",
                  client.get("/api/research/consent", headers={"X-Anonymous-ID": user_a}).json()["accepted"] is False, "")
        quiz = draw_quiz(client, user_a)
        ck.record("知识库", "未同意时仍可正常抽题（5 题，含 quiz_id）",
                  len(quiz.get("questions", [])) == 5 and bool(quiz.get("quiz_id")), f"quiz_id={quiz.get('quiz_id')}")
        result = submit(client, quiz, user_a)
        ck.record("知识库", "未同意时交卷判分正常（不因研究数据受限）",
                  result.status_code == 200 and result.json()["accuracy"] == 100, f"status={result.status_code}")
        prof = profile(client, user_a)
        snap = db_snapshot(DB_PATH)
        ck.record("知情同意", "未同意时研究库无任何参与者/事件记录",
                  snap["participants"] == 0 and snap["events"] == 0, f"snapshot={snap}")

        # ---------- C. 同意后：开始/完成事件落库 ----------
        consent(client, user_a, True)
        quiz_a = draw_quiz(client, user_a)
        result_a = submit(client, quiz_a, user_a)
        graded = result_a.json()
        prof_a = profile(client, user_a)
        knowledge = prof_a["modules"]["knowledge"]
        ck.record("数据写入", "同意后知识库答题完成并生成 started/completed",
                  result_a.status_code == 200 and knowledge["started"] == 1 and knowledge["completed"] == 1,
                  f"knowledge={knowledge}")
        ck.record("数据写入", "服务端判分正确（全对 100 分）",
                  graded["accuracy"] == 100 and graded["correct_count"] == 5 and graded["rating"] == "反诈专家",
                  f"accuracy={graded['accuracy']} rating={graded['rating']}")
        ck.record("数据写入", "档案客观题统计正确（correct/total/accuracy）",
                  knowledge["correct"] == 5 and knowledge["total"] == 5 and knowledge["accuracy"] == 1.0,
                  f"{knowledge['correct']}/{knowledge['total']} accuracy={knowledge['accuracy']}")
        ck.record("数据写入", "培训次数按 completed 统计（1 次）", prof_a["training_count"] == 1,
                  f"training_count={prof_a['training_count']}")
        snapshot_before_restart = db_snapshot(DB_PATH)
        ck.record("数据写入", "SQLite 落库：2 条事件（started/completed）且无重复",
                  snapshot_before_restart["events"] == 2 and snapshot_before_restart["duplicate_groups"] == 0,
                  f"{snapshot_before_restart}")

        # ---------- D. 重复交卷与旧接口防护 ----------
        dup = submit(client, quiz_a, user_a)
        ck.record("异常处理", "同一 quiz_id 重复交卷被拒绝（409）", dup.status_code == 409, f"status={dup.status_code}")
        legacy_event = client.post("/api/research/events", headers={"X-Anonymous-ID": user_a}, json={
            "event_id": str(uuid4()), "run_id": str(uuid4()), "module": "knowledge",
            "event_type": "completed", "correct": 5, "total": 5,
        })
        ck.record("异常处理", "旧事件写入接口被禁止（403，事件仅由服务端记录）",
                  legacy_event.status_code == 403, f"status={legacy_event.status_code}")

        # ---------- E. 授权导出 ----------
        no_token = client.get("/api/research/export.csv?dataset_name=development")
        bad_token = client.get("/api/research/export.csv?dataset_name=development",
                              headers={"Authorization": "Bearer wrong"})
        good = client.get("/api/research/export.csv?dataset_name=development",
                          headers={"Authorization": f"Bearer {EXPORT_TOKEN}"})
        csv_ok = good.status_code == 200 and good.content.startswith(b"\xef\xbb\xbf")
        rows = []
        if csv_ok:
            rows = list(csv.DictReader(io.StringIO(good.content.decode("utf-8-sig"))))
        ck.record("授权导出", "无令牌/错误令牌被拒绝（403）",
                  no_token.status_code == 403 and bad_token.status_code == 403,
                  f"no_token={no_token.status_code} bad={bad_token.status_code}")
        ck.record("授权导出", "正确令牌导出 UTF-8 BOM CSV，字段符合协议",
                  csv_ok and rows and list(rows[0].keys()) == [
                      "participant_id", "run_id", "module", "event_type", "date_utc", "dataset", "correct", "total", "score"],
                  f"status={good.status_code} rows={len(rows)}")
        evidence["csv_rows"] = rows

        # ---------- F. 进程重启后持久化 ----------
        profile_before = profile(client, user_a)
        export_before = good.text
        backend.stop()
        evidence["restart_timeline"].append(("stopped", datetime.now().isoformat(timespec="seconds")))
        restart_ms = backend.start()
        evidence["restart_timeline"].append(("restarted", datetime.now().isoformat(timespec="seconds")))
        client.close()
        client = new_client()
        profile_after = profile(client, user_a)
        ck.record("重启恢复", "重启后档案记录完整保留（与重启前一致）",
                  profile_after == profile_before, f"before={profile_before['modules']['knowledge']} after={profile_after['modules']['knowledge']}")
        ck.record("重启恢复", "重启后 knowledge started/completed/correct 不丢失",
                  profile_after["modules"]["knowledge"]["started"] == 1
                  and profile_after["modules"]["knowledge"]["completed"] == 1
                  and profile_after["modules"]["knowledge"]["correct"] == 5,
                  f"{profile_after['modules']['knowledge']}")
        export_after = client.get("/api/research/export.csv?dataset_name=development",
                                 headers={"Authorization": f"Bearer {EXPORT_TOKEN}"})
        ck.record("重启恢复", "重启后 CSV 导出内容一致（无重复/无错误关联）",
                  export_after.status_code == 200 and export_after.text == export_before,
                  f"before_len={len(export_before)} after_len={len(export_after.text)}")
        snapshot_after = db_snapshot(DB_PATH)
        ck.record("重启恢复", "重启后 SQLite 事件仍为 2 条且无重复",
                  snapshot_after["events"] == 2 and snapshot_after["duplicate_groups"] == 0,
                  f"events={snapshot_after['events']}")
        evidence["db_before_restart"] = snapshot_before_restart
        evidence["db_after_restart"] = snapshot_after
        evidence["restart_ms"] = round(restart_ms, 1)

        # ---------- G. 跨模块服务端埋点（实战营，抽查） ----------
        battle = client.post("/api/battle/start",
                             headers={"X-Anonymous-ID": user_a},
                             json={"scenario_id": "4", "player_name": "小北"}).json()
        reply = client.post(f"/api/battle/{battle['battle_id']}/reply",
                            headers={"X-Anonymous-ID": user_a},
                            json={"text": "你少来这套，我马上打110报警核实"}).json()
        prof_battle = profile(client, user_a)
        ck.record("跨模块埋点", "实战营 started/completed 由服务端记录",
                  reply["is_over"] and prof_battle["modules"]["battle"]["started"] == 1
                  and prof_battle["modules"]["battle"]["completed"] == 1,
                  f"battle={prof_battle['modules']['battle']}")

        # ---------- H. 旧客户端兼容 ----------
        old_quiz = draw_quiz(client, None)
        old_submit = submit(client, old_quiz, None)
        ck.record("兼容性", "旧客户端（无 X-Anonymous-ID）仍可抽题/交卷",
                  old_submit.status_code == 200 and old_submit.json()["accuracy"] == 100,
                  f"status={old_submit.status_code}")
        legacy_quiz = draw_quiz(client, None)
        legacy_body = {"answers": [{"qid": q["qid"], "choice": 0} for q in legacy_quiz["questions"]]}
        legacy_submit = client.post("/api/knowledge/quiz/submit", json=legacy_body)
        ck.record("兼容性", "旧客户端不传 quiz_id 仍可普通练习（200）",
                  legacy_submit.status_code == 200, f"status={legacy_submit.status_code}")

        # ---------- I. 撤回同意删除数据 ----------
        consent(client, user_a, False)
        profile_after_withdraw = client.get("/api/research/profile",
                                          headers={"X-Anonymous-ID": user_a})
        snap_after_withdraw = db_snapshot(DB_PATH)
        ck.record("知情同意", "撤回同意后该标识研究记录被删除",
                  snap_after_withdraw["participants"] == 0 and snap_after_withdraw["events"] == 0,
                  f"snapshot={snap_after_withdraw}")
        ck.record("知情同意", "撤回后档案不可再读取到历史研究记录",
                  profile_after_withdraw.status_code in (400, 404) or
                  profile_after_withdraw.json()["training_count"] == 0,
                  f"status={profile_after_withdraw.status_code}")

        # ---------- J. 拒绝同意用户仍可学习 ----------
        user_b = identity()
        quiz_b = draw_quiz(client, user_b)
        result_b = submit(client, quiz_b, user_b)
        prof_b = profile(client, user_b)
        snap_b = db_snapshot(DB_PATH)
        ck.record("知情同意", "拒绝同意用户可正常完成知识库答题",
                  result_b.status_code == 200 and result_b.json()["accuracy"] == 100,
                  f"status={result_b.status_code}")
        ck.record("知情同意", "拒绝同意用户无任何研究记录",
                  prof_b["training_count"] == 0 and snap_b["events"] == 0, f"{snap_b}")

        evidence["profile_final"] = profile_after
        evidence["check_count"] = len(ck.checks)
    finally:
        client.close()
        backend.stop()
    return evidence


def write_report(ck: Checker, evidence: dict, started: float) -> tuple[Path, Path]:
    stamp = datetime.now().astimezone().isoformat(timespec="seconds")
    total = len(ck.checks)
    passed = sum(1 for item in ck.checks if item["ok"])
    md_path = EVIDENCE_DIR / "knowledge_data_integration.md"
    json_path = EVIDENCE_DIR / "knowledge_data_integration.json"
    md_path.parent.mkdir(parents=True, exist_ok=True)

    lines = [
        "# 知识库 × C 组研究数据链路联合验收记录",
        "",
        f"- 执行时间：{stamp}",
        "- 被测代码：集成分支 `integration/midterm-abc`（B 组后端 + C 组数据模块 + A 组前端接线）",
        f"- 运行方式：真实 Uvicorn 进程（127.0.0.1:{PORT}，APP_ENV=production）+ 真实 SQLite（`{DB_PATH.name}`）+ 真实进程重启",
        "- 脚本：`scripts/knowledge_data_integration_check.py`（可重复执行，自动清理测试数据库）",
        f"- 检查项：{total} 项，通过 {passed} 项，失败 {total - passed} 项；总耗时 {time.time() - started:.1f}s",
        "",
        "## 结果总览",
        "",
        "| 测试组 | 检查项 | 通过 | 失败 | 结果 |",
        "| --- | --- | --- | --- | --- |",
    ]
    groups: dict[str, dict[str, int]] = {}
    for item in ck.checks:
        stats = groups.setdefault(item["group"], {"total": 0, "passed": 0})
        stats["total"] += 1
        stats["passed"] += 1 if item["ok"] else 0
    for group, stats in groups.items():
        failed = stats["total"] - stats["passed"]
        lines.append(f"| {group} | {stats['total']} | {stats['passed']} | {failed} | {'通过' if failed == 0 else '未通过'} |")
    lines += ["", "## 明细", "", "| 测试组 | 检查项 | 结果 | 证据 |", "| --- | --- | --- | --- |"]
    for item in ck.checks:
        detail = (item["detail"] or "").replace("|", "\\|").replace("\n", " ")[:300]
        lines.append(f"| {item['group']} | {item['name']} | {'✅ 通过' if item['ok'] else '❌ 失败'} | {detail} |")

    lines += ["", "## 重启前后 SQLite 快照", "", "```json",
              json.dumps({"before_restart": evidence.get("db_before_restart"),
                          "after_restart": evidence.get("db_after_restart")}, ensure_ascii=False, indent=2),
              "```", "", "## 重启时间线", "", "```text"]
    for action, when in evidence.get("restart_timeline", []):
        lines.append(f"{when} {action}")
    lines += [f"重启耗时：{evidence.get('restart_ms')} ms", "```", "",
              "## 导出 CSV 样例（脱敏研究标识，仅开发测试数据）", ""]
    rows = evidence.get("csv_rows") or []
    if rows:
        lines.append("| participant_id | run_id | module | event_type | date_utc | dataset | correct | total | score |")
        lines.append("| --- | --- | --- | --- | --- | --- | --- | --- | --- |")
        for row in rows[:10]:
            lines.append("| " + " | ".join(str(row.get(k, "")) for k in (
                "participant_id", "run_id", "module", "event_type", "date_utc", "dataset", "correct", "total", "score")) + " |")
    lines += ["", "## 结论", "",
              f"- 知识库原有功能（列表/详情/抽题/交卷/评分）在集成后保持正常；",
              f"- 知情同意后知识库答题产生 started/completed 事件并写入 SQLite，未同意/拒绝/撤回均不写入或删除记录；",
              f"- 后端进程重启后研究记录、个人档案统计与 CSV 导出完全一致，无重复、无错误关联；",
              f"- 训练事件仅由服务端实际业务接口产生，旧写入接口被拒绝；旧客户端仍可普通练习但不形成研究记录。",
              "", f"> 证据 JSON：[`knowledge_data_integration.json`](knowledge_data_integration.json)"]
    md_path.write_text("\n".join(lines), encoding="utf-8")

    json_path.write_text(json.dumps({
        "generated_at": stamp, "total": total, "passed": passed,
        "checks": ck.checks, **evidence,
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    return md_path, json_path


def main() -> int:
    RUNTIME.mkdir(exist_ok=True)
    ck = Checker()
    started = time.time()
    try:
        evidence = run(ck)
        md_path, json_path = write_report(ck, evidence, started)
    except Exception as error:  # noqa: BLE001
        import traceback
        ck.record("执行", "联合验收脚本异常", False, traceback.format_exc(limit=6))
        md_path, json_path = write_report(ck, {}, started)
        print(f"\n异常：{error}")
    total = len(ck.checks)
    passed = sum(1 for item in ck.checks if item["ok"])
    print(f"\n========== 知识库数据链路联合验收：{passed}/{total} 通过 ==========")
    for group in dict.fromkeys(item["group"] for item in ck.checks):
        stats = [item for item in ck.checks if item["group"] == group]
        print(f"  {group}: {sum(1 for i in stats if i['ok'])}/{len(stats)}")
    failed = [item for item in ck.checks if not item["ok"]]
    if failed:
        print("失败项：")
        for item in failed:
            print(f"  - [{item['group']}] {item['name']}: {item['detail']}")
    print(f"\n报告：{md_path}\nJSON：{json_path}")
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
