"""P4 故障注入与恢复（独立实例，端口 8052/8053；不影响公网演示数据）。

注入项：后端异常退出、SQLite 不可用、数据库写锁、端口占用、错误配置、
备份损坏、恢复失败、网络中断（请求中途杀进程）。
每项记录：注入方式 / 预期 / 实际 / 恢复结果；输出 fault_injection.json/md。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import socket
import sqlite3
import subprocess
import sys
import threading
import time
import uuid
from datetime import datetime
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
PS = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File"]
PY = ROOT / "theater-module" / "anti-fraud-game" / ".venv" / "Scripts" / "python.exe"
OUT_DIR = ROOT / "docs" / "evidence" / "round6"


def run_ps(script: str, *args: str, timeout: int = 180) -> subprocess.CompletedProcess:
    return subprocess.run([*PS, str(ROOT / "scripts" / script), *args],
                          capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)


def start_demo_detached(port: int, data_dir: str) -> subprocess.Popen:
    return subprocess.Popen(
        [*PS, str(ROOT / "scripts" / "start_demo.ps1"), "-Port", str(port), "-DataDir", data_dir],
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def health_status(base: str, timeout: float = 3) -> int | None:
    try:
        return httpx.get(base + "/api/health", timeout=timeout, trust_env=False).status_code
    except Exception:  # noqa: BLE001
        return None


def wait_health(base: str, want: bool, timeout: float = 60) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        status = health_status(base)
        if (status == 200) == want:
            return True
        time.sleep(1.0)
    return False


def get_json(url: str, timeout: float = 20) -> dict:
    with httpx.Client(timeout=timeout, trust_env=False) as client:
        response = client.get(url)
        return {"status": response.status_code, "headers": dict(response.headers),
                "body": response.text[:300]}


def port_listeners(port: int) -> int:
    output = subprocess.run(["powershell", "-NoProfile", "-Command",
                             f"(Get-NetTCPConnection -LocalPort {port} -State Listen -ErrorAction SilentlyContinue | Measure-Object).Count"],
                            capture_output=True, text=True, timeout=60).stdout.strip()
    try:
        return int(output)
    except ValueError:
        return -1


def uvicorn_count(port: int) -> int:
    script = (
        f"@(Get-CimInstance Win32_Process | Where-Object {{ $_.CommandLine -match 'uvicorn api:app' "
        f"-and $_.CommandLine -match '--port {port}(\\s|$)' }}).Count"
    )
    output = subprocess.run(["powershell", "-NoProfile", "-Command", script],
                            capture_output=True, text=True, timeout=60).stdout.strip()
    try:
        return int(output)
    except ValueError:
        return -1


def kill_current_listener(port: int) -> int | None:
    """结束当前实际监听指定端口的进程（不依赖可能过期的 PID 记录）。"""
    script = (f"(Get-NetTCPConnection -LocalPort {port} -State Listen -ErrorAction SilentlyContinue "
              f"| Select-Object -First 1).OwningProcess")
    output = subprocess.run(["powershell", "-NoProfile", "-Command", script],
                            capture_output=True, text=True, timeout=60).stdout.strip()
    pid = int(output) if output else None
    if pid:
        subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True, timeout=30)
    return pid


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8052)
    parser.add_argument("--occupied-port", type=int, default=8053)
    parser.add_argument("--data-dir", default="runtime\\round6\\fault-data")
    parser.add_argument("--out-dir", default=str(OUT_DIR))
    args = parser.parse_args()
    port = args.port
    base = f"http://127.0.0.1:{port}"
    data_dir = ROOT / args.data_dir
    data_dir.mkdir(parents=True, exist_ok=True)
    db_path = data_dir / "research.sqlite3"
    if not db_path.exists():
        db_path.touch()
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    scenarios: list[dict] = []

    def record(name: str, injection: str, expected: str, actual: str, recovered: bool) -> None:
        scenarios.append({"name": name, "injection": injection, "expected": expected,
                          "actual": actual, "recovered": recovered})
        print(f"[{'RECOVERED' if recovered else 'NOT-RECOVERED'}] {name} :: {actual}")

    # 确保端口未被占用
    owner = subprocess.run(["powershell", "-NoProfile", "-Command",
                            f"(Get-NetTCPConnection -LocalPort {port} -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1).OwningProcess"],
                           capture_output=True, text=True, timeout=60).stdout.strip()
    if owner:
        run_ps("stop_demo.ps1", "-Port", str(port))
        time.sleep(2)
    run_ps("start_demo.ps1", "-Port", str(port), "-DataDir", args.data_dir) if False else None
    start_demo_detached(port, args.data_dir)
    initialized = wait_health(base, want=True, timeout=60)
    record("初始启动", "start_demo.ps1 启动隔离实例", "健康检查 200", f"health_ok={initialized}", initialized)

    # 1. 后端异常退出（杀当前实际监听进程，不依赖可能过期的 PID 记录）
    pid_file = ROOT / "runtime" / "demo" / "pids" / f"backend-{port}.json"
    killed = kill_current_listener(port)
    time.sleep(0.5)
    down = wait_health(base, want=False, timeout=30)
    stale = pid_file.exists()
    start_demo_detached(port, args.data_dir)
    restarted = wait_health(base, want=True, timeout=90)
    listeners = port_listeners(port)
    processes = uvicorn_count(port)
    record("后端异常退出", f"强制结束当前监听进程 PID={killed}", "健康检查变不可用；重启后恢复且无重复监听",
           f"killed={killed} down={down} stale_pid_file={stale} restarted={restarted} listeners={listeners} "
           f"uvicorn_processes={processes}（venv 启动器+监听进程=2 属正常）",
           down and restarted and listeners == 1 and processes <= 2)

    # 2. SQLite 不可用
    backup_db = data_dir / "research.sqlite3.bak"
    shutil.move(str(db_path), str(backup_db))
    db_path.mkdir()
    time.sleep(0.3)
    liveness = get_json(base + "/api/health")
    readiness = get_json(base + "/api/health/ready")
    profile = get_json(base + "/api/research/profile",
                       timeout=25) if False else None
    with httpx.Client(base_url=base, timeout=25, trust_env=False) as client:
        profile = client.get("/api/research/profile",
                             headers={"X-Anonymous-ID": "77777777-7777-4777-8777-777777777777"})
        profile_status = profile.status_code
        profile_text = profile.text[:200]
        retry_after = profile.headers.get("retry-after")
    db_path.rmdir()
    shutil.move(str(backup_db), str(db_path))
    time.sleep(0.3)
    recovered_ready = get_json(base + "/api/health/ready")
    record("SQLite 不可用", "将研究数据库替换为同名目录",
           "liveness 仍 200；readiness 503 degraded；研究接口 503 + Retry-After；恢复文件后就绪恢复",
           f"liveness={liveness['status']} readiness={readiness['status']}({readiness['body'][:80]}) "
           f"research_profile={profile_status} retry_after={retry_after} recovered={recovered_ready['status']}",
           liveness["status"] == 200 and readiness["status"] == 503 and profile_status == 503
           and recovered_ready["status"] == 200)

    # 3. 数据库写锁
    uid = str(uuid.uuid4())
    with httpx.Client(base_url=base, timeout=20, trust_env=False) as client:
        init = client.put("/api/research/consent", headers={"X-Anonymous-ID": uid},
                          json={"accepted": True, "version": "midterm-v1"})
    holder = sqlite3.connect(str(db_path), timeout=10)
    holder.execute("BEGIN IMMEDIATE")
    started = time.perf_counter()
    try:
        with httpx.Client(base_url=base, timeout=30, trust_env=False) as client:
            locked = client.put("/api/research/consent",
                                headers={"X-Anonymous-ID": str(uuid.uuid4())},
                                json={"accepted": True, "version": "midterm-v1"})
            locked_status = locked.status_code
            locked_retry = locked.headers.get("retry-after")
            locked_text = locked.text[:160]
        elapsed = round(time.perf_counter() - started, 2)
    finally:
        holder.rollback()
        holder.close()
    time.sleep(0.5)
    with httpx.Client(base_url=base, timeout=20, trust_env=False) as client:
        after = client.put("/api/research/consent", headers={"X-Anonymous-ID": str(uuid.uuid4())},
                           json={"accepted": True, "version": "midterm-v1"})
    record("数据库写锁", "独立连接 BEGIN IMMEDIATE 持有写锁，期间提交研究写入",
           "写入在超时后返回 503 + Retry-After（而非 500）；释放后恢复 200",
           f"locked_status={locked_status} retry_after={locked_retry} elapsed={elapsed}s "
           f"after_release={after.status_code} body={locked_text}",
           locked_status == 503 and locked_retry == "5" and after.status_code == 200)

    # 4. 端口占用
    dummy = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    dummy.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        dummy.bind(("127.0.0.1", args.occupied_port))
        dummy.listen(1)
        occupied = run_ps("start_demo.ps1", "-Port", str(args.occupied_port), "-DataDir", args.data_dir)
        still_occupied = port_listeners(args.occupied_port)
    finally:
        dummy.close()
    record("端口占用", f"独立 socket 占用 {args.occupied_port} 后执行启动脚本",
           "启动退出码 2 且提示占用，不误杀占用进程",
           f"exit={occupied.returncode} listeners_after={still_occupied}",
           occupied.returncode == 2 and still_occupied == 1)

    # 5. 错误配置
    env = dict(**__import__("os").environ)
    env["RATE_LIMIT_PER_MINUTE"] = "not-a-number"
    bad_config = subprocess.run([str(PY), "-c", "import config; print(config.RATE_LIMIT_PER_MINUTE)"],
                                cwd=str(ROOT / "theater-module" / "anti-fraud-game"),
                                capture_output=True, text=True, encoding="utf-8", errors="replace",
                                env=env, timeout=60)
    error_text = (bad_config.stderr or "")[-400:]
    record("错误配置", "启动前设置 RATE_LIMIT_PER_MINUTE=not-a-number",
           "进程拒绝启动并输出明确配置错误",
           f"exit={bad_config.returncode} stderr={error_text[:200]}",
           bad_config.returncode != 0 and "RATE_LIMIT_PER_MINUTE" in error_text)

    # 6. 损坏备份
    corrupt_dir = out_dir / "corrupt_backup"
    corrupt_dir.mkdir(parents=True, exist_ok=True)
    (corrupt_dir / "research.sqlite3").write_text("not a sqlite db", encoding="utf-8")
    hash_before = hashlib.sha256(db_path.read_bytes()).hexdigest()
    run_ps("stop_demo.ps1", "-Port", str(port))
    wait_health(base, want=False, timeout=30)
    corrupt_restore = run_ps("restore_demo.ps1", "-BackupPath", str(corrupt_dir), "-Port", str(port))
    hash_after = hashlib.sha256(db_path.read_bytes()).hexdigest()
    record("备份文件损坏", "构造内容非 SQLite 的备份目录后执行恢复",
           "恢复被拒绝（非零退出），原数据库不被覆盖",
           f"exit={corrupt_restore.returncode} db_unchanged={hash_before == hash_after}",
           corrupt_restore.returncode != 0 and hash_before == hash_after)

    # 7. 恢复失败（备份不存在）+ 运行中恢复拒绝
    missing_restore = run_ps("restore_demo.ps1", "-BackupPath", "runtime\\round6\\no-such-backup", "-Port", str(port))
    start_demo_detached(port, args.data_dir)
    wait_health(base, want=True, timeout=90)
    while_running_restore = run_ps("restore_demo.ps1", "-BackupPath", str(corrupt_dir), "-Port", str(port))
    health_after_refuse = health_status(base)
    record("恢复失败保护", "分别执行：备份不存在恢复；后端运行中恢复",
           "两次均非零退出且后端健康不受影响",
           f"missing_exit={missing_restore.returncode} running_exit={while_running_restore.returncode} health={health_after_refuse}",
           missing_restore.returncode != 0 and while_running_restore.returncode != 0 and health_after_refuse == 200)

    # 8. 网络中断（请求中途杀后端）
    errors: list[str] = []
    network_errors: list[str] = []
    successes = 0
    lock = threading.Lock()

    def client_loop(stop_event: threading.Event, worker: int) -> None:
        nonlocal successes
        # 每个线程独立 X-Forwarded-For，避免同 IP 限流（429）干扰“连接中断”观察
        headers = {"X-Forwarded-For": f"10.88.{worker % 200}.{(worker % 200) + 1}"}
        while not stop_event.is_set():
            try:
                with httpx.Client(base_url=base, timeout=5, trust_env=False, headers=headers) as client:
                    response = client.get("/api/scenarios")
                    with lock:
                        if response.status_code == 200:
                            successes += 1
                        else:
                            errors.append(f"HTTP {response.status_code}")
                    time.sleep(0.15)  # 控制单客户端速率，避免触发令牌桶突发上限干扰“连接中断”观察
            except Exception as exc:  # noqa: BLE001
                with lock:
                    network_errors.append(type(exc).__name__)
                time.sleep(0.05)

    stop_event = threading.Event()
    threads = [threading.Thread(target=client_loop, args=(stop_event, worker), daemon=True) for worker in range(5)]
    for thread in threads:
        thread.start()
    time.sleep(1.0)
    killed = kill_current_listener(port)
    time.sleep(1.5)
    stop_event.set()
    for thread in threads:
        thread.join(timeout=5)
    start_demo_detached(port, args.data_dir)
    recovered_network = wait_health(base, want=True, timeout=90)
    integrity = subprocess.run([str(PY), str(ROOT / "scripts" / "demo_db_tool.py"), "inspect", "--db", str(db_path)],
                               capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
    try:
        integrity_info = json.loads(integrity.stdout)
    except json.JSONDecodeError:
        integrity_info = {"integrity": "unknown"}
    record("网络连接中断", f"5 个客户端持续请求时强制结束监听进程（PID={killed}）",
           "客户端得到明确连接错误（非 429）；重启后恢复；数据库完整性正常；无重复监听",
           f"success={successes} network_errors={network_errors[:6]} http_errors={errors[:3]} "
           f"recovered={recovered_network} integrity={integrity_info.get('integrity')} "
           f"uvicorn_processes={uvicorn_count(port)}（2 属正常）",
           bool(network_errors) and recovered_network and integrity_info.get("integrity") == "ok"
           and uvicorn_count(port) <= 2 and port_listeners(port) == 1)

    # 收尾：停止实例，保留数据
    run_ps("stop_demo.ps1", "-Port", str(port))
    final_down = wait_health(base, want=False, timeout=30)
    record("收尾清理", "停止故障注入实例", "端口释放、进程清理",
           f"down={final_down} listeners={port_listeners(port)}", final_down and port_listeners(port) == 0)

    passed = sum(1 for item in scenarios if item["recovered"])
    failed = len(scenarios) - passed
    report = {
        "generatedAt": datetime.now().astimezone().isoformat(timespec="seconds"),
        "port": port,
        "dbPath": str(db_path),
        "summary": {"pass": passed, "fail": failed},
        "scenarios": scenarios,
    }
    (out_dir / "fault_injection.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = ["# P4 故障注入与恢复记录（隔离实例）", "",
             f"- 时间：{report['generatedAt']}",
             f"- 实例：`{base}`；数据库：`{db_path}`（独立测试库，不影响公网演示数据）",
             f"- 结果：**{passed} PASS / {failed} FAIL**", "",
             "| 故障 | 注入方式 | 预期 | 实际 | 恢复 |", "| --- | --- | --- | --- | --- |"]
    for item in scenarios:
        actual = str(item["actual"]).replace("|", "/")
        lines.append(f"| {item['name']} | {item['injection']} | {item['expected']} | {actual} | "
                     f"{'是' if item['recovered'] else '否'} |")
    (out_dir / "fault_injection.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"\n===== {passed} PASS / {failed} FAIL =====")
    print(f"报告：{out_dir / 'fault_injection.md'}")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
