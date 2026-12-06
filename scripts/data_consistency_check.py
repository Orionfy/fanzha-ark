"""P2 数据一致性专项（隔离实例 + 合成 UUID，仅本地测试库）。

覆盖：
1. 同一匿名用户连续多次训练；2. 多用户并发提交；3. 同意后写入事件；4. 拒绝不产生记录；
5. 撤回按现有规则删除；6. 档案读取与事件写入并发；7. 运行中在线备份；8. 恢复备份后数据完整性。
不修改 C 组数据协议/同意语义/事件字段，仅通过现有 HTTP 接口与只读 SQL 校验。
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import subprocess
import sys
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
PS = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File"]
OUT_DIR = ROOT / "docs" / "evidence" / "round6"
PY = ROOT / "theater-module" / "anti-fraud-game" / ".venv" / "Scripts" / "python.exe"


class Checker:
    def __init__(self) -> None:
        self.results: list[dict] = []

    def record(self, name: str, ok: bool, detail: str = "") -> None:
        self.results.append({"name": name, "ok": bool(ok), "detail": detail})
        print(f"[{'PASS' if ok else 'FAIL'}] {name} :: {detail}")


def headers(uid: str, slot: int) -> dict:
    return {"X-Anonymous-ID": uid, "X-Forwarded-For": f"10.70.{slot % 200}.{(slot % 200) + 1}"}


def health_ok(base: str) -> bool:
    try:
        return httpx.get(base + "/api/health", timeout=3, trust_env=False).status_code == 200
    except Exception:  # noqa: BLE001
        return False


def wait_health(base: str, want: bool, timeout: float = 60) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        if health_ok(base) == want:
            return True
        time.sleep(1.0)
    return False


def submit_training(client: httpx.Client, uid: str, slot: int) -> httpx.Response:
    quiz = client.get("/api/knowledge/quiz?count=2", headers=headers(uid, slot))
    quiz.raise_for_status()
    data = quiz.json()
    answers = [{"qid": q["qid"], "choice": 0} for q in data["questions"]]
    return client.post("/api/knowledge/quiz/submit", headers=headers(uid, slot),
                       json={"quiz_id": data["quiz_id"], "answers": answers})


def db_query(db_path: Path, sql: str, params: tuple = ()) -> list[sqlite3.Row]:
    con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True, timeout=10)
    con.row_factory = sqlite3.Row
    try:
        return con.execute(sql, params).fetchall()
    finally:
        con.close()


def participant_stats(db_path: Path, uid: str) -> dict:
    rows = db_query(db_path,
                    "SELECT module, event_type, COUNT(*) AS n FROM events WHERE participant_id=? "
                    "GROUP BY module, event_type", (uid,))
    return {(row["module"], row["event_type"]): row["n"] for row in rows}


def run_ps(script: str, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run([*PS, str(ROOT / "scripts" / script), *args],
                          capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180)


def start_backend_detached(port: int, data_dir: str) -> subprocess.Popen:
    return subprocess.Popen(
        [*PS, str(ROOT / "scripts" / "start_demo.ps1"), "-Port", str(port), "-DataDir", data_dir],
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://127.0.0.1:8050")
    parser.add_argument("--port", type=int, default=8050)
    parser.add_argument("--db", default=str(ROOT / "runtime" / "round6" / "data" / "research.sqlite3"))
    parser.add_argument("--data-dir", default="runtime\\round6\\data")
    parser.add_argument("--backup-label", default="round6-consistency")
    parser.add_argument("--out-dir", default=str(OUT_DIR))
    args = parser.parse_args()
    base = args.base_url.rstrip("/")
    db_path = Path(args.db)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    checker = Checker()
    assert health_ok(base), "隔离后端未运行"

    user_a = str(uuid.uuid4())
    user_b = str(uuid.uuid4())
    user_c = str(uuid.uuid4())
    concurrent_users = [str(uuid.uuid4()) for _ in range(10)]

    with httpx.Client(base_url=base, timeout=25, trust_env=False) as client:
        # 1. 同一用户连续多次训练
        client.put("/api/research/consent", headers=headers(user_a, 1),
                   json={"accepted": True, "version": "midterm-v1"})
        for slot in range(3):
            response = submit_training(client, user_a, 10 + slot)
            checker.record(f"同一用户第 {slot + 1} 次训练提交", response.status_code == 200,
                           f"HTTP {response.status_code}")
        profile_a = client.get("/api/research/profile", headers=headers(user_a, 1)).json()
        knowledge_a = profile_a["modules"]["knowledge"]
        checker.record("同一用户 3 次训练档案计数正确",
                       knowledge_a["started"] == 3 and knowledge_a["completed"] == 3
                       and profile_a["training_count"] == 3,
                       f"knowledge={knowledge_a} training_count={profile_a['training_count']}")
        stats_a = participant_stats(db_path, user_a)
        checker.record("同一用户事件无重复（started=3, completed=3）",
                       stats_a.get(("knowledge", "started")) == 3
                       and stats_a.get(("knowledge", "completed")) == 3, f"stats={stats_a}")
        length_a = len(db_query(db_path, "SELECT run_id FROM server_runs WHERE participant_id=? "
                                          "AND module='knowledge'", (user_a,)))
        checker.record("同一用户每次训练 run_id 唯一（无覆盖/重复）", length_a == 3, f"runs={length_a}")

        # 2. 多用户并发提交
        def concurrent_train(item):
            slot, uid = item
            with httpx.Client(base_url=base, timeout=25, trust_env=False) as worker:
                worker.put("/api/research/consent", headers=headers(uid, 100 + slot),
                           json={"accepted": True, "version": "midterm-v1"})
                return uid, [submit_training(worker, uid, 100 + slot).status_code for _ in range(2)]

        with ThreadPoolExecutor(max_workers=10) as pool:
            outcomes = list(pool.map(concurrent_train, enumerate(concurrent_users)))
        all_ok = all(all(code == 200 for code in codes) for _uid, codes in outcomes)
        checker.record("10 用户并发各完成 2 次训练全部成功", all_ok,
                       f"{sum(len(c) for _u, c in outcomes)} 次提交")
        isolated = True
        for uid in concurrent_users:
            stats = participant_stats(db_path, uid)
            if stats.get(("knowledge", "completed")) != 2 or stats.get(("knowledge", "started")) != 2:
                isolated = False
        checker.record("多用户数据互不串扰（每用户 completed=2）", isolated,
                       "逐 UUID 校验事件归属")

        # 3/4. 拒绝同意不产生记录
        client.put("/api/research/consent", headers=headers(user_b, 2),
                   json={"accepted": False, "version": "midterm-v1"})
        response_b = submit_training(client, user_b, 20)
        profile_b = client.get("/api/research/profile", headers=headers(user_b, 2)).json()
        stats_b = participant_stats(db_path, user_b)
        checker.record("拒绝同意后仍可正常答题（业务不被阻断）", response_b.status_code == 200,
                       f"HTTP {response_b.status_code}")
        checker.record("拒绝同意不产生研究记录",
                       not stats_b and profile_b["modules"]["knowledge"]["completed"] == 0,
                       f"events={stats_b} profile_completed={profile_b['modules']['knowledge']['completed']}")

        # 5. 撤回同意按现有规则处理
        client.put("/api/research/consent", headers=headers(user_c, 3),
                   json={"accepted": True, "version": "midterm-v1"})
        submit_training(client, user_c, 30)
        before_c = participant_stats(db_path, user_c)
        client.put("/api/research/consent", headers=headers(user_c, 3),
                   json={"accepted": False, "version": "midterm-v1"})
        after_c = participant_stats(db_path, user_c)
        participants_c = db_query(db_path, "SELECT COUNT(*) AS n FROM participants WHERE id=?", (user_c,))
        profile_c = client.get("/api/research/profile", headers=headers(user_c, 3)).json()
        checker.record("撤回前已产生研究事件", bool(before_c), f"events={before_c}")
        checker.record("撤回同意后研究记录被删除（现有规则）",
                       not after_c and participants_c[0]["n"] == 0,
                       f"events_after={after_c} participant_rows={participants_c[0]['n']}")
        checker.record("撤回后档案不再显示历史训练", profile_c["training_count"] == 0,
                       f"training_count={profile_c['training_count']}")

        # 6. 档案读取与事件写入并发（同一用户）
        before_concurrent = client.get("/api/research/profile", headers=headers(user_a, 1)).json()["modules"]["knowledge"]["completed"]

        def read_profile(_):
            with httpx.Client(base_url=base, timeout=25, trust_env=False) as worker:
                return worker.get("/api/research/profile", headers=headers(user_a, 200)).status_code

        def write_event(slot):
            with httpx.Client(base_url=base, timeout=25, trust_env=False) as worker:
                return submit_training(worker, user_a, 300 + slot).status_code

        with ThreadPoolExecutor(max_workers=10) as pool:
            futures = [pool.submit(read_profile, i) for i in range(10)]
            futures += [pool.submit(write_event, i) for i in range(10)]
            codes = [future.result() for future in futures]
        after_concurrent = client.get("/api/research/profile", headers=headers(user_a, 1)).json()["modules"]["knowledge"]["completed"]
        checker.record("读取档案与写入事件并发无失败", all(code == 200 for code in codes), f"codes={sorted(set(codes))}")
        checker.record("并发写入后档案计数准确", after_concurrent == before_concurrent + 10,
                       f"{before_concurrent} -> {after_concurrent}")

        # 7. 运行中在线备份（备份前记录）
        backup_result = subprocess.run(
            [str(PY), str(ROOT / "scripts" / "demo_db_tool.py"), "backup",
             "--src", str(db_path), "--dst", str(out_dir / "backup_snapshot.sqlite3")],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
        backup_info = json.loads(backup_result.stdout)
        checker.record("后端运行中在线备份成功且 integrity=ok",
                       backup_info.get("ok") and backup_info.get("integrity") == "ok",
                       f"rows={backup_info.get('row_counts')}")
        snapshot_counts = db_query(out_dir / "backup_snapshot.sqlite3",
                                   "SELECT COUNT(*) AS n FROM events")[0]["n"]
        live_counts = db_query(db_path, "SELECT COUNT(*) AS n FROM events")[0]["n"]
        checker.record("备份行数与运行中数据库一致", snapshot_counts == live_counts,
                       f"backup={snapshot_counts} live={live_counts}")

    # 8. 停止 → 恢复备份 → 启动 → 校验（回到备份快照状态）
    snapshot_user_a_completed = db_query(
        out_dir / "backup_snapshot.sqlite3",
        "SELECT COUNT(*) AS n FROM events WHERE participant_id=? AND module='knowledge' AND event_type='completed'",
        (user_a,))[0]["n"]
    stop = run_ps("stop_demo.ps1", "-Port", str(args.port))
    stopped = wait_health(base, want=False, timeout=30)
    checker.record("恢复前停止后端", stop.returncode == 0 and stopped, f"exit={stop.returncode}")
    # 用目录形式恢复：备份文件所在目录需要含 research.sqlite3，这里手工构造目录
    restore_dir = out_dir / "restore_snapshot"
    restore_dir.mkdir(parents=True, exist_ok=True)
    (restore_dir / "research.sqlite3").write_bytes((out_dir / "backup_snapshot.sqlite3").read_bytes())
    restore = run_ps("restore_demo.ps1", "-BackupPath", str(restore_dir), "-Port", str(args.port))
    checker.record("恢复备份成功", restore.returncode == 0, f"exit={restore.returncode}")
    proc = start_backend_detached(args.port, args.data_dir)
    checker.record("恢复后后端重新启动", wait_health(base, want=True, timeout=90), f"launcher={proc.pid}")
    with httpx.Client(base_url=base, timeout=20, trust_env=False) as client:
        profile_after = client.get("/api/research/profile", headers=headers(user_a, 1)).json()
        knowledge_after = profile_after["modules"]["knowledge"]["completed"]
    checker.record("恢复后数据与备份快照一致（用户A completed）", knowledge_after == snapshot_user_a_completed,
                   f"snapshot={snapshot_user_a_completed} restored={knowledge_after}")
    integrity = db_query(db_path, "PRAGMA integrity_check")[0][0]
    checker.record("恢复后数据库完整性正常", integrity == "ok", f"integrity={integrity}")
    no_b = participant_stats(db_path, user_b)
    checker.record("恢复后未混入拒绝同意用户数据", not no_b, f"events={no_b}")

    passed = sum(1 for item in checker.results if item["ok"])
    failed = len(checker.results) - passed
    report = {
        "generatedAt": datetime.now().astimezone().isoformat(timespec="seconds"),
        "baseUrl": base,
        "dbPath": str(db_path),
        "summary": {"pass": passed, "fail": failed},
        "results": checker.results,
    }
    (out_dir / "data_consistency.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = ["# P2 数据一致性专项报告（隔离实例）", "",
             f"- 时间：{report['generatedAt']}",
             f"- 目标：`{base}`；数据库：`{db_path}`（合成 UUID，无真实用户数据）",
             f"- 结果：**{passed} PASS / {failed} FAIL**", "",
             "| 检查项 | 结果 | 详情 |", "| --- | --- | --- |"]
    for item in checker.results:
        lines.append(f"| {item['name']} | {'PASS' if item['ok'] else 'FAIL'} | {item['detail']} |")
    (out_dir / "data_consistency.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"\n===== {passed} PASS / {failed} FAIL =====")
    print(f"报告：{out_dir / 'data_consistency.md'}")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
