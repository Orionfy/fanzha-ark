"""第三轮版本状态核查（真实 git + GitHub API），输出 JSON/Markdown 供交接文档引用。"""
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "docs" / "evidence" / "round3"
REPO = "Orionfy/fanzha-ark"


def git(*args: str) -> str:
    result = subprocess.run(
        ["git", "-C", str(ROOT), *args],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    return result.stdout.strip()


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    data = {
        "checked_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "local": {},
        "branches": {},
        "diffs": {},
        "prs": {},
        "notes": [],
    }
    data["local"]["checkout"] = git("rev-parse", "--abbrev-ref", "HEAD")
    data["local"]["head"] = git("rev-parse", "HEAD")
    data["local"]["head_short"] = git("rev-parse", "--short", "HEAD")
    data["local"]["status_porcelain"] = git("status", "--porcelain")
    data["local"]["worktree_clean"] = data["local"]["status_porcelain"] == ""

    for branch in ["main", "b-group/backend-deploy", "integration/midterm-abc",
                   "origin/main", "origin/b-group/backend-deploy", "origin/integration/midterm-abc",
                   "origin/dot/ark-midterm-a", "origin/feature/c-group-data"]:
        data["branches"][branch] = {
            "sha": git("rev-parse", branch),
            "short": git("rev-parse", "--short", branch),
            "subject": git("log", "-1", "--format=%s", branch),
            "date": git("log", "-1", "--format=%ci", branch),
        }

    def diff_stat(left: str, right: str) -> dict:
        numstat = git("diff", "--shortstat", left, right)
        files = git("diff", "--name-only", left, right).splitlines()
        commits = git("rev-list", "--count", f"{left}..{right}")
        return {"shortstat": numstat, "files": files, "commit_count": int(commits or 0)}

    data["diffs"]["main_to_integration"] = diff_stat("origin/main", "integration/midterm-abc")
    data["diffs"]["main_to_b_branch"] = diff_stat("origin/main", "b-group/backend-deploy")
    data["diffs"]["main_to_A_branch"] = diff_stat("origin/main", "origin/dot/ark-midterm-a")
    data["diffs"]["main_to_C_branch"] = diff_stat("origin/main", "origin/feature/c-group-data")
    def is_ancestor(ancestor: str, descendant: str) -> bool:
        return subprocess.run(
            ["git", "-C", str(ROOT), "merge-base", "--is-ancestor", ancestor, descendant],
            capture_output=True,
        ).returncode == 0

    data["diffs"]["integration_contains_A_tip"] = is_ancestor("origin/dot/ark-midterm-a", "integration/midterm-abc")
    data["diffs"]["integration_contains_C_tip"] = is_ancestor("origin/feature/c-group-data", "integration/midterm-abc")
    data["diffs"]["integration_contains_main_tip"] = is_ancestor("origin/main", "integration/midterm-abc")
    data["diffs"]["main_contains_B_branch"] = is_ancestor("origin/b-group/backend-deploy", "origin/main")
    data["diffs"]["local_main_behind_origin"] = int(git("rev-list", "--count", "main..origin/main") or 0)

    # GitHub API：PR 状态（凭据从 git credential 读取，不输出）
    cred = subprocess.run(["git", "credential", "fill"], input="protocol=https\nhost=github.com\n\n",
                          capture_output=True, text=True)
    token = [line.split("=", 1)[1] for line in cred.stdout.splitlines() if line.startswith("password=")]
    if token:
        headers = {"Authorization": f"Bearer {token[0]}", "Accept": "application/vnd.github+json",
                   "User-Agent": "fanzha-ark-b-group"}
        try:
            client_cm = httpx.Client(timeout=60, trust_env=False)
        except Exception:  # noqa: BLE001
            client_cm = httpx.Client(timeout=60)
        with client_cm as client:
            for number in (5, 6):
                try:
                    resp = client.get(f"https://api.github.com/repos/{REPO}/pulls/{number}", headers=headers)
                except Exception as error:  # noqa: BLE001
                    data["prs"][f"PR#{number}"] = {"error": f"网络不可用: {error}"}
                    data["notes"].append(f"PR#{number} 查询失败（网络），需人工核对")
                    continue
                if resp.status_code == 200:
                    pr = resp.json()
                    data["prs"][f"PR#{number}"] = {
                        "state": pr["state"], "draft": pr["draft"], "mergeable": pr.get("mergeable"),
                        "mergeable_state": pr.get("mergeable_state"), "commits": pr["commits"],
                        "files": pr["changed_files"], "additions": pr["additions"],
                        "deletions": pr["deletions"], "head": pr["head"]["ref"],
                        "head_sha": pr["head"]["sha"], "base": pr["base"]["ref"],
                        "base_sha": pr["base"]["sha"], "url": pr["html_url"],
                        "title": pr["title"],
                    }
                else:
                    data["prs"][f"PR#{number}"] = {"error": f"HTTP {resp.status_code}"}
            try:
                branch_prs = client.get(
                    f"https://api.github.com/repos/{REPO}/pulls?state=all&head=Orionfy:feature/c-group-data",
                    headers=headers).json()
            except Exception:  # noqa: BLE001
                branch_prs = []
            data["prs"]["C_branch_prs"] = [
                {"number": p["number"], "state": p["state"], "draft": p["draft"], "url": p["html_url"]}
                for p in branch_prs
            ] if isinstance(branch_prs, list) else []
    else:
        data["notes"].append("未能读取 GitHub API 凭据，PR 状态需人工核对")

    # 生成 Markdown 版本状态报告
    lines = [
        "# 第三轮版本状态核查报告（真实 git + GitHub API）",
        "",
        f"- 核查时间：{data['checked_at']}",
        f"- 当前检出：`{data['local']['checkout']}` @ `{data['local']['head_short']}`",
        f"- 工作区：{'干净' if data['local']['worktree_clean'] else '有未提交修改'}",
        "",
        "## 分支版本",
        "",
        "| ref | commit | 提交信息 | 提交时间 |",
        "| --- | --- | --- | --- |",
    ]
    for name, info in data["branches"].items():
        lines.append(f"| {name} | `{info['short']}` | {info['subject']} | {info['date']} |")
    lines += ["", "## 与 main 的差异", "", "| 对比 | 提交数 | 变更 |", "| --- | --- | --- |"]
    for name, info in data["diffs"].items():
        if isinstance(info, dict):
            lines.append(f"| {name} | {info['commit_count']} | {info['shortstat'] or '无差异'} |")
        else:
            lines.append(f"| {name} | — | {info} |")
    lines += ["", "## Pull Request", "", "| PR | 状态 | 提交/文件 | head → base | 可合并 | URL |",
              "| --- | --- | --- | --- | --- | --- |"]
    for name, info in data["prs"].items():
        if name == "C_branch_prs":
            continue
        if "error" in info:
            lines.append(f"| {name} | 查询失败 | — | — | — | — |")
            continue
        mergeable = f"{info.get('mergeable')} ({info.get('mergeable_state')})"
        lines.append(f"| {name} | {'Draft' if info['draft'] else info['state']} | "
                     f"{info['commits']}/{info['files']} | `{info['head_sha'][:8]}` → `{info['base_sha'][:8]}` | "
                     f"{mergeable} | {info['url']} |")
    c_prs = data["prs"].get("C_branch_prs") or []
    lines.append(f"| C 组分支 PR | {'无' if not c_prs else c_prs} | — | `origin/feature/c-group-data` | — | — |")
    lines += ["", "## 结论（自动生成，供负责人决策）", ""]
    if data["diffs"]["main_contains_B_branch"]:
        lines.append("- main 已包含 B 组分支（与本轮记录不一致，请核查）。")
    else:
        lines.append("- main **未包含** B 组分支/集成分支改动，等待评审合并。")
    lines.append(f"- 集成分支包含 main：{data['diffs']['integration_contains_main_tip']}；"
                 f"包含 A 组最新分支：{data['diffs']['integration_contains_A_tip']}；"
                 f"包含 C 组数据分支：{data['diffs']['integration_contains_C_tip']}。")
    lines.append("- 未执行任何合并、变基或强制推送操作。")
    md_path = OUT_DIR / "version_status.md"
    json_path = OUT_DIR / "version_status.json"
    md_path.write_text("\n".join(lines), encoding="utf-8")
    json_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print("written:", md_path)
    print("written:", json_path)
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
