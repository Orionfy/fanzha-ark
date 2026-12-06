"""《反诈方舟》四大模块端到端联调脚本（B2 验收用）

特点：
- 全部通过真实 HTTP 请求驱动，不 mock 后端；可直接指向本机或公网 HTTPS 地址；
- 每个模块都跑完「开始 → 完整流程 → 结束/清理」，而不是只测接口 200；
- 对关键结果做业务断言（结局数据、回合推进、线索命中、判分正确率等）；
- 输出 Markdown + JSON 证据文件（含真实请求/响应片段与耗时），可直接作为验收材料。

用法：
    cd theater-module/anti-fraud-game
    .venv\\Scripts\\python.exe ../../scripts/e2e_full_flow.py
    .venv\\Scripts\\python.exe ../../scripts/e2e_full_flow.py --base-url https://xxx.trycloudflare.com
    .venv\\Scripts\\python.exe ../../scripts/e2e_full_flow.py --only theater,knowledge

说明：脚本会 import 仓库内的题库/谜题数据用于「判定结果是否正确」（白盒校验），
所有被测请求本身仍是真实 HTTP，不修改任何服务端数据。
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import traceback
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx

ROOT = Path(__file__).resolve().parents[1]
APP_DIR = ROOT / "theater-module" / "anti-fraud-game"
sys.path.insert(0, str(APP_DIR))

# 白盒校验数据（只读）：标准答案、线索关键词
from knowledge.data import QUIZ_BANK  # noqa: E402
from soup.puzzles import PUZZLES  # noqa: E402

CLIENT_NAME = "验收员"
ORIGIN = "https://orionfy.github.io"


class Checker:
    """收集断言结果与真实请求/响应证据。"""

    def __init__(self) -> None:
        self.checks: list[dict[str, Any]] = []

    def record(
        self,
        module: str,
        name: str,
        ok: bool,
        detail: str = "",
        request: str = "",
        response: Any = None,
        duration_ms: float | None = None,
    ) -> bool:
        item = {
            "module": module,
            "name": name,
            "ok": bool(ok),
            "detail": detail,
            "request": request,
            "response": _truncate(response),
            "duration_ms": round(duration_ms, 1) if duration_ms is not None else None,
        }
        self.checks.append(item)
        flag = "PASS" if ok else "FAIL"
        print(f"  [{flag}] {module} :: {name}" + (f" —— {detail}" if detail and not ok else ""))
        return ok

    def summary(self) -> dict[str, dict[str, int]]:
        result: dict[str, dict[str, int]] = {}
        for check in self.checks:
            stats = result.setdefault(check["module"], {"total": 0, "passed": 0})
            stats["total"] += 1
            stats["passed"] += 1 if check["ok"] else 0
        return result


def _truncate(value: Any, limit: int = 1600) -> Any:
    """截断过大的响应，保留结构证据。"""
    try:
        text = json.dumps(value, ensure_ascii=False, default=str)
    except (TypeError, ValueError):
        text = repr(value)
    return text if len(text) <= limit else text[:limit] + f"...[truncated {len(text) - limit} chars]"


class Api:
    """带 429 重试的最小 HTTP 客户端（真实网络请求）。"""

    def __init__(self, base_url: str, timeout: float = 30.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.client = httpx.Client(base_url=self.base_url, timeout=timeout, headers={"Origin": ORIGIN})
        self.rate_limited = 0

    def close(self) -> None:
        self.client.close()

    def request(self, method: str, path: str, *, expect: int | None = None, **kwargs: Any) -> httpx.Response:
        last: httpx.Response | None = None
        for attempt in range(6):
            resp = self.client.request(method, path, **kwargs)
            last = resp
            if resp.status_code != 429:
                break
            self.rate_limited += 1
            retry_after = resp.headers.get("Retry-After", "2")
            try:
                delay = min(10.0, max(0.5, float(retry_after)))
            except ValueError:
                delay = 2.0
            time.sleep(delay)
        assert last is not None
        if expect is not None and last.status_code != expect:
            raise AssertionError(
                f"{method} {path} 期望 HTTP {expect}，实际 {last.status_code}：{last.text[:300]}"
            )
        return last

    def get(self, path: str, **kwargs: Any) -> httpx.Response:
        return self.request("GET", path, **kwargs)

    def post(self, path: str, **kwargs: Any) -> httpx.Response:
        return self.request("POST", path, **kwargs)

    def delete(self, path: str, **kwargs: Any) -> httpx.Response:
        return self.request("DELETE", path, **kwargs)


def _timed(fn, *args: Any, **kwargs: Any) -> tuple[Any, float]:
    started = time.perf_counter()
    result = fn(*args, **kwargs)
    return result, (time.perf_counter() - started) * 1000


def _req_label(method: str, path: str, body: Any = None) -> str:
    label = f"{method} {path}"
    if body is not None:
        label += " body=" + json.dumps(body, ensure_ascii=False)
    return label


# ---------------------------------------------------------------------------
# 模块 1：闯关剧场
# ---------------------------------------------------------------------------
def run_theater(api: Api, ck: Checker) -> None:
    module = "闯关剧场"
    print(f"\n===== 模块 1/4：{module} =====")

    resp, ms = _timed(api.get, "/api/scenarios", expect=200)
    data = resp.json()
    scenarios = data.get("scenarios", [])
    ok = ck.record(module, "场景列表加载", len(scenarios) == 9, f"期望 9 个场景，实际 {len(scenarios)}",
                   "GET /api/scenarios", data, ms)
    required_fields = {"id", "name", "description", "icon", "theme", "tags", "difficulty"}
    field_ok = all(required_fields.issubset(set(s)) for s in scenarios)
    ck.record(module, "场景列表字段完整", field_ok, "缺少必要字段" if not field_ok else "",
              "GET /api/scenarios", scenarios[:1])

    if not ok:
        return

    for scenario in scenarios:
        sid = scenario["id"]
        name = scenario["name"]
        start_body = {"name": CLIENT_NAME, "gender": "1", "identity": "2", "scenario_id": sid}
        resp, ms = _timed(api.post, "/api/game/start", json=start_body, expect=200)
        node = resp.json()
        game_id = node["game_id"]
        path_nodes: list[str] = [node["node_id"]]
        step = 0
        error = ""
        try:
            while not node.get("is_ending") and step < 120:
                step += 1
                if node.get("type") == "auto":
                    node = api.post(f"/api/game/{game_id}/advance", expect=200).json()
                elif node.get("type") == "choice":
                    choice_id = node["choices"][0]["id"]
                    node = api.post(
                        f"/api/game/{game_id}/choice", json={"choice": choice_id}, expect=200
                    ).json()
                    path_nodes.append(f"choice:{choice_id}")
                else:
                    error = f"未知节点类型：{node.get('type')}"
                    break
                path_nodes.append(node["node_id"])
        except AssertionError as exc:
            error = str(exc)

        ended = bool(node.get("is_ending")) and not error
        ending = node.get("ending") or {}
        ending_ok = ended and isinstance(ending, dict) and bool(ending.get("title") or ending.get("name"))
        ck.record(
            module,
            f"场景 {sid}「{name}」完整通关",
            ending_ok,
            error or f"步数={step}，结局={node.get('node_id')}，结局标题={ending.get('title') or ending.get('name')}",
            _req_label("POST", "/api/game/start", start_body) + f" → 推进至节点 {node.get('node_id')}",
            {"game_id": game_id, "steps": step, "path_sample": path_nodes[:12], "ending": ending},
            ms,
        )
        api.delete(f"/api/game/{game_id}")
        # 验证结束后清理生效
        after = api.get(f"/api/game/{game_id}/node")
        ck.record(module, f"场景 {sid} 结束后会话已清理", after.status_code == 404,
                  f"实际 {after.status_code}", f"GET /api/game/{game_id}/node", after.text[:200])

    # 非法/重复操作
    game = api.post("/api/game/start", json={
        "name": CLIENT_NAME, "gender": "1", "identity": "2", "scenario_id": "3"
    }, expect=200).json()
    gid = game["game_id"]
    api.post(f"/api/game/{gid}/advance", expect=200)
    api.post(f"/api/game/{gid}/advance", expect=200)
    adv = api.post(f"/api/game/{gid}/advance")
    ck.record(module, "非法推进（choice 节点上 advance）返回 4xx", 400 <= adv.status_code < 500,
              f"实际 {adv.status_code}", _req_label("POST", f"/api/game/{gid}/advance"), adv.text[:200])
    bad_choice = api.post(f"/api/game/{gid}/choice", json={"choice": "99"})
    ck.record(module, "非法选项返回 4xx", 400 <= bad_choice.status_code < 500,
              f"实际 {bad_choice.status_code}", _req_label("POST", f"/api/game/{gid}/choice", {"choice": "99"}),
              bad_choice.text[:200])
    api.delete(f"/api/game/{gid}")
    missing = api.get("/api/game/00000000-0000-0000-0000-000000000000/node")
    ck.record(module, "不存在的游戏返回 404", missing.status_code == 404, f"实际 {missing.status_code}",
              "GET /api/game/<不存在>/node", missing.text[:200])

    # 报警分支（AI 换脸场景：0 → 0-1 → 1 → 1-1 允许报警）
    game = api.post("/api/game/start", json={
        "name": CLIENT_NAME, "gender": "2", "identity": "1", "scenario_id": "8"
    }, expect=200).json()
    gid = game["game_id"]
    api.post(f"/api/game/{gid}/advance", expect=200)
    api.post(f"/api/game/{gid}/choice", json={"choice": "1"}, expect=200)
    api.post(f"/api/game/{gid}/advance", expect=200)
    alert = api.post(f"/api/game/{gid}/choice", json={"choice": "报警"})
    alert_ok = alert.status_code == 200 and alert.json().get("node_id") == "police_alert"
    ck.record(module, "报警分支跳转正确", alert_ok, f"实际 {alert.status_code} node={alert.json().get('node_id') if alert.status_code == 200 else ''}",
              _req_label("POST", f"/api/game/{gid}/choice", {"choice": "报警"}), alert.text[:400])
    api.delete(f"/api/game/{gid}")


# ---------------------------------------------------------------------------
# 模块 2：话术实战营
# ---------------------------------------------------------------------------
def run_battle(api: Api, ck: Checker) -> None:
    module = "话术实战营"
    print(f"\n===== 模块 2/4：{module} =====")

    resp, ms = _timed(api.get, "/api/battle/scenarios", expect=200)
    scenarios = resp.json().get("scenarios", [])
    ok = ck.record(module, "剧本列表加载", len(scenarios) == 5, f"期望 5 个剧本，实际 {len(scenarios)}",
                   "GET /api/battle/scenarios", resp.json(), ms)
    if not ok:
        return
    fields = {"id", "name", "description", "difficulty", "rounds", "fraud_type", "tips"}
    ck.record(module, "剧本列表字段完整", all(fields.issubset(set(s)) for s in scenarios),
              "缺少必要字段", "GET /api/battle/scenarios", scenarios[:1])

    # 每个剧本：完整打满 7 轮（用中性闲聊保持骗子心态不崩，走完正常回合推进）后获胜
    for scenario in scenarios:
        sid = scenario["id"]
        start_body = {"scenario_id": sid, "player_name": CLIENT_NAME}
        state = api.post("/api/battle/start", json=start_body, expect=200).json()
        battle_id = state["battle_id"]
        rounds_seen = [state["round_no"]]
        reply_count = 0
        flow_error = ""
        try:
            while not state["is_over"] and reply_count < 10:
                reply_count += 1
                resp = api.post(f"/api/battle/{battle_id}/reply", json={"text": "哈哈，你说什么"}, expect=200)
                state = resp.json()
                rounds_seen.append(state["round_no"])
                if state["feedback"] is None:
                    flow_error = "feedback 缺失"
                    break
            flow_ok = (
                state["is_over"] and state.get("result")
                and state["result"].get("type") in ("win_expose", "win_alarm", "lose_scammed")
                and state["result"].get("rating") in ("S", "A", "B", "C")
                and state["result"].get("summary")
                and state["result"].get("lessons")
            )
            ck.record(
                module, f"剧本 {sid}「{scenario['name']}」完整对战",
                bool(flow_ok) and not flow_error,
                flow_error or f"回合={rounds_seen}，回复数={reply_count}，结果={state.get('result', {}).get('type')}，评级={state.get('result', {}).get('rating')}",
                _req_label("POST", "/api/battle/start", start_body) + f" + {reply_count} 次 reply",
                {"battle_id": battle_id, "rounds_seen": rounds_seen, "result": state.get("result")},
            )
        except AssertionError as exc:
            ck.record(module, f"剧本 {sid} 完整对战", False, str(exc), "", None)
        finally:
            api.delete(f"/api/battle/{battle_id}")
        after = api.post(f"/api/battle/{battle_id}/reply", json={"text": "还在吗"})
        ck.record(module, f"剧本 {sid} 结束后会话已清理", after.status_code == 404,
                  f"实际 {after.status_code}", f"POST /api/battle/{battle_id}/reply", after.text[:200])

    # 报警制胜分支
    state = api.post("/api/battle/start", json={"scenario_id": "4", "player_name": CLIENT_NAME}, expect=200).json()
    bid = state["battle_id"]
    state = api.post(f"/api/battle/{bid}/reply", json={"text": "你少来这套，我马上打110报警核实"}, expect=200).json()
    alert_ok = state["is_over"] and state["result"]["type"] == "win_alarm"
    ck.record(module, "报警制胜分支（win_alarm）", alert_ok,
              f"result={state.get('result', {}).get('type')}", "POST /api/battle/start + reply「…打110报警核实」",
              {"result": state.get("result")})
    api.delete(f"/api/battle/{bid}")

    # 敏感信息泄露检测
    state = api.post("/api/battle/start", json={"scenario_id": "2", "player_name": CLIENT_NAME}, expect=200).json()
    bid = state["battle_id"]
    state = api.post(f"/api/battle/{bid}/reply",
                     json={"text": "好的，我的银行卡号6222021234567890123，验证码是123456"}, expect=200).json()
    scanner = [s["keyword"] for s in state.get("feedback", {}).get("scanner", [])] if state.get("feedback") else []
    feedback = state.get("feedback") or {}
    leak_ok = ("敏感信息泄露" in scanner) and feedback.get("intent") == "comply" and feedback.get("hp_delta", 0) <= -30
    ck.record(module, "敏感信息泄露检测（扣血 + 高危信号）", leak_ok,
              f"intent={feedback.get('intent')} hp_delta={feedback.get('hp_delta')} scanner={scanner}",
              "reply「…银行卡号…验证码…」", {"feedback": feedback})
    api.delete(f"/api/battle/{bid}")

    # 主动中止
    state = api.post("/api/battle/start", json={"scenario_id": "1", "player_name": CLIENT_NAME}, expect=200).json()
    bid = state["battle_id"]
    aborted = api.post(f"/api/battle/{bid}/abort", expect=200).json()
    abort_ok = aborted["is_over"] and aborted["result"]["type"] == "give_up"
    ck.record(module, "主动中止对战（give_up）", abort_ok, f"result={aborted.get('result', {}).get('type')}",
              f"POST /api/battle/{bid}/abort", {"result": aborted.get("result")})

    # 非法输入
    bad = api.post("/api/battle/start", json={"scenario_id": "999", "player_name": CLIENT_NAME})
    ck.record(module, "非法剧本 id 返回 400", bad.status_code == 400, f"实际 {bad.status_code}", "", bad.text[:200])
    state = api.post("/api/battle/start", json={"scenario_id": "1", "player_name": CLIENT_NAME}, expect=200).json()
    bid = state["battle_id"]
    empty = api.post(f"/api/battle/{bid}/reply", json={"text": ""})
    ck.record(module, "空回复返回 422", empty.status_code == 422, f"实际 {empty.status_code}", "", empty.text[:200])
    too_long = api.post(f"/api/battle/{bid}/reply", json={"text": "啊" * 501})
    too_long_ok = (
        too_long.status_code == 422
        and "啊" * 501 not in too_long.text
        and '"input"' not in too_long.text
    )
    ck.record(module, "超长回复返回 422 且不回显输入", too_long_ok,
              f"实际 {too_long.status_code}, 响应长度={len(too_long.content)}", "", too_long.text[:200])
    missing = api.post("/api/battle/00000000-0000-0000-0000-000000000000/reply", json={"text": "在吗"})
    ck.record(module, "不存在的对战返回 404", missing.status_code == 404, f"实际 {missing.status_code}", "",
              missing.text[:200])
    api.delete(f"/api/battle/{bid}")


# ---------------------------------------------------------------------------
# 模块 3：反诈海龟汤
# ---------------------------------------------------------------------------
def run_soup(api: Api, ck: Checker) -> None:
    module = "反诈海龟汤"
    print(f"\n===== 模块 3/4：{module} =====")

    resp, ms = _timed(api.get, "/api/soup/puzzles", expect=200)
    puzzles = resp.json().get("puzzles", [])
    ok = ck.record(module, "谜题列表加载", len(puzzles) == 6, f"期望 6 个谜题，实际 {len(puzzles)}",
                   "GET /api/soup/puzzles", resp.json(), ms)
    if not ok:
        return
    fields = {"id", "name", "description", "difficulty", "total_clues", "tips"}
    ck.record(module, "谜题列表字段完整", all(fields.issubset(set(p)) for p in puzzles),
              "缺少必要字段", "GET /api/soup/puzzles", puzzles[:1])

    puzzle_id = "1"
    puzzle = PUZZLES[puzzle_id]
    state = api.post("/api/soup/start", json={"puzzle_id": puzzle_id}, expect=200).json()
    session_id = state["session_id"]
    start_ok = (
        state["revealed_count"] == 0
        and state["total_clues"] == len(puzzle["clues"])
        and len(state["soup_surface"]) > 0
        and state["is_over"] is False
    )
    ck.record(module, "开始谜题（汤面/线索进度初始化）", start_ok,
              f"total_clues={state.get('total_clues')} surface_lines={len(state.get('soup_surface', []))}",
              _req_label("POST", "/api/soup/start", {"puzzle_id": puzzle_id}), state)

    # 用谜题真实线索关键词构造问题，命中 → 是/否；无关问题 → irrelevant；重复 → repeat
    asked: list[dict[str, Any]] = []
    for clue in puzzle["clues"][:4]:
        keyword = clue["keywords"][0] if clue["keywords"] else clue["id"]
        question = f"是不是和「{keyword}」有关？"
        result = api.post(f"/api/soup/{session_id}/ask", json={"text": question}, expect=200).json()
        asked.append({"question": question, "answer": result["answer"], "clue": result.get("clue"),
                      "revealed_count": result["revealed_count"]})
    hit_ok = all(item["answer"] in ("yes", "no") and item["clue"] is not None for item in asked)
    unique_clues = {item["clue"]["id"] for item in asked if item["clue"]}
    ck.record(module, "自由提问命中线索（是/否回答 + 线索点亮）", hit_ok,
              f"问题={[a['question'] for a in asked]}，命中线索={sorted(unique_clues)}",
              "POST /api/soup/<id>/ask ×4", asked)

    irrelevant = api.post(f"/api/soup/{session_id}/ask", json={"text": "今天天气怎么样"}, expect=200).json()
    ck.record(module, "无关问题返回 irrelevant", irrelevant["answer"] == "irrelevant",
              f"answer={irrelevant['answer']}", "ask「今天天气怎么样」", irrelevant)

    repeat = api.post(f"/api/soup/{session_id}/ask", json={"text": asked[0]["question"]}, expect=200).json()
    ck.record(module, "重复提问返回 repeat", repeat["answer"] == "repeat",
              f"answer={repeat['answer']}", f"重复 ask「{asked[0]['question']}」", repeat)

    hints = []
    for i in range(3):
        hints.append(api.post(f"/api/soup/{session_id}/hint", expect=200).json())
    hint_ok = all(h["hint"] for h in hints) and [h["hints_used"] for h in hints] == [1, 2, 3]
    ck.record(module, "提示功能（3 条，计数递增）", hint_ok,
              f"remaining={[h['remaining'] for h in hints]}", "POST /api/soup/<id>/hint ×3", hints)
    exhausted = api.post(f"/api/soup/{session_id}/hint", expect=200).json()
    ck.record(module, "提示用尽后不报错且提示剩余", exhausted["exhausted"] is True,
              f"exhausted={exhausted.get('exhausted')}", "第 4 次 hint", exhausted)

    reveal = api.post(f"/api/soup/{session_id}/reveal", expect=200).json()
    result = reveal.get("result") or {}
    reveal_ok = (
        reveal["is_over"] is True
        and result.get("rating") in ("S", "A", "B", "C", "D")
        and isinstance(result.get("score"), int)
        and len(result.get("soup_bottom", [])) > 0
        and len(result.get("lessons", [])) == 3
        and isinstance(result.get("missed_clues"), list)
    )
    ck.record(module, "揭晓汤底 + 最终评级", reveal_ok,
              f"rating={result.get('rating')}({result.get('rating_label')}) score={result.get('score')} "
              f"revealed={result.get('revealed_count')}/{result.get('total_clues')}",
              f"POST /api/soup/{session_id}/reveal", reveal)

    after_reveal = api.post(f"/api/soup/{session_id}/ask", json={"text": "还能问吗"})
    ck.record(module, "揭晓后提问被拒绝（400）", after_reveal.status_code == 400,
              f"实际 {after_reveal.status_code}", "reveal 后 ask", after_reveal.text[:200])
    deleted = api.delete(f"/api/soup/{session_id}")
    ck.record(module, "退出解谜清理会话", deleted.status_code == 200, f"实际 {deleted.status_code}",
              f"DELETE /api/soup/{session_id}", deleted.text[:200])
    gone = api.post(f"/api/soup/{session_id}/hint")
    ck.record(module, "清理后会话返回 404", gone.status_code == 404, f"实际 {gone.status_code}",
              "清理后 hint", gone.text[:200])

    bad = api.post("/api/soup/start", json={"puzzle_id": "999"})
    ck.record(module, "非法谜题 id 返回 400", bad.status_code == 400, f"实际 {bad.status_code}", "", bad.text[:200])
    empty = api.post("/api/soup/start", json={"puzzle_id": "2"}, expect=200).json()
    sid = empty["session_id"]
    empty_ask = api.post(f"/api/soup/{sid}/ask", json={"text": ""})
    ck.record(module, "空提问返回 422", empty_ask.status_code == 422, f"实际 {empty_ask.status_code}", "",
              empty_ask.text[:200])
    api.delete(f"/api/soup/{sid}")


# ---------------------------------------------------------------------------
# 模块 4：反诈知识库
# ---------------------------------------------------------------------------
def run_knowledge(api: Api, ck: Checker) -> None:
    module = "反诈知识库"
    print(f"\n===== 模块 4/4：{module} =====")

    resp, ms = _timed(api.get, "/api/knowledge/topics", expect=200)
    topics = resp.json().get("topics", [])
    ok = ck.record(module, "知识库列表加载", len(topics) == 10, f"期望 10 个主题，实际 {len(topics)}",
                   "GET /api/knowledge/topics", resp.json(), ms)
    if not ok:
        return
    fields = {"id", "name", "icon", "tagline", "summary", "difficulty", "quiz_count"}
    ck.record(module, "主题卡片字段完整（含前端搜索用 summary）", all(fields.issubset(set(t)) for t in topics),
              "缺少必要字段", "GET /api/knowledge/topics", topics[:1])

    # 列表自带 name/tagline 字段，前端搜索/分类筛选基于该列表在客户端完成（浏览器端另行验证）
    detail = api.get("/api/knowledge/topics/brushing_rebate", expect=200).json()
    detail_ok = all(detail.get(k) for k in ("summary", "tactics", "scripts", "signals", "rules", "case_study"))
    ck.record(module, "诈骗类型详情完整", detail_ok,
              f"tactics={len(detail.get('tactics', []))} signals={len(detail.get('signals', []))}",
              "GET /api/knowledge/topics/brushing_rebate", detail)
    missing = api.get("/api/knowledge/topics/not-exist")
    ck.record(module, "不存在的主题返回 404", missing.status_code == 404, f"实际 {missing.status_code}", "",
              missing.text[:200])

    quiz = api.get("/api/knowledge/quiz?count=5", expect=200).json().get("questions", [])
    quiz_fields_ok = all(
        set(q) == {"qid", "topic_id", "question", "options"} and len(q["options"]) == 4 for q in quiz
    )
    leak = any(("correct_index" in q or "explanation" in q) for q in quiz)
    ck.record(module, "抽题 5 道且不泄露答案", len(quiz) == 5 and quiz_fields_ok and not leak,
              f"题目数={len(quiz)} 字段合法={quiz_fields_ok} 泄露答案={leak}", "GET /api/knowledge/quiz?count=5",
              {"questions": quiz})
    quiz10 = api.get("/api/knowledge/quiz?count=10", expect=200).json().get("questions", [])
    ck.record(module, "抽题 10 道不重复", len(quiz10) == 10 and len({q["qid"] for q in quiz10}) == 10,
              f"题目数={len(quiz10)} 去重后={len({q['qid'] for q in quiz10})}", "GET /api/knowledge/quiz?count=10",
              {"count": len(quiz10)})
    topic_quiz = api.get("/api/knowledge/quiz?count=10&topic_id=brushing_rebate", expect=200).json().get("questions", [])
    topic_quiz_ok = len(topic_quiz) >= 2 and all(q["topic_id"] == "brushing_rebate" for q in topic_quiz)
    ck.record(module, "按主题抽题", topic_quiz_ok, f"题目数={len(topic_quiz)}", "GET /api/knowledge/quiz?count=10&topic_id=brushing_rebate",
              {"count": len(topic_quiz)})

    bank = {q["qid"]: q for q in QUIZ_BANK}

    def submit(answers: list[dict[str, Any]]) -> httpx.Response:
        return api.post("/api/knowledge/quiz/submit", json={"answers": answers}, expect=200)

    # 全对
    all_right = [{"qid": q["qid"], "choice": bank[q["qid"]]["correct_index"]} for q in quiz]
    graded = submit(all_right).json()
    graded_ok = (
        graded["accuracy"] == 100 and graded["correct_count"] == len(quiz)
        and graded["rating"] == "反诈专家" and len(graded["review"]) == len(quiz)
        and all(item["correct"] for item in graded["review"])
        and all(item["explanation"] for item in graded["review"])
    )
    ck.record(module, "答案提交与判分（全对 100 分）", graded_ok,
              f"accuracy={graded.get('accuracy')} rating={graded.get('rating')}",
              _req_label("POST", "/api/knowledge/quiz/submit", {"answers": "全部正确答案"}), graded)

    # 全错
    all_wrong = [{"qid": q["qid"], "choice": (bank[q["qid"]]["correct_index"] + 1) % 4} for q in quiz]
    graded_wrong = submit(all_wrong).json()
    wrong_ok = graded_wrong["accuracy"] == 0 and graded_wrong["rating"] == "防诈新兵"
    ck.record(module, "答案提交与判分（全错 0 分）", wrong_ok,
              f"accuracy={graded_wrong.get('accuracy')} rating={graded_wrong.get('rating')}",
              "POST /api/knowledge/quiz/submit（全部错误答案）", graded_wrong)

    # 混合 + 未作答
    mixed_answers = [
        {"qid": quiz[0]["qid"], "choice": bank[quiz[0]["qid"]]["correct_index"]},
        {"qid": quiz[1]["qid"], "choice": (bank[quiz[1]["qid"]]["correct_index"] + 2) % 4},
        {"qid": quiz[2]["qid"], "choice": None},
        {"qid": quiz[3]["qid"], "choice": bank[quiz[3]["qid"]]["correct_index"]},
        {"qid": quiz[4]["qid"], "choice": bank[quiz[4]["qid"]]["correct_index"]},
    ]
    graded_mixed = submit(mixed_answers).json()
    expected_accuracy = round(3 / 5 * 100)
    mixed_ok = (
        graded_mixed["correct_count"] == 3 and graded_mixed["accuracy"] == expected_accuracy
        and sum(1 for item in graded_mixed["review"] if item["your_choice"] is None) == 1
    )
    ck.record(module, "混合作答与未作答判分", mixed_ok,
              f"correct={graded_mixed.get('correct_count')} accuracy={graded_mixed.get('accuracy')}",
              "POST /api/knowledge/quiz/submit（3 对 1 错 1 未答）", graded_mixed)

    unknown_q = api.post("/api/knowledge/quiz/submit", json={"answers": [{"qid": "not-exist", "choice": 0}]})
    ck.record(module, "未知题目提交返回 400", unknown_q.status_code == 400, f"实际 {unknown_q.status_code}", "",
              unknown_q.text[:200])
    bad_count = api.get("/api/knowledge/quiz?count=21")
    ck.record(module, "非法题量返回 422", bad_count.status_code == 422, f"实际 {bad_count.status_code}",
              "GET /api/knowledge/quiz?count=21", bad_count.text[:200])
    huge_answers = [{"qid": "q-not-exist", "choice": 0} for _ in range(100)]
    huge = api.post("/api/knowledge/quiz/submit", json={"answers": huge_answers})
    ck.record(module, "超长答题列表被限制（422）", huge.status_code == 422, f"实际 {huge.status_code}",
              "POST /api/knowledge/quiz/submit（100 条答案）", huge.text[:200])


# ---------------------------------------------------------------------------
# 跨模块：健康检查 / CORS / 统一错误
# ---------------------------------------------------------------------------
def run_cross_cutting(api: Api, ck: Checker) -> None:
    module = "通用/部署"
    print(f"\n===== 跨模块：健康检查 / CORS / 错误处理 =====")

    resp, ms = _timed(api.get, "/api/health", expect=200)
    health = resp.json()
    health_ok = health.get("status") == "ok" and health.get("service") == "fanzha-ark-api"
    ck.record(module, "健康检查 /api/health", health_ok, json.dumps(health, ensure_ascii=False),
              "GET /api/health", health, ms)

    preflight = api.client.options(
        "/api/battle/scenarios",
        headers={
            "Origin": ORIGIN,
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "content-type",
        },
    )
    acao = preflight.headers.get("access-control-allow-origin", "")
    ck.record(module, "CORS 预检放行 GitHub Pages 来源（HTTPS）",
              preflight.status_code in (200, 204) and acao in (ORIGIN, "*"),
              f"status={preflight.status_code} ACAO={acao}", "OPTIONS /api/battle/scenarios", dict(preflight.headers))

    blocked = api.client.get("/api/scenarios", headers={"Origin": "https://evil.example.com"})
    ck.record(module, "CORS 拒绝未知来源",
              blocked.headers.get("access-control-allow-origin") is None,
              f"ACAO={blocked.headers.get('access-control-allow-origin')}", "GET /api/scenarios (Origin: https://evil.example.com)",
              dict(blocked.headers))

    unknown = api.get("/api/not-exists")
    ck.record(module, "未知路由返回 404 且为 JSON", unknown.status_code == 404 and "detail" in unknown.text,
              f"实际 {unknown.status_code}", "GET /api/not-exists", unknown.text[:200])

    bad_json = api.post("/api/game/start", content=b"{not-json", headers={"Content-Type": "application/json"})
    ck.record(module, "非法 JSON 请求体返回 4xx 而非崩溃", 400 <= bad_json.status_code < 500,
              f"实际 {bad_json.status_code}", "POST /api/game/start body={not-json", bad_json.text[:200])

    # 孤立代理项（\ud800）：JSON 合法但 UTF-8 不可编码，必须 422 而不是 500
    surrogate = api.post(
        "/api/game/start",
        content=b'{"name":"\\ud800","gender":"1","identity":"2","scenario_id":"1"}',
        headers={"Content-Type": "application/json"},
    )
    ck.record(module, "非法 Unicode 代理项返回 422 而非 500", surrogate.status_code == 422,
              f"实际 {surrogate.status_code}", "POST /api/game/start body 含 \\ud800", surrogate.text[:200])

    oversized = api.post("/api/battle/start", content=b"x" * (70 * 1024), headers={"Content-Type": "application/json"})
    ck.record(module, "超大请求体返回 413", oversized.status_code == 413,
              f"实际 {oversized.status_code}", "POST /api/battle/start body=70KB", oversized.text[:200])

    req_id = resp.headers.get("x-request-id", "")
    ck.record(module, "响应带 X-Request-ID 便于排障", bool(req_id), f"X-Request-ID={req_id}",
              "GET /api/health", {"x-request-id": req_id})


MODULES = {
    "theater": run_theater,
    "battle": run_battle,
    "soup": run_soup,
    "knowledge": run_knowledge,
    "cross": run_cross_cutting,
}

MODULE_LABELS = {
    "theater": "闯关剧场",
    "battle": "话术实战营",
    "soup": "反诈海龟汤",
    "knowledge": "反诈知识库",
    "cross": "通用/部署",
}


def write_reports(ck: Checker, base_url: str, output_md: Path, output_json: Path, elapsed_s: float) -> None:
    summary = ck.summary()
    total = len(ck.checks)
    passed = sum(1 for c in ck.checks if c["ok"])
    stamp = datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")

    output_md.parent.mkdir(parents=True, exist_ok=True)
    lines: list[str] = []
    lines.append("# 四大模块端到端联调记录（B2）")
    lines.append("")
    lines.append(f"- 执行时间：{stamp}")
    lines.append(f"- 目标后端：{base_url}")
    lines.append(f"- 检查项：{total} 项，通过 {passed} 项，失败 {total - passed} 项")
    lines.append(f"- 总耗时：{elapsed_s:.1f} 秒")
    lines.append("")
    lines.append("## 结果汇总")
    lines.append("")
    lines.append("| 模块 | 检查项 | 通过 | 失败 | 结果 |")
    lines.append("| --- | --- | --- | --- | --- |")
    for module, stats in summary.items():
        failed = stats["total"] - stats["passed"]
        lines.append(f"| {module} | {stats['total']} | {stats['passed']} | {failed} | "
                     f"{'通过' if failed == 0 else '未通过'} |")
    lines.append("")
    for module in summary:
        lines.append(f"## {module}")
        lines.append("")
        lines.append("| 检查项 | 结果 | 实际结果/证据 |")
        lines.append("| --- | --- | --- |")
        for check in ck.checks:
            if check["module"] != module:
                continue
            detail = (check["detail"] or "").replace("|", "\\|").replace("\n", " ")
            lines.append(f"| {check['name']} | {'✅ 通过' if check['ok'] else '❌ 失败'} | {detail[:400]} |")
        lines.append("")
        lines.append("### 关键请求/响应证据")
        lines.append("")
        lines.append("```text")
        for check in ck.checks:
            if check["module"] != module:
                continue
            lines.append(f"[{'PASS' if check['ok'] else 'FAIL'}] {check['name']}")
            if check["request"]:
                lines.append(f"  请求: {check['request']}")
            if check["duration_ms"] is not None:
                lines.append(f"  耗时: {check['duration_ms']} ms")
            lines.append(f"  响应: {check['response']}")
        lines.append("```")
        lines.append("")
    output_md.write_text("\n".join(lines), encoding="utf-8")

    output_json.write_text(
        json.dumps(
            {
                "generated_at": stamp,
                "base_url": base_url,
                "total": total,
                "passed": passed,
                "elapsed_seconds": round(elapsed_s, 2),
                "summary": summary,
                "checks": ck.checks,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="反诈方舟四大模块端到端联调")
    parser.add_argument("--base-url", default="http://127.0.0.1:8000", help="后端地址（本机或公网 HTTPS）")
    parser.add_argument("--only", default="", help="只跑部分模块：theater,battle,soup,knowledge,cross")
    parser.add_argument("--output", default="", help="Markdown 报告路径")
    parser.add_argument("--output-json", default="", help="JSON 证据路径")
    args = parser.parse_args()

    base_url = args.base_url.rstrip("/")
    runtime_dir = ROOT / "runtime"
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    output_md = Path(args.output) if args.output else runtime_dir / f"e2e_{stamp}.md"
    output_json = Path(args.output_json) if args.output_json else runtime_dir / f"e2e_{stamp}.json"

    selected = [name.strip() for name in args.only.split(",") if name.strip()] or list(MODULES)
    unknown = [name for name in selected if name not in MODULES]
    if unknown:
        print(f"未知模块：{unknown}，可选：{list(MODULES)}", file=sys.stderr)
        return 2

    print(f"目标后端：{base_url}")
    api = Api(base_url)
    ck = Checker()
    started = time.perf_counter()
    try:
        health = api.get("/api/health")
        if health.status_code != 200:
            print(f"后端健康检查失败（HTTP {health.status_code}），终止：{health.text[:300]}", file=sys.stderr)
            return 3
        print(f"后端在线：{health.json()}")
        for name in selected:
            try:
                MODULES[name](api, ck)
            except Exception:  # noqa: BLE001 - 一个模块崩溃不影响其它模块继续取证
                ck.record(MODULE_LABELS.get(name, name), "模块执行异常", False, traceback.format_exc(limit=3))
    finally:
        elapsed_s = time.perf_counter() - started
        api.close()

    write_reports(ck, base_url, output_md, output_json, elapsed_s)

    summary = ck.summary()
    total = len(ck.checks)
    passed = sum(1 for c in ck.checks if c["ok"])
    failed = [c for c in ck.checks if not c["ok"]]
    print(f"\n========== 联调结果：{passed}/{total} 通过，{len(failed)} 失败 ==========")
    for module, stats in summary.items():
        print(f"  {module}: {stats['passed']}/{stats['total']}")
    if failed:
        print("\n失败项：")
        for item in failed:
            print(f"  - [{item['module']}] {item['name']}: {item['detail']}")
    print(f"\nMarkdown 报告：{output_md}")
    print(f"JSON 证据：{output_json}")
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
