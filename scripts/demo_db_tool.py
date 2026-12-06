"""SQLite 演示数据工具（供 PowerShell 演示脚本调用）。

子命令：
    inspect --db <path>                 输出数据库状态/完整性/表与行数（JSON）
    backup  --src <db> --dst <file>     SQLite 在线备份（运行中也可安全备份），输出校验信息
    restore --src <backup> --dst <db>   将备份恢复到目标数据库，输出恢复后校验信息

约束：
- 不修改 C 组表结构、UUID 规则、同意语义与事件字段，仅做文件级安全复制/校验；
- 使用 sqlite3 官方 backup API，避免数据库写入过程中直接复制文件导致不一致；
- 输出为单行 JSON，便于 PowerShell ConvertFrom-Json。
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path


def _connect_readonly(db: Path) -> sqlite3.Connection:
    return sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=10)


def inspect(db: str) -> dict:
    path = Path(db)
    result: dict = {"path": str(path), "exists": path.exists()}
    if not path.exists():
        return result
    result["size_bytes"] = path.stat().st_size
    try:
        con = _connect_readonly(path)
        try:
            result["integrity"] = con.execute("PRAGMA integrity_check").fetchone()[0]
            tables = [row[0] for row in con.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]
            result["tables"] = tables
            counts: dict[str, int | None] = {}
            for table in tables:
                try:
                    counts[table] = con.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]
                except sqlite3.Error:
                    counts[table] = None
            result["row_counts"] = counts
        finally:
            con.close()
        result["ok"] = result.get("integrity") == "ok"
    except sqlite3.Error as error:
        result["ok"] = False
        result["error"] = f"sqlite error: {error}"
    return result


def backup(src: str, dst: str) -> dict:
    source = Path(src)
    target = Path(dst)
    if not source.exists():
        return {"ok": False, "error": f"源数据库不存在: {source}"}
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        target.unlink()
    src_con = sqlite3.connect(str(source), timeout=10)
    dst_con = sqlite3.connect(str(target))
    try:
        src_con.backup(dst_con)  # 在线备份 API：运行中的数据库也能得到一致快照
        dst_con.commit()
    finally:
        dst_con.close()
        src_con.close()
    info = inspect(str(target))
    info["source"] = str(source)
    info["backup"] = str(target)
    info["ok"] = info.get("integrity") == "ok"
    return info


def restore(src: str, dst: str) -> dict:
    source = Path(src)
    target = Path(dst)
    if not source.exists():
        return {"ok": False, "error": f"备份文件不存在: {source}"}
    pre = inspect(str(source))
    if pre.get("integrity") != "ok":
        return {"ok": False, "error": f"备份数据库完整性检查失败: {pre.get('integrity')}", "source_check": pre}
    target.parent.mkdir(parents=True, exist_ok=True)
    src_con = sqlite3.connect(str(source), timeout=10)
    dst_con = sqlite3.connect(str(target))
    try:
        src_con.backup(dst_con)
        dst_con.commit()
    finally:
        dst_con.close()
        src_con.close()
    after = inspect(str(target))
    after["source_check"] = pre
    after["restored_to"] = str(target)
    after["ok"] = after.get("integrity") == "ok"
    return after


def main() -> int:
    parser = argparse.ArgumentParser(description="反诈方舟演示数据 SQLite 工具")
    sub = parser.add_subparsers(dest="command", required=True)

    p_inspect = sub.add_parser("inspect", help="检查数据库状态")
    p_inspect.add_argument("--db", required=True)

    p_backup = sub.add_parser("backup", help="在线备份数据库")
    p_backup.add_argument("--src", required=True)
    p_backup.add_argument("--dst", required=True)

    p_restore = sub.add_parser("restore", help="从备份恢复数据库")
    p_restore.add_argument("--src", required=True)
    p_restore.add_argument("--dst", required=True)

    args = parser.parse_args()
    if args.command == "inspect":
        result = inspect(args.db)
    elif args.command == "backup":
        result = backup(args.src, args.dst)
    else:
        result = restore(args.src, args.dst)

    print(json.dumps(result, ensure_ascii=False))
    return 0 if result.get("ok") else 2


if __name__ == "__main__":
    sys.exit(main())
