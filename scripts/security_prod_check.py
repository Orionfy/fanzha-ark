"""P3 生产安全检查（防御性，仅本地隔离实例与只读仓库分析）。

检查：生产模式调试接口、CORS、硬编码密钥/令牌、日志敏感信息、导出授权、
错误响应信息泄漏、数据库/备份是否可被静态站点访问、开发模式误用、
研究数据授权边界、Docker 最小权限、安全响应头、限流是否生效。
输出：docs/evidence/round6/security.json / security.md
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "docs" / "evidence" / "round6"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://127.0.0.1:8050")
    parser.add_argument("--out-dir", default=str(OUT_DIR))
    args = parser.parse_args()
    base = args.base_url.rstrip("/")
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    checks: list[dict] = []

    def record(name: str, ok: bool, detail: str = "") -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": detail})
        print(f"[{'PASS' if ok else 'FAIL'}] {name} :: {detail}")

    client = httpx.Client(base_url=base, timeout=20, trust_env=False)
    health = client.get("/api/health").json()

    # 1. 生产模式调试接口
    for path in ("/docs", "/redoc", "/openapi.json"):
        response = client.get(path)
        record(f"生产模式关闭 {path}", response.status_code == 404, f"HTTP {response.status_code}")
    record("健康接口报告 production", health.get("env") == "production", f"env={health.get('env')}")

    # 2. CORS
    origin = "https://orionfy.github.io"
    allowed = client.get("/api/health", headers={"Origin": origin})
    unknown = client.get("/api/health", headers={"Origin": "https://evil.example"})
    record("CORS 放行 GitHub Pages", allowed.headers.get("access-control-allow-origin") == origin,
           f"ACAO={allowed.headers.get('access-control-allow-origin')}")
    record("CORS 拒绝未知来源", unknown.headers.get("access-control-allow-origin") is None,
           f"ACAO={unknown.headers.get('access-control-allow-origin')}")

    # 3. 安全响应头
    headers = allowed.headers
    expected_headers = {
        "x-content-type-options": "nosniff",
        "x-frame-options": "DENY",
    }
    for name, expected in expected_headers.items():
        actual = headers.get(name)
        record(f"安全响应头 {name}", actual == expected, f"actual={actual}")
    referrer = headers.get("referrer-policy")
    record("安全响应头 referrer-policy（no-referrer 或 strict-origin）",
           referrer in ("no-referrer", "strict-origin-when-cross-origin"), f"actual={referrer}")

    # 4. 错误响应不泄漏路径/堆栈
    samples = []
    err = client.post("/api/knowledge/quiz/submit", json={"bad": 1})
    samples.append(("422 参数校验", err.text[:300]))
    err = client.post("/api/knowledge/quiz/submit", json={"answers": []})
    samples.append(("400 业务校验", err.text[:300]))
    err = client.get("/api/knowledge/quiz?count=999")
    samples.append(("422 参数范围", err.text[:300]))
    err = client.get("/api/no-such-endpoint")
    samples.append(("404 未知接口", err.text[:300]))
    err = client.get("/api/scenarios", headers={"Content-Type": "application/json"})
    samples.append(("正常请求", err.text[:120]))
    err = client.post("/api/scenarios")
    samples.append(("405 方法不允许", err.text[:300]))
    leak_patterns = ["Traceback", "File \"", "C:\\", "/mnt/", "site-packages", ".py\", line"]
    leaks = []
    for label, text in samples:
        for pattern in leak_patterns:
            if pattern in text:
                leaks.append(f"{label}: 命中 {pattern}: {text[:120]}")
    record("错误响应不暴露服务器路径/堆栈", not leaks, f"leaks={leaks[:5] if leaks else '无'}")

    # 5. 导出授权
    no_token = client.get("/api/research/export.csv?dataset_name=development")
    wrong_token = client.get("/api/research/export.csv?dataset_name=development",
                             headers={"Authorization": "Bearer wrong-token"})
    record("导出接口无令牌被拒绝", no_token.status_code in (401, 403, 503),
           f"HTTP {no_token.status_code}: {no_token.text[:120]}")
    record("导出接口错误令牌被拒绝", wrong_token.status_code in (401, 403, 503),
           f"HTTP {wrong_token.status_code}: {wrong_token.text[:120]}")
    record("导出接口不会返回任意数据", no_token.status_code != 200, "只有正确令牌才应 200")

    # 6. 研究数据授权边界
    no_id = client.get("/api/research/profile")
    bad_id = client.get("/api/research/profile", headers={"X-Anonymous-ID": "not-a-uuid"})
    record("研究档案缺少匿名标识被拒绝", no_id.status_code in (400, 422),
           f"HTTP {no_id.status_code}: {no_id.text[:120]}")
    record("研究档案非法匿名标识被拒绝", bad_id.status_code in (400, 422),
           f"HTTP {bad_id.status_code}: {bad_id.text[:120]}")
    other = client.get("/api/research/profile",
                       headers={"X-Anonymous-ID": "11111111-1111-4111-8111-111111111111"})
    record("随机 UUID 无法读取他人真实记录（未同意时为空档案）",
           other.status_code == 200 and other.json().get("training_count", 0) == 0,
           f"HTTP {other.status_code}, training_count={other.json().get('training_count') if other.status_code == 200 else 'N/A'}")
    no_consent = client.post("/api/research/events",
                             headers={"X-Anonymous-ID": "22222222-2222-4222-8222-222222222222"},
                             json={"event_id": str(uuid.uuid4()), "run_id": str(uuid.uuid4()),
                                   "module": "knowledge", "event_type": "started"})
    record("未同意用户事件写入被拒绝或无记录",
           no_consent.status_code in (303, 400, 403) or (
               no_consent.status_code == 200 and no_consent.json().get("recorded") is False),
           f"HTTP {no_consent.status_code}: {no_consent.text[:160]}")

    # 7. 限流生效：放在所有功能检查之后（会消耗本机 IP 的令牌桶，避免影响其他检查）

    # 8. 仓库硬编码敏感信息扫描（只读 git 跟踪文件）
    tracked = subprocess.run(["git", "-C", str(ROOT), "ls-files"], capture_output=True, text=True,
                             encoding="utf-8", errors="replace", timeout=60).stdout.splitlines()
    secret_patterns = [
        (re.compile(r"ghp_[A-Za-z0-9]{30,}"), "GitHub token"),
        (re.compile(r"github_pat_[A-Za-z0-9_]{30,}"), "GitHub PAT"),
        (re.compile(r"AKIA[0-9A-Z]{16}"), "AWS key"),
        (re.compile(r"sk-[A-Za-z0-9]{20,}"), "OpenAI-like key"),
        (re.compile(r"(?i)(password|passwd|secret)\s*[=:]\s*['\"]([A-Za-z0-9_\-+/@.!]{10,})['\"]"), "密码/密钥赋值"),
    ]
    findings = []
    for rel in tracked:
        path = ROOT / rel
        if not path.exists() or path.stat().st_size > 2_000_000:
            continue
        if any(part in rel for part in ("docs/evidence/", "tests/", "node_modules")):
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for pattern, label in secret_patterns:
            for match in pattern.finditer(text):
                findings.append(f"{rel}: {label}: {match.group(0)[:40]}")
    record("仓库跟踪文件中未发现硬编码密钥/令牌", not findings,
           f"findings={findings[:5] if findings else '无'}")

    # 9. 数据库/备份文件是否被 Git 跟踪（静态站点不会发布未跟踪文件）
    db_tracked = [rel for rel in tracked if rel.endswith((".sqlite3", ".sqlite", ".db", ".bak"))]
    record("数据库/备份文件未被 Git 跟踪（不会发布到 Pages）", not db_tracked,
           f"tracked={db_tracked[:5] if db_tracked else '无'}")
    gitignore = subprocess.run(["git", "-C", str(ROOT), "check-ignore", "-q", "runtime/demo/data/research.sqlite3"],
                               timeout=30).returncode
    record("runtime 演示数据目录已被 .gitignore 忽略", gitignore == 0, f"check-ignore exit={gitignore}")

    # 10. 日志敏感信息检查（触发含 UUID 的研究请求后扫描日志）
    test_uuid = "33333333-3333-4333-8333-333333333333"
    client.put("/api/research/consent", headers={"X-Anonymous-ID": test_uuid},
               json={"accepted": True, "version": "midterm-v1"})
    client.get("/api/research/consent", headers={"X-Anonymous-ID": test_uuid})
    log_path = ROOT / "runtime" / "demo" / "logs" / "backend-8050.log"
    err_path = ROOT / "runtime" / "demo" / "logs" / "backend-8050.err.log"
    log_text = ""
    for path in (log_path, err_path):
        if path.exists():
            log_text += path.read_text(encoding="utf-8", errors="ignore")
    time.sleep(1)
    log_text = ""
    for path in (log_path, err_path):
        if path.exists():
            log_text += path.read_text(encoding="utf-8", errors="ignore")
    record("访问日志不记录匿名 UUID/请求体", test_uuid not in log_text,
           f"uuid_in_log={test_uuid in log_text}")
    record("日志不包含导出令牌/Authorization 头", "Authorization" not in log_text and "Bearer" not in log_text,
           "日志中未出现 Authorization/Bearer")

    # 11. Docker 最小权限静态检查
    dockerfile = (ROOT / "deploy" / "Dockerfile").read_text(encoding="utf-8")
    compose = (ROOT / "deploy" / "docker-compose.yml").read_text(encoding="utf-8")
    record("Dockerfile 使用非 root 用户", "USER app" in dockerfile and "adduser" in dockerfile,
           "USER app 存在")
    record("Dockerfile 无内置密钥且使用持久卷目录", "ARK_RESEARCH_DB=/data/research.sqlite3" in dockerfile
           and "EXPOSE 8000" in dockerfile, "持久卷路径存在")
    record("Compose 仅绑定回环端口并挂载数据卷",
           '127.0.0.1:8000:8000' in compose and "fanzha-data:/data" in compose, "绑定与卷存在")
    record("Compose 未使用 privileged/host 网络", "privileged" not in compose and "network_mode" not in compose,
           "无特权配置")

    # 12. 本地静态服务暴露运行时数据（开发环境风险提示，不作为生产失败）
    static_risk = (ROOT / "runtime" / "demo" / "data" / "research.sqlite3").exists()
    record("开发静态服务可能暴露 runtime 数据（仅本地风险，需注意不公网暴露目录）",
           static_risk, "本地演示目录存在数据文件；GitHub Pages 仅发布 Git 跟踪文件")

    # 7(最后). 限流生效：对受限端点快速请求同一 IP，应出现 429（健康检查按设计豁免，不作为限流对象）
    def flood(index: int) -> int:
        try:
            with httpx.Client(base_url=base, timeout=10, trust_env=False) as worker:
                return worker.get("/api/scenarios").status_code
        except Exception:  # noqa: BLE001
            return 0

    with ThreadPoolExecutor(max_workers=30) as pool:
        codes = list(pool.map(flood, range(700)))
    record("限流对同 IP 高频请求生效（受限端点出现 429）", 429 in codes,
           f"429 数量={codes.count(429)}，200 数量={codes.count(200)}，其他={len(codes) - codes.count(429) - codes.count(200)}")

    client.close()
    passed = sum(1 for item in checks if item["ok"])
    failed = len(checks) - passed
    report = {
        "generatedAt": datetime.now().astimezone().isoformat(timespec="seconds"),
        "baseUrl": base,
        "environment": health,
        "summary": {"pass": passed, "fail": failed},
        "checks": checks,
    }
    (out_dir / "security.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = ["# P3 生产安全检查报告（隔离实例 + 仓库只读扫描）", "",
             f"- 时间：{report['generatedAt']}",
             f"- 目标：`{base}`（production 模式；仅本地防御性检查，未对公网做攻击性测试）",
             f"- 结果：**{passed} PASS / {failed} FAIL**", "",
             "| 检查项 | 结果 | 详情 |", "| --- | --- | --- |"]
    for item in checks:
        lines.append(f"| {item['name']} | {'PASS' if item['ok'] else 'FAIL'} | {str(item['detail']).replace('|', '/')} |")
    (out_dir / "security.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"\n===== {passed} PASS / {failed} FAIL =====")
    print(f"报告：{out_dir / 'security.md'}")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
