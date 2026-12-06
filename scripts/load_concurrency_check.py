"""P1 并发与负载测试（受控、逐级递增，仅本地隔离环境）。

测试对象：健康接口、四模块内容读取、知识库答题提交（C 组研究写入）、个人档案读取、
并发读写混合、连续请求稳定性。
输出：docs/evidence/round6/concurrency.json / concurrency.md（含并发量、请求量、成功/失败、
客户端错误/服务端错误/环境错误、P50/P95）。

安全约束：只访问 --base-url 指定的本地隔离实例；每个虚拟客户端使用独立 X-Forwarded-For
（隔离实例 TRUST_PROXY_HEADERS=1），避免限流误判；不使用真实用户数据。
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "docs" / "evidence" / "round6"


class Metrics:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.latencies: list[float] = []
        self.success = 0
        self.client_errors = 0
        self.server_errors = 0
        self.env_errors = 0
        self.samples: list[str] = []

    def add(self, ok: bool, latency: float, status: int | None, error: str = "") -> None:
        with self.lock:
            self.latencies.append(latency)
            if ok:
                self.success += 1
            elif status is not None and 400 <= status < 500:
                self.client_errors += 1
                if len(self.samples) < 5:
                    self.samples.append(f"HTTP {status}: {error[:160]}")
            elif status is not None and status >= 500:
                self.server_errors += 1
                if len(self.samples) < 5:
                    self.samples.append(f"HTTP {status}: {error[:160]}")
            else:
                self.env_errors += 1
                if len(self.samples) < 5:
                    self.samples.append(f"ENV: {error[:160]}")

    def summary(self) -> dict:
        values = sorted(self.latencies)
        def percentile(p: float) -> float:
            if not values:
                return 0.0
            index = min(len(values) - 1, max(0, int(round((p / 100) * (len(values) - 1)))))
            return round(values[index], 2)
        total = len(values)
        return {
            "requests": total,
            "success": self.success,
            "clientErrors": self.client_errors,
            "serverErrors": self.server_errors,
            "environmentErrors": self.env_errors,
            "failureTotal": self.client_errors + self.server_errors + self.env_errors,
            "errorSamples": self.samples,
            "p50Ms": percentile(50),
            "p95Ms": percentile(95),
            "p99Ms": percentile(99),
            "maxMs": round(values[-1], 2) if values else 0.0,
        }


def client_for(base: str, worker: int, test_id: int) -> tuple[httpx.Client, dict]:
    suffix = (test_id * 37 + worker) % 240 + 1
    headers = {"X-Forwarded-For": f"10.{test_id % 200}.{worker % 240}.{suffix}"}
    client = httpx.Client(base_url=base, timeout=20, trust_env=False, headers=headers)
    return client, headers


def timed_call(fn) -> tuple[bool, float, int | None, str]:
    start = time.perf_counter()
    try:
        response = fn()
        elapsed = (time.perf_counter() - start) * 1000
        ok = 200 <= response.status_code < 300
        detail = ""
        if not ok:
            detail = response.text[:300]
        return ok, elapsed, response.status_code, detail
    except Exception as error:  # noqa: BLE001
        elapsed = (time.perf_counter() - start) * 1000
        return False, elapsed, None, f"{type(error).__name__}: {error}"


def run_cases(base: str, test_id: int, name: str, levels: list[int], total: int, operation) -> list[dict]:
    results = []
    for concurrency in levels:
        metrics = Metrics()
        counters = list(range(total))
        started = time.perf_counter()

        def worker(index: int) -> None:
            client, _headers = client_for(base, index, test_id + concurrency)
            try:
                ok, elapsed, status, detail = timed_call(lambda: operation(client, index))
                metrics.add(ok, elapsed, status, detail)
            finally:
                client.close()

        with ThreadPoolExecutor(max_workers=concurrency) as pool:
            list(pool.map(worker, counters))
        wall = (time.perf_counter() - started) * 1000
        item = {
            "test": name,
            "concurrency": concurrency,
            "wallMs": round(wall, 2),
            "throughputRps": round(total / (wall / 1000), 2) if wall else 0,
            **metrics.summary(),
        }
        results.append(item)
        print(f"[{name}] concurrency={concurrency} total={item['requests']} "
              f"success={item['success']} fail={item['failureTotal']} "
              f"p50={item['p50Ms']}ms p95={item['p95Ms']}ms")
    return results


def knowledge_submit_once(client: httpx.Client, anonymous_id: str) -> httpx.Response:
    quiz = client.get("/api/knowledge/quiz?count=2",
                      headers={"X-Anonymous-ID": anonymous_id})
    quiz.raise_for_status()
    data = quiz.json()
    answers = [{"qid": question["qid"], "choice": 0} for question in data["questions"]]
    return client.post("/api/knowledge/quiz/submit",
                       headers={"X-Anonymous-ID": anonymous_id},
                       json={"quiz_id": data["quiz_id"], "answers": answers})


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://127.0.0.1:8050")
    parser.add_argument("--levels", default="1,5,10,20")
    parser.add_argument("--sustained-seconds", type=int, default=15)
    parser.add_argument("--out-dir", default=str(OUT_DIR))
    args = parser.parse_args()
    base = args.base_url.rstrip("/")
    levels = [int(value) for value in args.levels.split(",")]
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    health = httpx.get(base + "/api/health", timeout=10, trust_env=False)
    health.raise_for_status()
    env_info = {"baseUrl": base, "health": health.json()}

    content_paths = ["/api/scenarios", "/api/battle/scenarios", "/api/soup/puzzles", "/api/knowledge/topics"]
    results: list[dict] = []

    # A. 健康接口
    results += run_cases(base, 1, "health", levels, 40,
                         lambda client, index: client.get("/api/health"))

    # B. 四模块内容
    results += run_cases(base, 2, "content_read", levels, 60,
                         lambda client, index: client.get(content_paths[index % len(content_paths)]))

    # 为知识库/研究链路准备独立匿名用户（合成 UUID，无真实用户数据）
    workers = max(levels)
    anonymous_ids = [str(uuid.uuid4()) for _ in range(workers)]
    consent_clients = []
    for worker in range(workers):
        client, _ = client_for(base, worker, 900)
        response = client.put("/api/research/consent", headers={"X-Anonymous-ID": anonymous_ids[worker]},
                              json={"accepted": True, "version": "midterm-v1"})
        consent_clients.append((client, response.status_code))
    consent_status = sorted({code for _client, code in consent_clients})
    for client, _code in consent_clients:
        client.close()

    def operation_submit(client: httpx.Client, index: int):
        return knowledge_submit_once(client, anonymous_ids[index % workers])

    results += run_cases(base, 3, "knowledge_submit_research_write", levels, max(8, workers * 2),
                         operation_submit)
    results += run_cases(base, 4, "profile_read", levels, 40,
                         lambda client, index: client.get(
                             "/api/research/profile",
                             headers={"X-Anonymous-ID": anonymous_ids[index % workers]}))

    def operation_mixed(client: httpx.Client, index: int):
        if index % 2 == 0:
            return client.get(content_paths[index % len(content_paths)])
        return knowledge_submit_once(client, anonymous_ids[index % workers])

    results += run_cases(base, 5, "mixed_sqlite_read_write", levels, 40, operation_mixed)

    # F. 连续请求稳定性（固定并发 10，持续 N 秒）
    sustained = {"test": "sustained_10_concurrency", "seconds": args.sustained_seconds}
    metrics = Metrics()
    stop_at = time.time() + args.sustained_seconds
    started = time.perf_counter()

    def sustained_worker(worker: int) -> None:
        client, _ = client_for(base, worker, 777)
        counter = 0
        try:
            while time.time() < stop_at:
                index = worker * 1000 + counter
                if counter % 5 == 0:
                    operation = lambda: client.get("/api/health")  # noqa: E731
                elif counter % 5 == 1:
                    operation = lambda: client.get(content_paths[index % len(content_paths)])  # noqa: E731
                elif counter % 5 == 2:
                    operation = lambda: knowledge_submit_once(client, anonymous_ids[worker % workers])  # noqa: E731
                else:
                    operation = lambda: client.get("/api/research/profile",  # noqa: E731
                                                   headers={"X-Anonymous-ID": anonymous_ids[worker % workers]})
                ok, elapsed, status, detail = timed_call(operation)
                metrics.add(ok, elapsed, status, detail)
                counter += 1
                time.sleep(0.05)
        finally:
            client.close()

    with ThreadPoolExecutor(max_workers=10) as pool:
        list(pool.map(sustained_worker, range(10)))
    wall = (time.perf_counter() - started) * 1000
    sustained.update({"concurrency": 10, "wallMs": round(wall, 2),
                      "throughputRps": round(len(metrics.latencies) / (wall / 1000), 2) if wall else 0})
    sustained.update(metrics.summary())

    # 逐级递增判定
    regression = []
    by_test: dict[str, list[dict]] = {}
    for item in results:
        by_test.setdefault(item["test"], []).append(item)
    for name, rows in by_test.items():
        rows.sort(key=lambda row: row["concurrency"])
        p95_values = [row["p95Ms"] for row in rows]
        if len(p95_values) >= 2 and p95_values[-1] > p95_values[0] * 5 and p95_values[-1] > 500:
            regression.append(f"{name}: P95 从 {p95_values[0]}ms 增长到 {p95_values[-1]}ms")
    server_error_total = sum(row["serverErrors"] for row in results) + sustained["serverErrors"]
    env_error_total = sum(row["environmentErrors"] for row in results) + sustained["environmentErrors"]

    report = {
        "generatedAt": datetime.now().astimezone().isoformat(timespec="seconds"),
        "environment": env_info,
        "levels": levels,
        "secondsToRun": args.sustained_seconds,
        "consentSetupStatus": consent_status,
        "results": results,
        "sustained": sustained,
        "conclusions": {
            "serverErrorTotal": server_error_total,
            "environmentErrorTotal": env_error_total,
            "latencyRegressionFlags": regression,
            "sqliteLockObserved": server_error_total > 0,
        },
    }
    json_path = out_dir / "concurrency.json"
    json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    lines = ["# P1 并发与负载测试报告（隔离实例）", "",
             f"- 时间：{report['generatedAt']}",
             f"- 目标：`{base}`（本地隔离，仅合成数据；每虚拟客户端独立 X-Forwarded-For 避开限流误判）",
             f"- 并发级别：{levels}；连续稳定性：10 并发 × {args.sustained_seconds}s",
             f"- 结论：服务端错误 {server_error_total}；环境错误 {env_error_total}；"
             f"SQLite 锁错误={'观察到' if server_error_total else '未观察到'}",
             ""]
    if regression:
        lines.append("**P95 回归告警：**")
        lines.extend(f"- {item}" for item in regression)
        lines.append("")
    lines += ["| 测试 | 并发 | 请求 | 成功 | 4xx | 5xx | 环境错误 | P50(ms) | P95(ms) | P99(ms) | RPS |",
              "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for item in results:
        lines.append(
            f"| {item['test']} | {item['concurrency']} | {item['requests']} | {item['success']} | "
            f"{item['clientErrors']} | {item['serverErrors']} | {item['environmentErrors']} | "
            f"{item['p50Ms']} | {item['p95Ms']} | {item['p99Ms']} | {item['throughputRps']} |")
    lines.append(f"| {sustained['test']} | 10 | {sustained['requests']} | {sustained['success']} | "
                 f"{sustained['clientErrors']} | {sustained['serverErrors']} | {sustained['environmentErrors']} | "
                 f"{sustained['p50Ms']} | {sustained['p95Ms']} | {sustained['p99Ms']} | {sustained['throughputRps']} |")
    if server_error_total or env_error_total:
        lines += ["", "## 错误样例", ""]
        samples = []
        for item in results:
            samples.extend(item["errorSamples"])
        samples.extend(sustained["errorSamples"])
        lines.extend(f"- `{sample}`" for sample in samples[:15])
    md_path = out_dir / "concurrency.md"
    md_path.write_text("\n".join(lines), encoding="utf-8")
    print(f"\n报告：{md_path}")
    print(f"JSON：{json_path}")
    print(f"服务端错误={server_error_total} 环境错误={env_error_total}")
    return 0 if server_error_total == 0 and env_error_total == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
