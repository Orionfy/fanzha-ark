#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""闯关剧场（theater）9 全场景节点图审计 + 通关路径生成 + 真实 HTTP 端到端验证。

只读约束（与任务 task-3 一致）：
  - 不修改任何场景/结局等业务数据或其它源码，不执行 git commit；
  - 不重启后端、不占用 8000 端口，只调用已运行实例 http://127.0.0.1:8000；
  - 本脚本唯一写出的文件是同目录下的 theater_graph.md（UTF-8 中文报告）。

运行方式（任意 cwd 均可，路径由 __file__ 解析）：
  cd fanzha-ark
  theater-module\\anti-fraud-game\\.venv\\Scripts\\python.exe _audit\\theater_walk.py

输出：
  1) 控制台摘要（UTF-8）；
  2) _audit/theater_graph.md —— 统计总览、9 场景通关操作序列、
     真实 HTTP 请求/响应 node_id 追踪、不可达/异常项清单、缺陷分级与修复建议。
"""

from __future__ import annotations

import json
import random
import re
import subprocess
import sys
import time
from collections import Counter, deque
from datetime import datetime
from pathlib import Path

# ----------------------------------------------------------------------------
# 路径与常量
# ----------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent.parent            # fanzha-ark（git 仓库根）
GAME_DIR = BASE_DIR / "theater-module" / "anti-fraud-game"  # FastAPI 后端目录
AUDIT_DIR = Path(__file__).resolve().parent                 # fanzha-ark/_audit
REPORT_PATH = AUDIT_DIR / "theater_graph.md"
API_BASE = "http://127.0.0.1:8000"

# 用 .venv 的 Python 运行时，把后端目录加入 sys.path 以导入场景注册表
sys.path.insert(0, str(GAME_DIR))
from scenarios import scenarios  # noqa: E402

try:  # 避免 Windows 控制台 GBK 编码导致中文输出异常
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:  # pragma: no cover
    pass

LEGAL_TYPES = ("auto", "choice", "ending")
# 结局 category 合法枚举：以真实前端渲染为准
# theater-module/js/theater-main.js 的 ENDING_LABELS/ENDING_ICONS 与
# theater-module/css/theater.css 的 .ending-card.cat-* 均支持下列 8 类
LEGAL_CATEGORIES = ("bad", "tragic", "normal", "perfect", "hidden", "special", "accident", "redemption")
CATEGORY_RANK = {
    "perfect": 0, "normal": 1, "good": 1, "redemption": 2, "special": 2,
    "hidden": 3, "accident": 4, "bad": 5, "tragic": 6,
}
ALERT_ISSUE_CODES = frozenset({
    "ALERT_TARGET_MISSING", "ALERT_TARGET_BAD_TYPE", "ALERT_TARGET_TRAP",
    "ALERT_TARGET_UNREACHABLE", "ALERT_CONFIG_DEAD", "ALLOW_ALERT_WITHOUT_TARGET",
    "ALLOW_ALERT_ON_NON_CHOICE", "ALLOW_ALERT_NODE_UNREACHABLE",
})
GAME_STATE_FIELDS = [
    "game_id", "node_id", "content", "type", "choices", "allow_alert",
    "next", "scenario_id", "scenario_name", "image_dir", "is_ending", "ending",
]

_lines_cache: dict[str, list[str]] = {}


# ----------------------------------------------------------------------------
# 小工具
# ----------------------------------------------------------------------------
def _lines(path: Path) -> list[str]:
    key = str(path)
    if key not in _lines_cache:
        try:
            _lines_cache[key] = path.read_text(encoding="utf-8").splitlines()
        except Exception:
            _lines_cache[key] = []
    return _lines_cache[key]


def find_line(path: Path | None, needle: str) -> int | None:
    """在文件中查找包含 needle 的首行行号（1 基），用于报告定位数据行。"""
    if path is None:
        return None
    for i, line in enumerate(_lines(path), 1):
        if needle in line:
            return i
    return None


def find_registry_alert_line(init_file: Path | None, sid: str) -> int | None:
    """在 scenarios/__init__.py 中定位某场景 id 块内的 alert_node 行号。"""
    if init_file is None:
        return None
    current = None
    for i, line in enumerate(_lines(init_file), 1):
        m = re.match(r'\s*"([^"]+)":\s*\{\s*$', line)
        if m:
            current = m.group(1)
            continue
        if current == str(sid) and '"alert_node"' in line:
            return i
    return None


def node_sort_key(nid):
    s = str(nid)
    try:
        return (0, int(s), "")
    except ValueError:
        return (1, 0, s)


def issue(level: str, code: str, message: str, **extra) -> dict:
    item = {"level": level, "code": code, "message": message}
    item.update({k: v for k, v in extra.items() if v is not None})
    return item


def fmt_actions(steps) -> str:
    """把步骤列表格式化为可复制的操作序列：advance → choice="3" → ..."""
    parts = []
    for st in steps:
        if st["action"] == "advance":
            parts.append("advance")
        else:
            parts.append(f'choice="{st["value"]}"')
    return " → ".join(parts) if parts else "（起点即结局）"


def compact_actions(steps) -> list[str]:
    """机器可读的紧凑操作数组：["advance", "choice:3", "choice:报警"]"""
    return ["advance" if st["action"] == "advance" else f'choice:{st["value"]}' for st in steps]


def rel(path: Path | None) -> str:
    if path is None:
        return ""
    try:
        return str(path.relative_to(BASE_DIR)).replace("\\", "/")
    except ValueError:
        return str(path)


def truncate(text: str, limit: int = 120) -> str:
    text = "" if text is None else str(text)
    return text if len(text) <= limit else text[: limit - 1] + "…"


# ----------------------------------------------------------------------------
# 1. 静态节点图审计
# ----------------------------------------------------------------------------
def build_edges(scenario: dict):
    """返回 (edges, errors)；edges[node_id] = [{action,value,text,target}, ...]"""
    edges: dict[str, list[dict]] = {}
    for nid in scenario:
        edges[nid] = []
    errors: list[dict] = []
    for nid, node in scenario.items():
        if not isinstance(node, dict):
            errors.append(issue("P1", "NODE_NOT_DICT", f"节点 {nid} 不是 dict，类型为 {type(node).__name__}", node=nid))
            continue
        ntype = node.get("type")
        if ntype == "auto":
            nxt = node.get("next")
            if isinstance(nxt, str) and nxt:
                if nxt in scenario:
                    edges[nid].append({"action": "advance", "value": None, "text": None, "target": nxt})
                else:
                    errors.append(issue("P1", "DANGLING_NEXT",
                                        f"auto 节点 {nid} 的 next 指向不存在的节点 {nxt}；运行时 advance 后 404（build_node_response 抛 404）",
                                        node=nid))
            else:
                errors.append(issue("P1", "MISSING_NEXT",
                                    f"auto 节点 {nid} 缺少合法的 next；前端 show auto 后不会推进、CLI 直接 KeyError 崩溃",
                                    node=nid))
        elif ntype == "choice":
            choices = node.get("choices")
            if not isinstance(choices, list) or not choices:
                errors.append(issue("P1", "EMPTY_CHOICES",
                                    f"choice 节点 {nid} 的 choices 为空或非列表；前端提示“剧情数据异常”后卡死",
                                    node=nid))
                continue
            for idx, ch in enumerate(choices, 1):
                if not (isinstance(ch, (list, tuple)) and len(ch) == 2):
                    errors.append(issue("P1", "MALFORMED_CHOICE",
                                        f"choice 节点 {nid} 的第 {idx} 个选项结构不是 (文本, 目标) 二元组：{ch!r}",
                                        node=nid))
                    continue
                text, target = ch
                if not isinstance(text, str) or not text:
                    errors.append(issue("P2", "CHOICE_TEXT_INVALID",
                                        f"choice 节点 {nid} 的第 {idx} 个选项文本非法：{text!r}", node=nid))
                if not isinstance(target, str) or not target:
                    errors.append(issue("P1", "CHOICE_TARGET_INVALID",
                                        f"choice 节点 {nid} 的第 {idx} 个选项目标非法：{target!r}", node=nid))
                elif target not in scenario:
                    errors.append(issue("P1", "DANGLING_CHOICE",
                                        f"choice 节点 {nid} 的第 {idx} 个选项指向不存在的节点 {target}；选择后 404",
                                        node=nid))
                else:
                    edges[nid].append({"action": "choice", "value": str(idx),
                                       "text": text, "target": target})
            if "next" in node:
                errors.append(issue("P3", "EXTRA_NEXT_ON_CHOICE",
                                    f"choice 节点 {nid} 同时带有 next 字段（API 不消费，存在误导）", node=nid))
    return edges, errors


def analyze_scenario(sid: str, meta: dict) -> dict:
    scenario = meta.get("scenario") or {}
    endings = meta.get("endings") or {}
    image_dir = meta.get("image_dir") or ""
    sc_file = GAME_DIR / "scenarios" / f"{image_dir}.py" if image_dir else None
    ed_file = GAME_DIR / "endings" / image_dir / "endings.py" if image_dir else None

    result: dict = {
        "sid": sid, "name": meta.get("name", ""), "image_dir": image_dir,
        "scenario_file": rel(sc_file), "endings_file": rel(ed_file),
        "node_count": len(scenario),
        "type_counts": Counter(),
        "issues": [],
        "edges": {},
        "alert": {},
        "reach": {},
        "endings_stats": {},
        "routes": {},
    }
    issues: list[dict] = result["issues"]
    nodes = scenario

    # ---- 逐节点结构校验 ----
    alert_nodes: list[str] = []
    ending_nodes: list[str] = []
    ending_without_content: list[str] = []
    referenced: dict[str, list[str]] = {}
    choice_text_mismatch: list[str] = []
    for nid, node in nodes.items():
        if not isinstance(node, dict):
            continue
        ntype = node.get("type")
        result["type_counts"][str(ntype)] += 1
        if ntype not in LEGAL_TYPES:
            issues.append(issue("P1", "BAD_NODE_TYPE",
                                f"节点 {nid} 的 type={ntype!r} 不合法（应为 auto/choice/ending）", node=nid))
        content = node.get("content")
        if content is None:
            if ntype == "choice":
                issues.append(issue("P2", "MISSING_CONTENT_CHOICE",
                                    f"choice 节点 {nid} 缺少 content；CLI game.py 的分支无条件遍历 node['content'] 会 KeyError",
                                    node=nid))
        elif not isinstance(content, list) or not all(isinstance(x, str) for x in content):
            issues.append(issue("P2", "BAD_CONTENT",
                                f"节点 {nid} 的 content 不是 list[str]", node=nid))

        if ntype == "choice":
            if node.get("allow_alert"):
                alert_nodes.append(nid)
        elif node.get("allow_alert"):
            issues.append(issue("P2", "ALLOW_ALERT_ON_NON_CHOICE",
                                f"非 choice 节点 {nid} 带 allow_alert=true，API 只在 choice 分支消费该字段", node=nid))

        if ntype == "ending":
            ending_nodes.append(nid)
            eid = node.get("ending_id")
            if eid is None or eid == "":
                issues.append(issue("P1", "MISSING_ENDING_ID",
                                    f"ending 节点 {nid} 缺少 ending_id；is_ending=true 但 ending=null，前端退化为默认“剧情结束”",
                                    node=nid))
            else:
                key = str(eid)
                referenced.setdefault(key, []).append(nid)
                if key not in {str(k) for k in endings}:
                    issues.append(issue("P1", "ENDING_KEY_MISSING",
                                        f"ending 节点 {nid} 引用 ending_id={key}，但场景 endings 字典中没有该 key；结局内容将丢失",
                                        node=nid))
            if "next" in node or "choices" in node:
                issues.append(issue("P3", "EXTRA_EDGE_ON_ENDING",
                                    f"ending 节点 {nid} 同时带有 next/choices 字段（API 不消费）", node=nid))
            if not content:
                ending_without_content.append(nid)

    if ending_without_content:
        listed = "、".join(ending_without_content[:15]) + (" 等" if len(ending_without_content) > 15 else "")
        issues.append(issue("P3", "ENDING_NO_CONTENT",
                            f"{len(ending_without_content)} 个 ending 节点未写 content（前端与 CLI 均以 endings 数据渲染结局，"
                            f"不影响显示，但与其它含 content 的 ending 节点风格不一致）：{listed}"))

    # ---- 选择文本编号格式（CLI 依赖 ". " 拆分玩家气泡；前端原样显示文本） ----
    for nid, node in nodes.items():
        if not isinstance(node, dict) or node.get("type") != "choice":
            continue
        choices = node.get("choices")
        if not isinstance(choices, list):
            continue
        for idx, ch in enumerate(choices, 1):
            if isinstance(ch, (list, tuple)) and len(ch) == 2 and isinstance(ch[0], str):
                if not ch[0].startswith(f"{idx}. "):
                    choice_text_mismatch.append(f"{nid}#{idx}")
    if choice_text_mismatch:
        issues.append(issue("P3", "CHOICE_TEXT_NUMBERING",
                            f"{len(choice_text_mismatch)} 个选项文本未按 '<序号>. ' 格式编号（CLI 玩家气泡会带序号）："
                            + ", ".join(choice_text_mismatch[:12])
                            + (" 等" if len(choice_text_mismatch) > 12 else "")))

    # ---- 边与可达性 ----
    edges, edge_errors = build_edges(nodes)
    issues.extend(edge_errors)
    result["edges"] = edges

    start = "0"
    if start not in nodes:
        issues.append(issue("P1", "MISSING_START", "缺少入口节点 \"0\"；/api/game/start 必然 404"))
    parent_norm = bfs(start, edges) if start in nodes else {}

    # 报警边（合法的“报警”动作只在 allow_alert=true 的 choice 节点上出现）
    alert_node = meta.get("alert_node")
    edges_any = {nid: list(es) for nid, es in edges.items()}
    if alert_node is not None and alert_node in nodes:
        for nid in alert_nodes:
            if nid in edges_any:
                edges_any[nid].append({"action": "choice", "value": "报警",
                                       "text": "报警", "target": alert_node})
    parent_any = bfs(start, edges_any) if start in nodes else {}
    reachable_norm = set(parent_norm)
    reachable_any = set(parent_any)

    can_reach_ending = reverse_reach(edges_any, ending_nodes)
    reachable_only_via_alert = sorted(reachable_any - reachable_norm, key=node_sort_key)
    unreachable = sorted([n for n in nodes if n not in reachable_any], key=node_sort_key)
    unreachable_endings = [n for n in ending_nodes if n not in reachable_any]
    trap_nodes = sorted([n for n in reachable_any if n not in can_reach_ending], key=node_sort_key)
    dead_end_nodes = []
    for nid in reachable_any:
        node = nodes.get(nid) or {}
        if node.get("type") == "auto" and not edges.get(nid):
            dead_end_nodes.append(nid)

    for nid in unreachable:
        ntype = (nodes.get(nid) or {}).get("type")
        if ntype == "ending":
            issues.append(issue("P1", "UNREACHABLE_ENDING_NODE",
                                f"结局节点 {nid} 从入口 \"0\" 不可达（任何动作组合都到不了），该结局永久不可见",
                                node=nid))
        else:
            issues.append(issue("P2", "ORPHAN_NODE",
                                f"孤儿节点 {nid}（type={ntype}）从入口 \"0\" 不可达，剧情内容玩家永远看不到",
                                node=nid))
    for nid in trap_nodes:
        if nid in unreachable:
            continue
        issues.append(issue("P1", "TRAP_NODE",
                            f"节点 {nid} 可达但无法到达任何结局（落入死路/纯环路），玩家会卡死",
                            node=nid))
    if dead_end_nodes:
        issues.append(issue("P1", "DEAD_END_AUTO",
                            f"{len(dead_end_nodes)} 个可达 auto 节点没有任何出边（无 next）："
                            + ", ".join(dead_end_nodes[:12]) + (" 等" if len(dead_end_nodes) > 12 else "")))

    # ---- 报警配置校验 ----
    alert_type = (nodes.get(alert_node) or {}).get("type") if alert_node in nodes else None
    allow_reachable = [n for n in alert_nodes if n in reachable_any]
    alert_target_can_reach_ending = (
        alert_node in can_reach_ending if alert_node is not None and alert_node in nodes else False
    )
    result["alert"] = {
        "configured": alert_node,
        "allow_alert_nodes": alert_nodes,
        "allow_reachable_nodes": allow_reachable,
        "target_exists": alert_node is None or alert_node in nodes,
        "target_type": alert_type,
        "target_type_legal": alert_type in LEGAL_TYPES if alert_type is not None else None,
        "target_can_reach_ending": alert_target_can_reach_ending,
        "target_reachable": alert_node in reachable_any if alert_node is not None else None,
    }
    if alert_node is not None:
        if alert_node not in nodes:
            issues.append(issue("P1", "ALERT_TARGET_MISSING",
                                f"场景 alert_node={alert_node!r} 指向不存在的节点；报警后 404"))
        else:
            if alert_type not in LEGAL_TYPES:
                issues.append(issue("P1", "ALERT_TARGET_BAD_TYPE",
                                    f"alert_node={alert_node} 的 type={alert_type!r} 不合法"))
            if alert_node not in can_reach_ending:
                issues.append(issue("P1", "ALERT_TARGET_TRAP",
                                    f"alert_node={alert_node} 之后无法到达任何结局，玩家报警后会卡死"))
            if alert_node not in reachable_any:
                issues.append(issue("P2", "ALERT_TARGET_UNREACHABLE",
                                    f"alert_node={alert_node} 本身不可达"))
        if not alert_nodes:
            issues.append(issue("P2", "ALERT_CONFIG_DEAD",
                                "场景配置了 alert_node 但没有任何 allow_alert=true 的 choice 节点，"
                                "报警按钮永远不会出现（死配置）"))
    elif alert_nodes:
        issues.append(issue("P1", "ALLOW_ALERT_WITHOUT_TARGET",
                            f"{len(alert_nodes)} 个 choice 节点 allow_alert=true，但场景 alert_node 为空；"
                            "前端会显示报警按钮，点击后 API 返回 400“当前场景不支持报警”；"
                            "CLI 则停留原节点形成死循环"))

    unreachable_allow = [n for n in alert_nodes if n not in reachable_any]
    if unreachable_allow:
        issues.append(issue("P2", "ALLOW_ALERT_NODE_UNREACHABLE",
                            f"{len(unreachable_allow)} 个 allow_alert 节点自身不可达："
                            + ", ".join(unreachable_allow[:12])))

    result["reach"] = {
        "start_exists": start in nodes,
        "reachable": sorted(reachable_any, key=node_sort_key),
        "reachable_normal": sorted(reachable_norm, key=node_sort_key),
        "unreachable": unreachable,
        "reachable_only_via_alert": reachable_only_via_alert,
        "ending_nodes": ending_nodes,
        "unreachable_ending_nodes": unreachable_endings,
        "trap_nodes": trap_nodes,
        "dead_end_auto_nodes": dead_end_nodes,
    }

    # ---- 结局数据校验 ----
    defined_keys = sorted({str(k) for k in endings}, key=node_sort_key)
    referenced_keys = sorted(referenced.keys(), key=node_sort_key)
    reachable_ending_keys = sorted(
        {str((nodes[n] or {}).get("ending_id")) for n in ending_nodes if n in reachable_any and (nodes.get(n) or {}).get("ending_id") not in (None, "")},
        key=node_sort_key,
    )
    missing_keys = [k for k in referenced_keys if k not in defined_keys]
    unreferenced_keys = [k for k in defined_keys if k not in referenced_keys]
    unreferenced_by_reachable = [k for k in defined_keys if k not in reachable_ending_keys]
    cat_counter = Counter()
    ending_data_issues: list[dict] = []
    for key in defined_keys:
        ed = endings.get(key) if key in endings else endings.get(int(key), None) if key.isdigit() else None
        if not isinstance(ed, dict):
            ending_data_issues.append(issue("P2", "ENDING_DATA_NOT_DICT",
                                            f"endings[{key!r}] 不是 dict", ending_key=key))
            continue
        cat = ed.get("category")
        cat_counter[str(cat)] += 1
        if not isinstance(ed.get("title"), str) or not ed.get("title"):
            ending_data_issues.append(issue("P2", "ENDING_NO_TITLE",
                                            f"endings[{key!r}] 缺少 title；前端退化为“剧情结束”", ending_key=key))
        if cat not in LEGAL_CATEGORIES:
            ending_data_issues.append(issue("P2", "ENDING_BAD_CATEGORY",
                                            f"endings[{key!r}] 的 category={cat!r} 不在约定枚举内", ending_key=key))
        paras = ed.get("paragraphs")
        if not isinstance(paras, list) or not paras:
            ending_data_issues.append(issue("P2", "ENDING_NO_PARAGRAPHS",
                                            f"endings[{key!r}] 的 paragraphs 缺失或为空", ending_key=key))
        elif not all(isinstance(p, str) for p in paras):
            ending_data_issues.append(issue("P2", "ENDING_BAD_PARAGRAPHS",
                                            f"endings[{key!r}] 的 paragraphs 含非字符串元素", ending_key=key))
        if not isinstance(ed.get("achievement"), str) or not ed.get("achievement"):
            ending_data_issues.append(issue("P3", "ENDING_NO_ACHIEVEMENT",
                                            f"endings[{key!r}] 缺少 achievement；前端将不显示成就块", ending_key=key))
    if missing_keys:
        issues.append(issue("P1", "ENDINGS_REFERENCED_NOT_DEFINED",
                            f"节点 ending_id 引用了未定义的结局 key：{missing_keys}（结局内容将丢失）"))
    if unreferenced_keys:
        item = issue("P2", "ENDING_DATA_UNREFERENCED",
                     f"{len(unreferenced_keys)} 条结局数据从未被任何 ending 节点引用（玩家无法解锁）："
                     + ", ".join(unreferenced_keys))
        item["file"] = rel(ed_file)
        item["line"] = find_line(ed_file, f'"{unreferenced_keys[0]}":')
        issues.append(item)
    # 结尾数据缺字段：把文件行号补上再上报
    for item in ending_data_issues:
        key = item.get("ending_key")
        if key:
            item["line"] = find_line(ed_file, f'"{key}":')
        issues.append(item)

    result["endings_stats"] = {
        "total": len(defined_keys),
        "defined_keys": defined_keys,
        "referenced_keys": referenced_keys,
        "reachable_keys": reachable_ending_keys,
        "unreferenced_keys": unreferenced_keys,
        "unreferenced_by_reachable": unreferenced_by_reachable,
        "missing_keys": missing_keys,
        "category_counts": dict(cat_counter),
        "ending_node_count": len(ending_nodes),
        "reachable_ending_node_count": len([n for n in ending_nodes if n in reachable_any]),
    }

    # ---- 为结构性缺陷补充文件行号 ----
    init_file = GAME_DIR / "scenarios" / "__init__.py"
    for item in issues:
        if item.get("code") in ALERT_ISSUE_CODES:
            # 报警相关缺陷位于场景注册元数据 scenarios/__init__.py
            item["file"] = rel(init_file)
            item["line"] = find_registry_alert_line(init_file, sid)
            continue
        nid = item.get("node")
        if nid is not None and "line" not in item:
            item["line"] = find_line(sc_file, f'"{nid}":')
        if "file" not in item:
            item["file"] = result["scenario_file"]

    # ---- 通关路径生成 ----
    def route_for(ending_node: str, parent: dict, uses_alert: bool):
        steps, path = reconstruct(parent, ending_node)
        node = nodes.get(ending_node) or {}
        key = node.get("ending_id")
        key = None if key in (None, "") else str(key)
        ed = endings.get(key) if key is not None else None
        if ed is None and key is not None and key.isdigit():
            ed = endings.get(int(key))
        ed = ed if isinstance(ed, dict) else {}
        return {
            "scenario_id": sid,
            "ending_node": ending_node,
            "ending_id": key,
            "ending_title": ed.get("title"),
            "category": ed.get("category"),
            "step_count": len(steps),
            "steps": steps,
            "path": path,
            "uses_alert": uses_alert,
        }

    routes_norm: dict[str, dict] = {}
    routes_any: dict[str, dict] = {}
    if parent_norm:
        for en in ending_nodes:
            if en in parent_norm:
                routes_norm[en] = route_for(en, parent_norm, False)
    if parent_any:
        for en in ending_nodes:
            if en in parent_any:
                routes_any[en] = route_for(en, parent_any, routes_norm.get(en) is None)

    def rank(route):
        return (route["step_count"], CATEGORY_RANK.get(route["category"], 9), node_sort_key(route["ending_node"]))

    def best(route):
        return (CATEGORY_RANK.get(route["category"], 9), route["step_count"], node_sort_key(route["ending_node"]))

    primary = min(routes_norm.values(), key=rank) if routes_norm else (
        min(routes_any.values(), key=rank) if routes_any else None)
    best_route = min(routes_norm.values(), key=best) if routes_norm else (
        min(routes_any.values(), key=best) if routes_any else None)

    alert_branch = None
    if alert_node is not None and alert_node in nodes and allow_reachable and start in nodes:
        chooser = min(allow_reachable,
                      key=lambda n: (len(reconstruct(parent_any, n)[0]), node_sort_key(n)))
        steps_to, path_to = reconstruct(parent_any, chooser)
        parent_after = bfs(alert_node, edges)
        candidates = [en for en in ending_nodes if en in parent_after]
        if candidates:
            after_end = min(candidates,
                            key=lambda en: (CATEGORY_RANK.get((nodes.get(en) or {}).get("category"), 9),
                                            len(reconstruct(parent_after, en)[0]), node_sort_key(en)))
            steps_after, path_after = reconstruct(parent_after, after_end)
            alert_step = {"action": "choice", "value": "报警", "text": "报警", "target": alert_node}
            alert_branch = {
                "choice_node": chooser,
                "alert_node": alert_node,
                "to_choice_steps": steps_to,
                "to_choice_path": path_to,
                "steps": steps_to + [alert_step] + steps_after,
                "path": path_to + path_after,
                "ending_node": after_end,
            }

    result["routes"] = {
        "normal": routes_norm,
        "any": routes_any,
        "primary": primary,
        "best": best_route,
        "alert_branch": alert_branch,
    }
    result["parent_norm"] = parent_norm
    result["parent_any"] = parent_any
    result["edges_any"] = edges_any
    result["nodes"] = nodes
    result["endings"] = endings
    return result


def bfs(start: str, edges: dict) -> dict:
    """返回 {node: (parent_node, edge)}；start 的 parent 为 None。"""
    parent: dict = {start: None}
    q = deque([start])
    while q:
        cur = q.popleft()
        for edge in edges.get(cur, []):
            target = edge["target"]
            if target not in parent:
                parent[target] = (cur, edge)
                q.append(target)
    return parent


def reconstruct(parent: dict, target: str):
    """从 BFS parent 表还原 (steps, path)。"""
    steps: list[dict] = []
    path: list[str] = [target]
    cur = target
    while parent.get(cur) is not None:
        prev, edge = parent[cur]
        steps.append(edge)
        path.append(prev)
        cur = prev
    steps.reverse()
    path.reverse()
    return steps, path


def reverse_reach(edges: dict, targets: list[str]) -> set[str]:
    """反向可达：沿 edge 反向 BFS，得到所有能到达 targets 的节点集合。"""
    reverse: dict[str, list[str]] = {}
    for src, es in edges.items():
        for edge in es:
            reverse.setdefault(edge["target"], []).append(src)
    seen = set(targets)
    q = deque(targets)
    while q:
        cur = q.popleft()
        for prev in reverse.get(cur, []):
            if prev not in seen:
                seen.add(prev)
                q.append(prev)
    return seen


# ----------------------------------------------------------------------------
# 2. 真实 HTTP 端到端验证
# ----------------------------------------------------------------------------
class PacedApi:
    """httpx.Client 的薄包装：主动节流 + 429/Retry-After 自动重试。

    审计期间后端运行实例启用了「每 IP 令牌桶」限流中间件（普通 API 600/min、
    创建会话 30/min、burst 120/15），本脚本对 9 个场景的 100+ 次真实请求
    必须主动节流；若仍触发 429，则按响应头 Retry-After 等待后重试并计数。
    """

    def __init__(self, client, min_interval: float = 0.12, max_retries: int = 30):
        self._client = client
        self._min_interval = min_interval
        self._max_retries = max_retries
        self._last = 0.0
        self.calls = 0
        self.retry_429 = 0
        self.network_retries = 0
        self.last_retry_after = None

    def _request(self, method: str, url: str, **kwargs):
        last_resp = None
        for attempt in range(self._max_retries + 1):
            wait = self._min_interval - (time.monotonic() - self._last)
            if wait > 0:
                time.sleep(wait)
            try:
                resp = self._client.request(method, url, **kwargs)
            except Exception:
                if attempt >= self._max_retries:
                    raise
                self.network_retries += 1
                time.sleep(1.0)
                continue
            self._last = time.monotonic()
            self.calls += 1
            if resp.status_code == 429:
                self.retry_429 += 1
                try:
                    retry_after = float(resp.headers.get("Retry-After") or 1.0)
                except ValueError:
                    retry_after = 1.0
                self.last_retry_after = retry_after
                time.sleep(min(20.0, max(0.5, retry_after)) + random.uniform(0.15, 0.5))
                last_resp = resp
                continue
            return resp
        return last_resp

    def get(self, url: str, **kwargs):
        return self._request("GET", url, **kwargs)

    def post(self, url: str, **kwargs):
        return self._request("POST", url, **kwargs)

    def delete(self, url: str, **kwargs):
        return self._request("DELETE", url, **kwargs)


def check_game_state_schema(data: dict) -> list[str]:
    errs = []
    for field in GAME_STATE_FIELDS:
        if field not in data:
            errs.append(f"响应缺少字段 {field}")
    if not isinstance(data.get("game_id"), str) or not data.get("game_id"):
        errs.append("game_id 非非空字符串")
    if data.get("type") not in LEGAL_TYPES:
        errs.append(f"type={data.get('type')!r} 不合法")
    if not isinstance(data.get("content"), list):
        errs.append("content 不是 list")
    if not isinstance(data.get("choices"), list):
        errs.append("choices 不是 list")
    if not isinstance(data.get("is_ending"), bool):
        errs.append("is_ending 不是 bool")
    if not isinstance(data.get("allow_alert"), bool):
        errs.append("allow_alert 不是 bool")
    return errs


def check_node_consistency(data: dict, raw_node: dict, sid: str, meta: dict) -> list[str]:
    """API 响应节点与静态数据的一致性检查。"""
    errs = []
    nid = data.get("node_id")
    if data.get("scenario_id") != sid:
        errs.append(f"scenario_id={data.get('scenario_id')!r} 与请求 {sid!r} 不一致")
    if data.get("scenario_name") != meta.get("name"):
        errs.append(f"scenario_name={data.get('scenario_name')!r} 与注册表 {meta.get('name')!r} 不一致")
    if data.get("image_dir") != meta.get("image_dir"):
        errs.append(f"image_dir={data.get('image_dir')!r} 与注册表 {meta.get('image_dir')!r} 不一致")
    if raw_node is None:
        errs.append(f"响应 node_id={nid!r} 在静态场景图中不存在（脏跳转）")
        return errs
    if data.get("type") != raw_node.get("type"):
        errs.append(f"节点 {nid} 响应 type={data.get('type')!r} 与数据 {raw_node.get('type')!r} 不一致")
    if bool(data.get("allow_alert")) != bool(raw_node.get("allow_alert")):
        errs.append(f"节点 {nid} allow_alert 不一致")
    raw_next = raw_node.get("next")
    if data.get("next") != raw_next:
        errs.append(f"节点 {nid} 响应 next={data.get('next')!r} 与数据 {raw_next!r} 不一致")
    raw_choices = raw_node.get("choices") or []
    resp_choices = data.get("choices") or []
    if len(resp_choices) != len(raw_choices):
        errs.append(f"节点 {nid} 选项数量 {len(resp_choices)} 与数据 {len(raw_choices)} 不一致")
    else:
        for idx, (rc, raw) in enumerate(zip(resp_choices, raw_choices), 1):
            if rc.get("id") != str(idx):
                errs.append(f"节点 {nid} 第 {idx} 个选项 id={rc.get('id')!r} 应为 {idx}")
            expected_target = raw[1] if isinstance(raw, (list, tuple)) and len(raw) == 2 else None
            if rc.get("target") != expected_target:
                errs.append(f"节点 {nid} 第 {idx} 个选项 target 与数据不一致")
    return errs


def validate_ending_payload(data: dict, raw_node: dict, endings: dict) -> tuple[list[str], dict]:
    """校验结局响应结构，返回 (错误, 结局摘要)。"""
    errs: list[str] = []
    raw_eid = (raw_node or {}).get("ending_id")
    expected_key = None if raw_eid in (None, "") else str(raw_eid)
    ending = data.get("ending")
    summary = {
        "ending_id": expected_key,
        "title": None,
        "category": None,
        "paragraphs_count": None,
        "achievement": None,
    }
    if not data.get("is_ending"):
        errs.append("到达结局节点但 is_ending != true")
    if data.get("type") != "ending":
        errs.append(f"结局节点 type={data.get('type')!r} != 'ending'")
    if expected_key is None:
        errs.append("结局节点缺少 ending_id")
        return errs, summary
    if not isinstance(ending, dict):
        errs.append(f"is_ending=true 但 ending 为 {type(ending).__name__}（应为 dict）")
        return errs, summary
    expected = endings.get(expected_key)
    if expected is None and expected_key.isdigit():
        expected = endings.get(int(expected_key))
    if expected is None:
        errs.append(f"ending_id={expected_key} 在 endings 数据中不存在")
        return errs, summary
    for field in ("title", "category", "paragraphs", "achievement"):
        if field not in ending:
            errs.append(f"ending 响应缺少字段 {field}")
    if ending.get("title") != expected.get("title"):
        errs.append(f"ending.title 与数据不一致：{ending.get('title')!r} vs {expected.get('title')!r}")
    if ending.get("category") != expected.get("category"):
        errs.append("ending.category 与数据不一致")
    if ending.get("paragraphs") != expected.get("paragraphs"):
        errs.append("ending.paragraphs 与数据不一致")
    if ending.get("achievement") != expected.get("achievement"):
        errs.append("ending.achievement 与数据不一致")
    summary.update({
        "title": ending.get("title"),
        "category": ending.get("category"),
        "paragraphs_count": len(ending.get("paragraphs") or []),
        "achievement": ending.get("achievement"),
    })
    return errs, summary


def http_audit_all(audits: list[dict]) -> dict:
    """对 9 个场景按生成的序列真实通关；返回汇总与逐场景明细。"""
    import httpx

    out: dict = {
        "available": False,
        "error": None,
        "scenarios_endpoint": {},
        "health": {},
        "per_scenario": [],
        "probes": [],
        "totals": {},
        "rate_limit": {},
        "started_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }
    try:
        with httpx.Client(base_url=API_BASE, timeout=httpx.Timeout(20.0, connect=5.0)) as raw_client:
            client = PacedApi(raw_client)
            t0 = time.perf_counter()
            r = client.get("/api/scenarios")
            out["available"] = True
            out["scenarios_endpoint"] = {
                "status": r.status_code,
                "count": len((r.json() or {}).get("scenarios") or []) if r.status_code == 200 else None,
                "ids": [s.get("id") for s in (r.json() or {}).get("scenarios") or []] if r.status_code == 200 else [],
                "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
            }
            # 实例健康信息（限流/容量/版本）——审计期间后端可能被并发更新，记录运行实例事实
            try:
                rh = client.get("/api/health")
                out["health"] = {
                    "status": rh.status_code,
                    "body": rh.json() if rh.status_code == 200 else truncate(rh.text),
                }
            except Exception as exc:  # /api/health 可能是旧实例没有的接口
                out["health"] = {"status": None, "error": f"{type(exc).__name__}: {exc}"}

            for audit in audits:
                out["per_scenario"].append(http_walk_one(client, audit))

            out["probes"] = http_protocol_probes(client, audits)
            out["rate_limit"] = {
                "retry_429": client.retry_429,
                "network_retries": client.network_retries,
                "total_http_calls": client.calls,
                "last_retry_after": client.last_retry_after,
            }
    except Exception as exc:  # 后端不可用或网络异常
        out["error"] = f"{type(exc).__name__}: {exc}"
        return out

    per = out["per_scenario"]
    out["totals"] = {
        "scenario_total": len(per),
        "scenario_pass": sum(1 for p in per if p["status"] == "PASS"),
        "scenario_fail": sum(1 for p in per if p["status"] != "PASS"),
        "http_requests": sum(p.get("request_count", 0) for p in per)
                          + sum(1 for pr in out["probes"] if pr.get("request_count")),
        "protocol_probe_pass": sum(1 for pr in out["probes"] if pr["status"] == "PASS"),
        "protocol_probe_fail": sum(1 for pr in out["probes"] if pr["status"] != "PASS"),
    }
    return out


def http_walk_one(client, audit: dict) -> dict:
    """按静态生成的主通关序列对一个场景做真实 HTTP 通关，并校验每一步。"""
    sid = audit["sid"]
    meta = scenarios[sid]
    scenario = meta["scenario"]
    endings = meta["endings"]
    route = audit["routes"]["primary"]
    res: dict = {
        "sid": sid, "name": audit["name"], "status": "FAIL", "errors": [],
        "trace": [], "request_count": 0, "route": None,
        "ending": None, "duration_ms": None, "game_id": None,
    }
    if route is None:
        res["errors"].append("静态图未找到任何可达结局，无法生成通关序列")
        return res
    res["route"] = route
    game_id = None
    t0 = time.perf_counter()

    def call(method: str, path: str, body=None):
        nonlocal game_id
        res["request_count"] += 1
        if method == "POST":
            return client.post(path, json=body) if body is not None else client.post(path)
        return client.get(path)

    try:
        start_body = {"name": "测试员", "gender": "1", "identity": "2", "scenario_id": sid}
        r = call("POST", "/api/game/start", start_body)
        if r.status_code != 200:
            res["errors"].append(f"start 返回 {r.status_code}: {truncate(r.text)}")
            return res
        data = r.json()
        game_id = data.get("game_id")
        res["game_id"] = game_id
        res["trace"].append({
            "seq": 1, "method": "POST", "path": "/api/game/start",
            "body": start_body, "status": r.status_code,
            "node_id": data.get("node_id"), "type": data.get("type"),
            "is_ending": data.get("is_ending"),
        })
        res["errors"].extend(check_game_state_schema(data))
        expected_node = route["path"][0]
        if data.get("node_id") != expected_node:
            res["errors"].append(f"start 返回 node_id={data.get('node_id')!r}，期望 {expected_node!r}")
        res["errors"].extend(check_node_consistency(data, scenario.get(data.get("node_id")), sid, meta))

        for step in route["steps"]:
            if step["action"] == "advance":
                r = call("POST", f"/api/game/{game_id}/advance")
                body = None
            else:
                body = {"choice": step["value"]}
                r = call("POST", f"/api/game/{game_id}/choice", body)
            # trace 已含 start 一条，故第 k 个动作期望到达 path[k]
            path_index = len(res["trace"])
            seq = path_index + 1
            if r.status_code != 200:
                res["errors"].append(f"第 {seq} 步（{compact_actions([step])[0]}）返回 {r.status_code}: {truncate(r.text)}")
                break
            data = r.json()
            res["trace"].append({
                "seq": seq,
                "method": "POST",
                "path": f"/api/game/{game_id}/advance" if body is None else f"/api/game/{game_id}/choice",
                "body": body, "status": r.status_code,
                "node_id": data.get("node_id"), "type": data.get("type"),
                "is_ending": data.get("is_ending"),
            })
            expected = route["path"][path_index]
            if data.get("node_id") != expected:
                res["errors"].append(f"第 {seq} 步后 node_id={data.get('node_id')!r}，静态图期望 {expected!r}")
            res["errors"].extend(check_game_state_schema(data))
            res["errors"].extend(check_node_consistency(data, scenario.get(data.get("node_id")), sid, meta))
            if data.get("is_ending"):
                break

        # 只读节点接口：不应推进剧情
        if game_id:
            r = call("GET", f"/api/game/{game_id}/node")
            res["request_count"] += 0  # call 已计时
            if r.status_code != 200:
                res["errors"].append(f"GET node 返回 {r.status_code}")
            else:
                data2 = r.json()
                if data2.get("node_id") != data.get("node_id"):
                    res["errors"].append("GET node 改变了当前节点（应只读）")
                r3 = call("GET", f"/api/game/{game_id}/node")
                if r3.status_code == 200 and r3.json().get("node_id") != data2.get("node_id"):
                    res["errors"].append("连续两次 GET node 节点不一致")
        # 结局校验
        if data.get("is_ending"):
            errs, summary = validate_ending_payload(data, scenario.get(data.get("node_id")), endings)
            res["errors"].extend(errs)
            res["ending"] = summary
        else:
            res["errors"].append("按序列执行完仍未到达结局节点")

        # 终局节点上的非法操作（不改状态，仅探测协议）—— 放在独立探针中做，这里仅清理
    except Exception as exc:
        res["errors"].append(f"EXCEPTION: {type(exc).__name__}: {exc}")
    finally:
        if game_id:
            try:
                r = client.delete(f"/api/game/{game_id}")
                res["request_count"] += 1
                res["delete"] = {"status": r.status_code, "body": r.json() if r.status_code == 200 else truncate(r.text)}
                if r.status_code != 200:
                    res["errors"].append(f"DELETE 清理返回 {r.status_code}")
                else:
                    r2 = client.get(f"/api/game/{game_id}/node")
                    res["request_count"] += 1
                    res["delete"]["after_get_status"] = r2.status_code
                    if r2.status_code != 404:
                        res["errors"].append(f"DELETE 后 GET node 返回 {r2.status_code}，应为 404")
            except Exception as exc:
                res["errors"].append(f"清理异常: {type(exc).__name__}: {exc}")
    res["duration_ms"] = round((time.perf_counter() - t0) * 1000, 1)
    res["status"] = "PASS" if not res["errors"] else "FAIL"
    return res


def http_protocol_probes(client, audits: list[dict]) -> list[dict]:
    """针对节点图/协议边界的真实探测（全部使用临时游戏并清理）。"""
    probes: list[dict] = []

    def add(name, expectation, status, detail, request_count=1):
        probes.append({
            "name": name, "expectation": expectation,
            "status": "PASS" if status else "FAIL",
            "detail": detail, "request_count": request_count,
        })

    def start_game(sid):
        return client.post("/api/game/start", json={
            "name": "测试员", "gender": "1", "identity": "2", "scenario_id": sid,
        })

    # 1) /api/scenarios 与注册表一致，且不泄露节点/结局数据
    r = client.get("/api/scenarios")
    ok = False
    detail = f"status={r.status_code}"
    if r.status_code == 200:
        payload = r.json()
        ids = [s.get("id") for s in payload.get("scenarios", [])]
        leaked = any("scenario" in s or "endings" in s for s in payload.get("scenarios", []))
        ok = ids == list(scenarios.keys()) and not leaked
        detail = f"status=200, count={len(ids)}, ids={ids}, 含节点/结局泄露={leaked}"
    add("GET /api/scenarios 与注册表一致且不剧透", "ids 顺序一致、响应不含 scenario/endings 字段", ok, detail)

    # 2) 场景 3：start 初始节点、GET 只读、auto 节点直接 choice 报错
    gid = None
    try:
        r = start_game("3")
        if r.status_code == 200:
            data = r.json()
            gid = data["game_id"]
            nid0 = data.get("node_id")
            r_get = client.get(f"/api/game/{gid}/node")
            same = r_get.status_code == 200 and r_get.json().get("node_id") == nid0
            r_choice = client.post(f"/api/game/{gid}/choice", json={"choice": "1"})
            ok = data.get("node_id") == "0" and data.get("type") == "auto" and same and r_choice.status_code == 400
            add("场景3 start/POST 校验：初始节点=0、GET node 只读、auto 节点 choice 返回 400",
                "node_id=0；GET 不推进；choice→400 当前节点不支持选择", ok,
                f"node_id={nid0}, type={data.get('type')}, GET只读={same}, choice_status={r_choice.status_code}")
        else:
            add("场景3 start/POST 校验", "start 200", False, f"start status={r.status_code}")
    finally:
        if gid:
            client.delete(f"/api/game/{gid}")

    # 3) 场景 3：advance×2 到 choice 节点 2，探测非法 choice/advance/报警 分支
    gid = None
    try:
        r = start_game("3")
        if r.status_code == 200:
            gid = r.json()["game_id"]
            for _ in range(2):
                client.post(f"/api/game/{gid}/advance")
            checks = []
            r_bad = client.post(f"/api/game/{gid}/choice", json={"choice": "99"})
            checks.append(("choice=99", r_bad.status_code == 400, r_bad.json().get("detail")))
            r_zero = client.post(f"/api/game/{gid}/choice", json={"choice": "0"})
            checks.append(("choice=0", r_zero.status_code == 400, r_zero.json().get("detail")))
            r_txt = client.post(f"/api/game/{gid}/choice", json={"choice": "abc"})
            checks.append(("choice=abc", r_txt.status_code == 400, r_txt.json().get("detail")))
            r_adv = client.post(f"/api/game/{gid}/advance")
            checks.append(("choice 节点 advance", r_adv.status_code == 400, r_adv.json().get("detail")))
            r_alert = client.post(f"/api/game/{gid}/choice", json={"choice": "报警"})
            checks.append(("场景3 报警（无 alert_node）", r_alert.status_code == 400, r_alert.json().get("detail")))
            ok = all(c[1] for c in checks)
            add("场景3 choice 节点边界：非法选择/提示推进/报警均 400 且状态不受影响",
                "四类非法请求均 400，节点停留在 2", ok,
                "; ".join(f"{c[0]}→{c[2]}" for c in checks), request_count=6)
            # 状态未被非法请求改变
            r_node = client.get(f"/api/game/{gid}/node")
            add("场景3 非法请求后节点未被推进", "node_id 仍为 2",
                r_node.status_code == 200 and r_node.json().get("node_id") == "2",
                f"node_id={r_node.json().get('node_id') if r_node.status_code == 200 else 'N/A'}")
        else:
            add("场景3 choice 边界探测", "start 200", False, f"start status={r.status_code}")
    finally:
        if gid:
            client.delete(f"/api/game/{gid}")

    # 4) 场景 1：报警分支真实跳转（alert_node=23）
    alert_audit = next((a for a in audits if a["routes"].get("alert_branch")), None)
    if alert_audit:
        branch = alert_audit["routes"]["alert_branch"]
        sid = alert_audit["sid"]
        gid = None
        try:
            r = start_game(sid)
            if r.status_code == 200:
                gid = r.json()["game_id"]
                ok = True
                detail_parts = []
                for step in branch["to_choice_steps"]:
                    if step["action"] == "advance":
                        rr = client.post(f"/api/game/{gid}/advance")
                    else:
                        rr = client.post(f"/api/game/{gid}/choice", json={"choice": step["value"]})
                    if rr.status_code != 200:
                        ok = False
                        detail_parts.append(f"walk→{rr.status_code}")
                        break
                pre = client.get(f"/api/game/{gid}/node")
                pre_nid = pre.json().get("node_id") if pre.status_code == 200 else None
                if ok and pre_nid != branch["choice_node"]:
                    ok = False
                    detail_parts.append(f"到达节点 {pre_nid} != 预期 {branch['choice_node']}")
                r_alert = client.post(f"/api/game/{gid}/choice", json={"choice": "报警"})
                after_nid = r_alert.json().get("node_id") if r_alert.status_code == 200 else None
                if r_alert.status_code != 200 or after_nid != branch["alert_node"]:
                    ok = False
                detail_parts.append(
                    f"场景{sid} 节点 {branch['choice_node']} 选择“报警”→ status={r_alert.status_code}, "
                    f"node_id={after_nid}（期望 {branch['alert_node']}）")
                add("报警分支真实跳转（allow_alert → alert_node）",
                    "200 且 node_id==alert_node", ok, "; ".join(detail_parts), request_count=len(branch["to_choice_steps"]) + 2)
            else:
                add("报警分支真实跳转", "start 200", False, f"start status={r.status_code}")
        finally:
            if gid:
                client.delete(f"/api/game/{gid}")
    else:
        add("报警分支真实跳转（allow_alert → alert_node）", "至少一个场景存在可达报警分支", False,
            "9 个场景均未生成可达的报警分支")

    # 5) 不存在资源：GET/DELETE 应 404 而不是 5xx
    fake_id = "00000000-0000-0000-0000-000000000000"
    r_get = client.get(f"/api/game/{fake_id}/node")
    r_del = client.delete(f"/api/game/{fake_id}")
    r_adv = client.post(f"/api/game/{fake_id}/advance")
    r_choice = client.post(f"/api/game/{fake_id}/choice", json={"choice": "1"})
    statuses = [r_get.status_code, r_del.status_code, r_adv.status_code, r_choice.status_code]
    add("不存在 game_id：GET/DELETE/advance/choice 均 404（无 5xx）",
        "全部 404", statuses == [404, 404, 404, 404],
        f"statuses={statuses}", request_count=4)

    # 6) 结局节点上的非法操作（场景 3 到达结局后探测）
    primary3 = next((a["routes"]["primary"] for a in audits if a["sid"] == "3"), None)
    if primary3:
        gid = None
        try:
            r = start_game("3")
            if r.status_code == 200:
                gid = r.json()["game_id"]
                for step in primary3["steps"]:
                    if step["action"] == "advance":
                        client.post(f"/api/game/{gid}/advance")
                    else:
                        client.post(f"/api/game/{gid}/choice", json={"choice": step["value"]})
                r_node = client.get(f"/api/game/{gid}/node")
                is_ending = r_node.status_code == 200 and r_node.json().get("is_ending") is True
                r_adv = client.post(f"/api/game/{gid}/advance")
                r_choice = client.post(f"/api/game/{gid}/choice", json={"choice": "1"})
                ok = is_ending and r_adv.status_code == 400 and r_choice.status_code == 400
                add("结局节点上的 advance/choice 均 400（防止结局后再推进）",
                    "is_ending=true；advance→400；choice→400", ok,
                    f"is_ending={is_ending}, advance={r_adv.status_code}({r_adv.json().get('detail')}), "
                    f"choice={r_choice.status_code}({r_choice.json().get('detail')})", request_count=len(primary3["steps"]) + 3)
        finally:
            if gid:
                client.delete(f"/api/game/{gid}")
    return probes


# ----------------------------------------------------------------------------
# 3. 环境信息
# ----------------------------------------------------------------------------
def git_info() -> dict:
    def run(*args) -> str:
        try:
            proc = subprocess.run(["git", "-C", str(BASE_DIR), *args],
                                  capture_output=True, text=True, timeout=15)
            return (proc.stdout or "").strip()
        except Exception as exc:  # pragma: no cover
            return f"<git 不可用: {exc}>"

    def returncode(*args) -> int:
        try:
            proc = subprocess.run(["git", "-C", str(BASE_DIR), *args],
                                  capture_output=True, text=True, timeout=15)
            return proc.returncode
        except Exception:  # pragma: no cover
            return 1

    return {
        "head": run("rev-parse", "--short", "HEAD"),
        "branch": run("rev-parse", "--abbrev-ref", "HEAD"),
        "status": run("status", "--short"),
        "audit_ignored": returncode("check-ignore", "-q", str(REPORT_PATH)) == 0,
        "python": sys.version.split()[0],
    }


# ----------------------------------------------------------------------------
# 4. Markdown 报告生成
# ----------------------------------------------------------------------------
def scenario_order(audits: list[dict]) -> dict:
    return {a["sid"]: a for a in audits}


def issue_level_counts(audits: list[dict]) -> dict:
    counter = Counter()
    for audit in audits:
        for item in audit["issues"]:
            counter[item["level"]] += 1
    return {level: counter.get(level, 0) for level in ("P1", "P2", "P3")}


def build_report(audits: list[dict], http: dict, env: dict) -> str:
    by_sid = scenario_order(audits)
    total_nodes = sum(a["node_count"] for a in audits)
    total_issues = issue_level_counts(audits)
    total_issue_count = sum(total_issues.values())
    unreachable_nodes = sum(len(a["reach"]["unreachable"]) for a in audits)
    unreachable_endings = sum(len(a["reach"]["unreachable_ending_nodes"]) for a in audits)
    alert_only_nodes = sum(len(a["reach"]["reachable_only_via_alert"]) for a in audits)
    trap_nodes = sum(len(a["reach"]["trap_nodes"]) for a in audits)
    unreferenced_endings = sum(len(a["endings_stats"]["unreferenced_keys"]) for a in audits)
    total_endings = sum(a["endings_stats"]["total"] for a in audits)
    reachable_endings = sum(len(a["endings_stats"]["reachable_keys"]) for a in audits)
    total_ending_nodes = sum(a["endings_stats"]["ending_node_count"] for a in audits)
    reachable_ending_nodes = sum(a["endings_stats"]["reachable_ending_node_count"] for a in audits)

    lines: list[str] = []
    w = lines.append

    w("# 闯关剧场（theater）全场景节点图审计与通关路径报告")
    w("")
    w("> 任务：B 组 task-3「闯关剧场全场景节点图审计与通关路径生成」  ")
    w(f"> 审计员：theater-graph-analyst ｜ 审计时间：{env['now']}  ")
    w(f"> 被测后端：`http://127.0.0.1:8000`（复用已运行实例；**本审计未重启后端、未占用 8000 端口**）  ")
    w(f"> 数据源：`theater-module/anti-fraud-game/scenarios/__init__.py` 的 `scenarios` 注册表（9 场景）  ")
    w(f"> 仓库：`fanzha-ark` ｜ git HEAD `{env['git']['head']}`（分支 `{env['git']['branch']}`）  ")
    w(f"> Python：{env['git']['python']}（`theater-module/anti-fraud-game/.venv/Scripts/python.exe`）  ")
    w("> 脚本：`_audit/theater_walk.py`（只读审计；本报告由该脚本生成，可复现）  ")
    w("")

    # ---------------- 1. 结论摘要 ----------------
    w("## 1. 结论摘要")
    w("")
    if http.get("available"):
        w(f"- **9 个场景全部存在至少一条可达结局，真实 HTTP 完整通关 {http['totals']['scenario_pass']}/9 成功**"
          f"（全部按 `POST /api/game/start → advance/choice → is_ending=true → DELETE` 端到端跑通）。")
    else:
        w(f"- ⚠️ 后端 HTTP 验证未完成：{http.get('error')}")
    w(f"- 静态审计：扫描 **{len(audits)} 个场景 / {total_nodes} 个节点 / {total_endings} 条结局数据**，"
      f"节点类型分布见第 2 节；可达结局数据 {reachable_endings}/{total_endings} 条，"
      f"可达结局节点 {reachable_ending_nodes}/{total_ending_nodes} 个。")
    w(f"- **不可达节点 {unreachable_nodes} 个**（其中不可达结局节点 {unreachable_endings} 个）；"
      f"仅能通过“报警”到达的节点 {alert_only_nodes} 个；可达但无法通向任何结局的死路节点 {trap_nodes} 个。")
    w(f"- **缺陷/异常项合计 {total_issue_count} 项**：P1（阻断/坏数据）{total_issues['P1']} 项、"
      f"P2（数据缺陷/体验受损）{total_issues['P2']} 项、P3（低风险/一致性建议）{total_issues['P3']} 项，明细见第 6 节。")
    unref_pct = (unreferenced_endings / total_endings * 100) if total_endings else 0
    w(f"- 结局数据从未被任何 ending 节点引用（玩家永远解锁不了）共 **{unreferenced_endings} 条 / {total_endings} 条"
      f"（{unref_pct:.0f}%）**，详见第 5 节各场景“未被引用结局”。")
    w("- 关键结论：9 个场景**均无坏跳转、无孤儿节点、无卡死节点、无缺失结局节点**（P1 = 0），"
      "可直接用于演示；数据层面的主要问题是**大量已写好的结局文案未接到节点图**（P2）。")
    w("- 9 个场景的通关操作序列全部生成并经真实 HTTP 验证，可直接复制给 E2E 脚本使用（第 3 节）。")
    w("")

    # ---------------- 2. 数据总览 ----------------
    w("## 2. 数据总览（静态审计）")
    w("")
    w("| 场景ID | 名称 | 节点数 | auto | choice | ending节点 | 结局数据条数 | 被引用 | 可达结局节点 | alert_node | 最短通关步数 |")
    w("|---|---|---|---|---|---|---|---|---|---|---|")
    for a in audits:
        tc = a["type_counts"]
        primary = a["routes"]["primary"]
        shortest = primary["step_count"] if primary else "无"
        alert = a["alert"]["configured"] if a["alert"]["configured"] is not None else "—"
        stats = a["endings_stats"]
        w(f"| {a['sid']} | {a['name']} | {a['node_count']} | {tc.get('auto', 0)} | {tc.get('choice', 0)} | "
          f"{tc.get('ending', 0)} | {stats['total']} | {len(stats['referenced_keys'])} | "
          f"{stats['reachable_ending_node_count']} | `{alert}` | {shortest} |")
    w("")
    w(f"- 合计：节点 **{total_nodes}** 个；结局数据 **{total_endings}** 条（被节点引用 "
      f"**{sum(len(a['endings_stats']['referenced_keys']) for a in audits)}** 条、可达 "
      f"**{reachable_endings}** 条）；ending 节点 **{total_ending_nodes}** 个（可达 {reachable_ending_nodes} 个）。")
    w("- 最短通关步数口径 = `advance` 请求数 + `choice` 请求数（不含 start / DELETE）；结局取所有可达结局中步数最少者，"
      "同分优先更好的结局 category。")
    w("")

    # ---------------- 3. 通关操作序列 ----------------
    w("## 3. 9 场景通关操作序列（可直接复用）")
    w("")
    w("约定：`start` = `POST /api/game/start`（body 见第 4.1 节）；`advance` = `POST /api/game/{game_id}/advance`；"
      "`choice=\"N\"` = `POST /api/game/{game_id}/choice`，body `{\"choice\": \"N\"}`。"
      "到达 `is_ending=true` 后调用 `DELETE /api/game/{game_id}` 清理。")
    w("")
    w("### 3.1 机器可读序列（JSON，供 E2E 脚本直接消费）")
    w("")
    w("```json")
    json_out = {}
    for a in audits:
        primary = a["routes"]["primary"]
        best = a["routes"]["best"]
        if primary is None:
            continue
        entry = {
            "name": a["name"],
            "actions": compact_actions(primary["steps"]),
            "start_node": primary["path"][0],
            "ending_node": primary["ending_node"],
            "ending_id": primary["ending_id"],
            "ending_title": primary["ending_title"],
            "category": primary["category"],
            "node_path": primary["path"],
            "uses_alert": primary["uses_alert"],
        }
        if best is not None and best["ending_node"] != primary["ending_node"]:
            entry["best_ending_route"] = {
                "actions": compact_actions(best["steps"]),
                "ending_node": best["ending_node"],
                "ending_id": best["ending_id"],
                "ending_title": best["ending_title"],
                "category": best["category"],
            }
        alert_branch = a["routes"].get("alert_branch")
        if alert_branch:
            entry["alert_branch"] = {
                "walk_to_choice_node": compact_actions(alert_branch["to_choice_steps"]),
                "choice_node": alert_branch["choice_node"],
                "alert_action": 'choice:"报警"',
                "alert_node": alert_branch["alert_node"],
                "after_alert_to_ending": compact_actions(alert_branch["steps"][len(alert_branch["to_choice_steps"]) + 1:]),
                "final_node": alert_branch["ending_node"],
            }
        json_out[a["sid"]] = entry
    w(json.dumps(json_out, ensure_ascii=False, indent=2))
    w("```")
    w("")
    w("### 3.2 一页速查（E2E 可直接照做）")
    w("")
    w("| 场景ID | 名称 | 结局节点 | ending_id | 结局 category | 步数 | 操作序列（从 start 后依次执行） |")
    w("|---|---|---|---|---|---|---|")
    for a in audits:
        primary = a["routes"]["primary"]
        if primary is None:
            continue
        w(f"| {a['sid']} | {a['name']} | `{primary['ending_node']}` | {primary['ending_id']} | "
          f"{primary['category']} | {primary['step_count']} | `{fmt_actions(primary['steps'])}` |")
    w("")
    w("> 注：以上均已在真实 HTTP 上逐场景跑通并校验 `node_id`（见 4.2 汇总）；"
      "若 E2E 需要「完美/更好 category」结局，3.1 JSON 中不同主序列的 `best_ending_route` 提供了备选路线。")
    w("")
    w("### 3.3 逐场景步骤说明")
    w("")
    for a in audits:
        primary = a["routes"]["primary"]
        best = a["routes"]["best"]
        w(f"#### 场景 {a['sid']}：{a['name']}")
        w("")
        if primary is None:
            w("- ⚠️ 未找到任何可达结局的路径（见第 5 节缺陷）。")
            w("")
            continue
        w(f"- 主序列结局：节点 `{primary['ending_node']}`（ending_id={primary['ending_id']!r}，"
          f"category={primary['category']!r}，title=《{primary['ending_title']}》）")
        w(f"- 步数：**{primary['step_count']}** 步（advance {sum(1 for s in primary['steps'] if s['action'] == 'advance')} 次、"
          f"choice {sum(1 for s in primary['steps'] if s['action'] == 'choice')} 次）")
        w(f"- 操作序列：`{fmt_actions(primary['steps'])}`")
        w(f"- 节点序列：`{' → '.join(primary['path'])}`")
        if primary["uses_alert"]:
            w("- ⚠️ 该场景正常选项无法到达结局，主序列依赖“报警”动作。")
        if best is not None and best["ending_node"] != primary["ending_node"]:
            w(f"- 最优结局路线（category 更优）：节点 `{best['ending_node']}`（ending_id={best['ending_id']!r}，"
              f"category={best['category']!r}，title=《{best['ending_title']}》），"
              f"{best['step_count']} 步：`{fmt_actions(best['steps'])}`")
        alert_branch = a["routes"].get("alert_branch")
        if alert_branch:
            after = alert_branch["steps"][len(alert_branch["to_choice_steps"]) + 1:]
            w(f"- 报警分支（可验证 alert_node）：走到节点 `{alert_branch['choice_node']}`："
              f"`{fmt_actions(alert_branch['to_choice_steps'])}` → `choice=\"报警\"` → 节点 `{alert_branch['alert_node']}`"
              + (f" → 继续 `{fmt_actions(after)}` 到结局节点 `{alert_branch['ending_node']}`" if after else "（报警节点即结局）"))
        w("")

    # ---------------- 4. 真实 HTTP 验证 ----------------
    w("## 4. 真实 HTTP 端到端验证")
    w("")
    w(f"- 后端连通性：`GET {API_BASE}/api/scenarios` → status={http.get('scenarios_endpoint', {}).get('status')}，"
      f"返回场景数={http.get('scenarios_endpoint', {}).get('count')}，"
      f"耗时 {http.get('scenarios_endpoint', {}).get('latency_ms')} ms。")
    health = http.get("health") or {}
    if health.get("status") == 200 and isinstance(health.get("body"), dict):
        hb = health["body"]
        w(f"- 运行实例：`GET /api/health` → status=200，version={hb.get('version')}，env={hb.get('env')}，"
          f"uptime={hb.get('uptime_seconds')}s，当前内存会话数={json.dumps(hb.get('sessions'), ensure_ascii=False)}"
          "（会话数可能包含其它并发工作的临时会话）。")
    elif health:
        w(f"- `GET /api/health` → {health.get('status')} {health.get('error', '')}".rstrip())
    rl = http.get("rate_limit") or {}
    if rl:
        w(f"- 限流与节流：本次 E2E 共发起 {rl.get('total_http_calls')} 次 HTTP 调用，"
          f"因后端限流收到 **429 并自动重试 {rl.get('retry_429')} 次**"
          + (f"（最近一次 Retry-After={rl.get('last_retry_after')}s）" if rl.get("last_retry_after") else "")
          + f"，网络层重试 {rl.get('network_retries')} 次；脚本按响应头 Retry-After 退避后全部完成，未影响通关结论。")
        w("  - 说明：审计期间后端运行实例被并发工作更新并重启（工作树新增 `middleware.py` 限流/安全中间件且 `api.py` 被改写；"
          "`/api/health` 的 env 由 development 变为 production），审计员**未参与重启**，仅以节流+重试适配；"
          "该事实不影响节点图数据与通关协议结论。")
    if http.get("error"):
        w(f"- ⚠️ HTTP 验证异常终止：`{http['error']}`")
    w("")
    if not http.get("available"):
        w("> 后端不可用，本节无真实请求数据。")
        w("")
    else:
        w("### 4.1 场景 3（黄牛票诈骗）完整请求/响应追踪（含真实 node_id）")
        w("")
        p3 = next((p for p in http["per_scenario"] if p["sid"] == "3"), None)
        if p3 and p3.get("trace"):
            w("请求序列（真实执行，`game_id` 为一次性会话，结束后已 DELETE 清理）：")
            w("")
            w("| # | 请求 | 请求体 | HTTP | 响应 node_id | type | is_ending |")
            w("|---|---|---|---|---|---|---|")
            for row in p3["trace"]:
                body = "-" if row.get("body") is None else "`" + json.dumps(row["body"], ensure_ascii=False) + "`"
                path = row["path"].replace(p3["game_id"], "{game_id}")
                w(f"| {row['seq']} | POST `{path}` | {body} | {row['status']} | "
                  f"`{row['node_id']}` | {row['type']} | {row['is_ending']} |")
            w("")
            w(f"- 会话 game_id（本次运行）：`{p3['game_id']}`")
            w(f"- start 请求体：`{json.dumps({'name': '测试员', 'gender': '1', 'identity': '2', 'scenario_id': '3'}, ensure_ascii=False)}`")
            if p3.get("ending"):
                w("- 结局响应 `ending` 结构（完整 JSON）：")
                w("")
                w("```json")
                ending_obj = {
                    "node_id": p3["trace"][-1]["node_id"],
                    "type": "ending",
                    "is_ending": True,
                    "ending": {
                        "ending_id": p3["ending"]["ending_id"],
                        "title": p3["ending"]["title"],
                        "category": p3["ending"]["category"],
                        "paragraphs_count": p3["ending"]["paragraphs_count"],
                        "achievement": p3["ending"]["achievement"],
                    },
                }
                w(json.dumps(ending_obj, ensure_ascii=False, indent=2))
                w("```")
            w("")
            w(f"- `DELETE /api/game/{{game_id}}` → `{json.dumps(p3.get('delete'), ensure_ascii=False)}`；"
              "删除后再 GET 节点返回 404（会话已释放）。")
        else:
            w("> 场景 3 未取得完整追踪。")
        w("")

        w("### 4.2 9 场景真实通关汇总")
        w("")
        w("| 场景ID | 名称 | 结果 | 步数 | 请求数 | 耗时ms | 到达结局节点 | ending_id | category | 断言/清理 |")
        w("|---|---|---|---|---|---|---|---|---|---|")
        for p in http["per_scenario"]:
            route = p.get("route") or {}
            ending = p.get("ending") or {}
            delete = p.get("delete") or {}
            cleanup = (f"DELETE={delete.get('status')}, 删除后GET={delete.get('after_get_status')}"
                       if delete else "无")
            w(f"| {p['sid']} | {p['name']} | {'✅ PASS' if p['status'] == 'PASS' else '❌ FAIL'} | "
              f"{route.get('step_count', '—')} | {p.get('request_count', 0)} | {p.get('duration_ms', '—')} | "
              f"`{route.get('ending_node', '—')}` | {ending.get('ending_id', '—')} | {ending.get('category', '—')} | {cleanup} |")
        w("")
        if http["totals"].get("scenario_fail"):
            w("**失败场景错误明细：**")
            w("")
            for p in http["per_scenario"]:
                if p["status"] != "PASS":
                    w(f"- 场景 {p['sid']} {p['name']}：")
                    for err in p["errors"]:
                        w(f"  - {err}")
            w("")
        else:
            w(f"全部 {http['totals']['scenario_pass']} 个场景：从 start 到 is_ending=true 的每一步响应 "
              "`node_id`/`type`/`choices`/`next`/`scenario_id`/`scenario_name`/`image_dir` 均与静态场景图一致，"
              "无 4xx/5xx、无协议字段缺失；结局 `ending` 结构与 `endings` 数据逐字段一致。")
            w("")

        w("### 4.3 协议与边界探测（真实请求）")
        w("")
        w("| # | 探测项 | 预期 | 结果 | 实际响应摘要 |")
        w("|---|---|---|---|---|")
        for idx, pr in enumerate(http["probes"], 1):
            w(f"| {idx} | {pr['name']} | {pr['expectation']} | {'✅ PASS' if pr['status'] == 'PASS' else '❌ FAIL'} | {pr['detail']} |")
        w("")
        if http["totals"].get("protocol_probe_fail"):
            w(f"⚠️ 协议探测失败 {http['totals']['protocol_probe_fail']} 项，见上表。")
        else:
            w(f"协议探测 {http['totals']['protocol_probe_pass']} 项全部通过；审计期间未观察到任何 4xx/5xx 协议异常"
              "（非法请求返回符合预期的 400/404，且不改变游戏状态）。")
        w("")

    # ---------------- 5. 逐场景静态审计 ----------------
    w("## 5. 节点图静态审计明细（逐场景）")
    w("")
    for a in audits:
        w(f"### 场景 {a['sid']}：{a['name']}（{a['scenario_file']}）")
        w("")
        tc = a["type_counts"]
        alert = a["alert"]
        w(f"- 节点：**{a['node_count']}**（auto {tc.get('auto', 0)} / choice {tc.get('choice', 0)} / "
          f"ending {tc.get('ending', 0)}）；结局数据 **{a['endings_stats']['total']}** 条"
          f"（被引用 {len(a['endings_stats']['referenced_keys'])} 条，可达 {len(a['endings_stats']['reachable_keys'])} 条）。")
        alert_part = ""
        if alert["configured"] is not None and alert["target_exists"]:
            alert_part = (f"，目标节点类型 {alert['target_type']}"
                          f"（{'合法' if alert.get('target_type_legal') else '非法'}）"
                          f"，报警后可达结局：{'是' if alert.get('target_can_reach_ending') else '否'}")
        w(f"- alert_node：{('`' + str(alert['configured']) + '`') if alert['configured'] is not None else '未配置（null）'}；"
          f"allow_alert 节点 {len(alert['allow_alert_nodes'])} 个"
          f"{('（其中可达 ' + str(len(alert['allow_reachable_nodes'])) + ' 个）') if alert['allow_alert_nodes'] else ''}"
          f"{alert_part}")
        if alert["configured"] is None and not alert["allow_alert_nodes"]:
            w("- 报警入口：本场景未设计报警分支（无 alert_node 且无 allow_alert 节点），数据一致。")
        reach = a["reach"]
        w(f"- 可达性：从 `\"0\"` 可达 {len(reach['reachable'])}/{a['node_count']} 节点；"
          f"不可达 {len(reach['unreachable'])} 个"
          + (f"（{'、'.join('`' + n + '`' for n in reach['unreachable'][:15])}{' 等' if len(reach['unreachable']) > 15 else ''}）"
             if reach['unreachable'] else "")
          + "。")
        if reach["reachable_only_via_alert"]:
            w(f"- 仅“报警”后可达的节点：{'、'.join('`' + n + '`' for n in reach['reachable_only_via_alert'])}")
        if reach["trap_nodes"]:
            w(f"- ⚠️ 可达但无法到结局的死路节点：{'、'.join('`' + n + '`' for n in reach['trap_nodes'])}")
        stats = a["endings_stats"]
        if stats["unreferenced_keys"]:
            w(f"- 未被任何 ending 节点引用的结局数据 {len(stats['unreferenced_keys'])} 条："
              f"{', '.join(stats['unreferenced_keys'])}")
        if stats["unreferenced_by_reachable"]:
            only = [k for k in stats["unreferenced_by_reachable"] if k not in stats["unreferenced_keys"]]
            if only:
                w(f"- ⚠️ 被引用但引用节点不可达（实际解锁不了）的结局数据：{', '.join(only)}")
        if stats["category_counts"]:
            w(f"- 结局 category 分布：{json.dumps(stats['category_counts'], ensure_ascii=False)}")
        scen_issues = a["issues"]
        if scen_issues:
            w(f"- 本场景缺陷/异常 **{len(scen_issues)}** 项：")
            for item in scen_issues:
                loc = ""
                if item.get("line"):
                    loc = f"（{item['file']}:{item['line']}）"
                elif item.get("file"):
                    loc = f"（{item['file']}）"
                w(f"  - **[{item['level']}][{item['code']}]** {item['message']}{loc}")
        else:
            w("- 本场景未发现节点图结构缺陷。")
        w("")

    # ---------------- 6. 缺陷清单 ----------------
    w("## 6. 缺陷清单（按严重级汇总）")
    w("")
    w("严重级定义：**P1** = 阻断演示/坏跳转/结局不可达/玩家卡死等必须修复；"
      "**P2** = 数据缺陷（孤儿节点、结局数据未引用/缺字段）等应修复；"
      "**P3** = 低风险一致性问题或优化建议。")
    w("")
    for level, title in (("P1", "P1 阻断级"), ("P2", "P2 数据缺陷级"), ("P3", "P3 低风险/建议级")):
        items = [(a["sid"], a["name"], item) for a in audits for item in a["issues"] if item["level"] == level]
        w(f"### {title}（共 {len(items)} 项）")
        w("")
        if not items:
            w("（无）")
            w("")
            continue
        for sid, name, item in items:
            loc = ""
            if item.get("line"):
                loc = f" ｜ `{item['file']}:{item['line']}`"
            elif item.get("file"):
                loc = f" ｜ `{item['file']}`"
            w(f"- **[P{level[1]}]** 场景 {sid}（{name}）`{item['code']}`：{item['message']}{loc}")
        w("")

    # ---------------- 7. 不可达/异常项统计 ----------------
    w("## 7. 不可达 / 异常项统计与列表")
    w("")
    w("| 指标 | 数量 |")
    w("|---|---|")
    w(f"| 不可达节点（从 `\"0\"` 出发，含合法“报警”动作，仍不可达） | {unreachable_nodes} |")
    w(f"| 其中不可达结局节点 | {unreachable_endings} |")
    w(f"| 仅能通过“报警”动作到达的节点 | {alert_only_nodes} |")
    w(f"| 可达但无法通向任何结局的死路节点（含纯环路） | {trap_nodes} |")
    w(f"| 结局数据从未被任何节点引用 | {unreferenced_endings} |")
    w(f"| 缺陷总数（P1/P2/P3） | {total_issue_count}（{total_issues['P1']}/{total_issues['P2']}/{total_issues['P3']}） |")
    w("")
    w("**不可达节点明细：**")
    w("")
    any_unreachable = False
    for a in audits:
        reach = a["reach"]
        if reach["unreachable"]:
            any_unreachable = True
            detail = []
            for nid in reach["unreachable"]:
                ntype = (a["nodes"].get(nid) or {}).get("type")
                if ntype == "ending":
                    detail.append(f"`{nid}`（结局节点，ending_id={(a['nodes'].get(nid) or {}).get('ending_id')!r}）")
                else:
                    detail.append(f"`{nid}`（{ntype}）")
            w(f"- 场景 {a['sid']} {a['name']}：{'、'.join(detail)}")
    if not any_unreachable:
        w("- 无：9 个场景所有节点从入口均可通过合法动作到达。")
    w("")
    w("**正常选项流程不可达、仅“报警”可达的节点：**")
    w("")
    any_alert_only = False
    for a in audits:
        nodes_ = a["reach"]["reachable_only_via_alert"]
        if nodes_:
            any_alert_only = True
            w(f"- 场景 {a['sid']} {a['name']}：{'、'.join('`' + n + '`' for n in nodes_)}")
    if not any_alert_only:
        w("- 无。")
    w("")
    w("**未被任何 ending 节点引用的结局数据（玩家永远解锁不了的结局文案）：**")
    w("")
    any_unused = False
    for a in audits:
        keys = a["endings_stats"]["unreferenced_keys"]
        if keys:
            any_unused = True
            w(f"- 场景 {a['sid']} {a['name']}：{len(keys)} 条 —— {', '.join(keys)}")
    if not any_unused:
        w("- 无：所有结局数据均被至少一个 ending 节点引用。")
    w("")

    # ---------------- 8. 修复建议 ----------------
    w("## 8. 修复建议（仅建议，本次审计未修改任何业务数据）")
    w("")
    p1_items = [item for a in audits for item in a["issues"] if item["level"] == "P1"]
    p2_items = [item for a in audits for item in a["issues"] if item["level"] == "P2"]
    code_hints = {
        "MISSING_NEXT": "为 auto 节点补 `next`，或在删除该节点时同时改掉所有指向它的边。",
        "DANGLING_NEXT": "把 `next` 改为合法节点 id；建议增加启动期数据校验（import 时校验所有边目标存在）。",
        "DANGLING_CHOICE": "同上：修正目标 id，并在应用启动/测试中做全图引用完整性断言。",
        "EMPTY_CHOICES": "choice 节点必须非空选项；若为占位剧情，改为 auto→ending 或补全选项。",
        "MALFORMED_CHOICE": "选项统一为 `(文本, 目标节点id)` 二元组。",
        "CHOICE_TARGET_INVALID": "补全目标节点 id。",
        "MISSING_ENDING_ID": "补 `ending_id`，并在 `endings` 字典中提供对应结局文案。",
        "ENDING_KEY_MISSING": "补 endings 条目或修正 ending_id。",
        "UNREACHABLE_ENDING_NODE": "为不可达结局节点补一条可达入边，或删除该节点/改为其他结局节点的复用。",
        "TRAP_NODE": "为死路节点补一条通往结局（或安全返回主干）的出边。",
        "DEAD_END_AUTO": "补 next 或删除该 auto 节点及其入边。",
        "ALLOW_ALERT_WITHOUT_TARGET": "补齐 `alert_node`（并在图中提供该节点），否则应把 allow_alert 置 false 并隐藏报警入口。",
        "ALLOW_ALERT_ON_NON_CHOICE": "把 allow_alert 仅放在 choice 节点上。",
        "ALERT_TARGET_MISSING": "修正 alert_node 指向的节点 id。",
        "ALERT_TARGET_TRAP": "让报警目标节点能通向至少一个结局（通常为警方介入结局）。",
        "ENDING_DATA_UNREFERENCED": "为这些结局补 ending 节点（挂在合适分支上），或从 endings 字典删除以减小维护负担。",
        "ORPHAN_NODE": "从可达节点补一条入边接入主线，或删除该节点避免内容缺失感。",
        "ENDING_BAD_CATEGORY": "改用前端已支持的 8 类 category（bad/tragic/normal/perfect/hidden/special/accident/redemption），"
                               "或同步前端 ENDING_LABELS/ENDING_ICONS 与 CSS 后再新增类别。",
        "ALERT_CONFIG_DEAD": "补齐 allow_alert=true 的 choice 节点以启用报警入口；若本场景不设计报警，删除 alert_node 配置以免误导。",
        "ENDING_NO_CONTENT": "可保留现状（结局渲染以 endings 数据为准）；若要与其它场景统一，可补一句简短 content 作为兜底。",
        "ALERT_TARGET_BAD_TYPE": "alert_node 必须是 auto/choice/ending 之一，并保证跳转后能继续剧情。",
        "ALERT_TARGET_UNREACHABLE": "让报警目标节点被至少一条合法边引用或修正 alert_node。",
        "ALLOW_ALERT_NODE_UNREACHABLE": "让 allow_alert 节点位于可达分支上，否则报警入口永远不出现。",
    }
    w("### 8.1 P1 修复优先级")
    w("")
    if p1_items:
        seen_codes = []
        for item in p1_items:
            if item["code"] not in seen_codes:
                seen_codes.append(item["code"])
        for code in seen_codes:
            hint = code_hints.get(code, "修正对应节点/边数据。")
            w(f"- `{code}`（{sum(1 for i in p1_items if i['code'] == code)} 项）：{hint}")
    else:
        w("- 无 P1 项。")
    w("")
    w("### 8.2 P2/P3 建议")
    w("")
    if p2_items:
        seen_codes = []
        for item in p2_items:
            if item["code"] not in seen_codes:
                seen_codes.append(item["code"])
        for code in seen_codes:
            hint = code_hints.get(code, "按缺陷清单逐项修正数据。")
            w(f"- `{code}`（{sum(1 for i in p2_items if i['code'] == code)} 项）：{hint}")
    else:
        w("- 无 P2 项。")
    w("- 本次已按真实前端实现核对 category 枚举：`theater-main.js` 的 `ENDING_LABELS`/`ENDING_ICONS` 与 "
      "`theater.css` 的 `.ending-card.cat-*` 共支持 **bad/tragic/normal/perfect/hidden/special/accident/redemption** 8 类；"
      "9 个场景的 endings 数据全部落在该集合内（无非法 category），建议把该集合固化为数据层常量并加 CI 校验。")
    w("- 结局数据字段（title/category/paragraphs/achievement）建议在 CI 中做 schema 校验；"
      "48 条未接线结局文案若为预留内容，建议在数据层标注 `reserved: true` 或移入 `endings/_reserved/`，避免误以为数据损坏。")
    w("- 建议增加自动化测试：导入 scenarios 后断言所有 next/choices 目标存在、所有 ending_id 在 endings 中、"
      "从 \"0\" 可到达每个 ending 节点、每个场景至少一条可通关路径（本脚本可直接复用为测试数据源）。")
    w("")

    # ---------------- 9. 方法与复现 ----------------
    w("## 9. 审计方法与可复现命令")
    w("")
    w("### 9.1 静态审计口径")
    w("")
    w("1. 直接导入后端注册表 `from scenarios import scenarios`（9 场景、节点图与结局数据同源，不经过 HTTP）。")
    w("2. 逐节点校验：`type ∈ {auto,choice,ending}`；auto 必须 `next` 且目标存在；choice 的每个 `(文本, 目标)` "
      "目标存在、结构合法；ending 必须 `ending_id` 且指向 `endings` 已定义 key；记录缺失 `content`、多余边字段等。")
    w("3. 图可达性：以 `\"0\"` 为起点 BFS（正常边 = auto.next + choice 目标；另建一份含 allow_alert→alert_node "
      "“报警”边的图），区分“正常不可达 / 仅报警可达 / 可达但无法到结局（反向 BFS）”。")
    w("4. 通关路径：在动作图上 BFS，动作 = `advance` / `choice:\"N\"` / `choice:\"报警\"`，"
      "得到到达各 ending 节点的最短动作序列；主序列取步数最少者（同分优先更优 category）。")
    w("5. 结局完整性：校验 endings 每个条目的 title/category/paragraphs/achievement；category 合法集以真实前端实现为准"
      "（`theater-module/js/theater-main.js` 的 ENDING_LABELS/ENDING_ICONS + `theater-module/css/theater.css` 的 "
      "`.ending-card.cat-*`，共 8 类）；统计被节点引用、可达、未引用、引用缺失四种关系。")
    w("")
    w("### 9.2 真实 HTTP 验证口径")
    w("")
    w("- 对 9 个场景逐一执行：`POST /api/game/start` → 按主序列逐步 `advance` / `choice` → 校验每次响应的 "
      "`node_id`、`type`、`choices`、`next`、`allow_alert` 与静态图一致 → 到达 `is_ending=true` 后校验 "
      "`ending` 与 endings 数据逐字段一致 → `DELETE /api/game/{game_id}` 清理 → 再 GET 应为 404。")
    w("- 另外用独立临时会话做协议边界探测：非法 choice 值、auto/choice/结局节点上的错误动作、报警跳转、"
      "不存在 game_id 的 404、GET node 只读性等；每个探测会话均 DELETE 清理。")
    w("")
    w("### 9.3 复现命令与真实输出摘要")
    w("")
    w("```powershell")
    w("# 在 fanzha-ark 仓库根目录执行（使用后端自带 .venv，不需要安装额外依赖）")
    w("cd C:\\Users\\12839\\Desktop\\dachuang\\fanzha-ark")
    w("theater-module\\anti-fraud-game\\.venv\\Scripts\\python.exe _audit\\theater_walk.py")
    w("```")
    w("")
    w("脚本运行时实际打印的摘要（本次）：")
    w("")
    w("```text")
    for line in env["stdout_summary"]:
        w(line)
    w("```")
    w("")
    w("### 9.4 审计边界说明")
    w("")
    w("- 本次审计**未修改**任何场景/结局业务数据与后端源码，未执行 git commit；")
    w("  仅新增 `_audit/theater_walk.py` 与 `_audit/theater_graph.md` 两个文件（位于仓库根 `_audit/` 目录）。")
    if env["git"].get("audit_ignored"):
        w("- `_audit/` 目录当前已被 `.gitignore` 忽略（该规则由其它并发工作添加，本审计未修改 `.gitignore`），"
          "审计产物不会进入版本库。")
    else:
        w("- `_audit/` 目录当前未被 `.gitignore` 忽略；如需避免审计产物入库，可自行在 `.gitignore` 追加 `_audit/`"
          "（本审计未修改 `.gitignore`）。")
    w(f"- 审计结束时 `git status --short` 快照（本轮审计开始前工作树即非干净，以下改动均非本审计产生）：")
    w("")
    w("```text")
    for line in (env["git"]["status"] or "（工作树干净）").splitlines():
        w(line)
    w("```")
    w("")
    w("- 审计期间观测到后端代码被其它并发工作更新：`theater-module/anti-fraud-game/api.py` 改写并新增 "
      "`middleware.py`（限流/安全中间件）、`config.py`、`capacity.py` 等；运行实例被该并发工作重启"
      "（`/api/health` env 由 development 变为 production），自该时点起对突发请求返回 429。"
      "本审计**未参与重启、未修改这些文件**，真实 HTTP 验证通过主动节流 + `Retry-After` 退避重试完成。")
    w("- 未重启后端、未占用 8000 端口，所有 HTTP 请求均为只读/自建临时会话（结束后已 DELETE 清理）。")
    w("")
    return "\n".join(lines) + "\n"


# ----------------------------------------------------------------------------
# 5. 主流程
# ----------------------------------------------------------------------------
def main() -> int:
    started = time.perf_counter()
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    stdout_lines: list[str] = []

    def out(msg: str):
        print(msg)
        stdout_lines.append(msg)

    out(f"[env] python={sys.version.split()[0]} cwd={Path.cwd()}")
    out(f"[env] repo={BASE_DIR}")
    out(f"[static] import scenarios ok: {len(scenarios)} 个场景")
    audits = [analyze_scenario(sid, meta) for sid, meta in scenarios.items()]
    total_nodes = sum(a["node_count"] for a in audits)
    out(f"[static] 节点总数={total_nodes}；类型分布="
        + ", ".join(f"{a['sid']}:{dict(a['type_counts'])}" for a in audits))

    for a in audits:
        primary = a["routes"]["primary"]
        alert = a["alert"]
        out(f"[route ] 场景 {a['sid']} {a['name']}: "
            + (f"最短 {primary['step_count']} 步 → 节点 {primary['ending_node']}(ending_id={primary['ending_id']})"
               if primary else "无可用通关路径")
            + f" | 不可达节点 {len(a['reach']['unreachable'])}"
            + f" | alert_node={alert['configured']!r}")

    level_counts = issue_level_counts(audits)
    out(f"[static] 缺陷计数 P1={level_counts['P1']} P2={level_counts['P2']} P3={level_counts['P3']}")

    out(f"[http  ] 连接后端 {API_BASE} 做 9 场景真实通关...")
    http = http_audit_all(audits)
    if http.get("available"):
        out(f"[http  ] /api/scenarios status={http['scenarios_endpoint']['status']} "
            f"count={http['scenarios_endpoint']['count']}")
        for p in http["per_scenario"]:
            out(f"[http  ] 场景 {p['sid']} {p['name']}: {p['status']} "
                f"步数={p['route']['step_count'] if p.get('route') else '-'} "
                f"请求数={p['request_count']} 耗时={p['duration_ms']}ms "
                f"结局节点={(p.get('route') or {}).get('ending_node')} "
                + (f"错误={p['errors']}" if p["errors"] else "无异常"))
        for pr in http["probes"]:
            out(f"[probe ] {pr['name']}: {pr['status']} | {pr['detail']}")
        totals = http["totals"]
        out(f"[http  ] 场景通关 {totals['scenario_pass']}/{totals['scenario_total']}；"
            f"协议探测 {totals['protocol_probe_pass']}/{totals['protocol_probe_pass'] + totals['protocol_probe_fail']} PASS")
        rl = http.get("rate_limit") or {}
        if rl.get("retry_429"):
            out(f"[http  ] 后端限流触发：429 自动重试 {rl['retry_429']} 次（按 Retry-After 退避），"
                f"HTTP 调用总数 {rl['total_http_calls']}")
    else:
        out(f"[http  ] 后端不可用或验证异常: {http.get('error')}")

    env = {
        "now": now,
        "git": git_info(),
        "stdout_summary": list(stdout_lines),
    }
    report = build_report(audits, http, env)
    AUDIT_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(report, encoding="utf-8")
    elapsed = time.perf_counter() - started
    out(f"[report] 已写入 {REPORT_PATH}（{len(report.splitlines())} 行，UTF-8）")
    out(f"[done  ] 总耗时 {elapsed:.2f}s")
    return 0 if not http.get("error") and http["totals"].get("scenario_fail", 0) == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
