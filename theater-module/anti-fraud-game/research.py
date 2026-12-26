"""Consent-gated, minimal research storage. No dialogue or personal details."""
import asyncio
import csv
import io
import hashlib
import logging
import os
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal, Optional
from uuid import UUID, uuid4

from fastapi import APIRouter, Header, HTTPException, Response
from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt, UUID4, model_validator

router = APIRouter(prefix="/api/research", tags=["匿名学习数据"])
VERSION = "midterm-v1"
MODULES = ("theater", "battle", "soup", "knowledge", "assessment")
logger = logging.getLogger(__name__)
NOTICE = "用于反诈教育平台可用性和学习过程研究。仅记录随机标识、同意状态、模块、事件、时间及适用的答题得分，不记录姓名、学号、联系方式或自由对话。拒绝不影响学习。可随时撤回并删除服务器中的相关记录。已导出并汇总的结果不能保证追回。"


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def dataset():
    # Formal collection requires explicit deployment configuration.
    return "formal" if os.getenv("ARK_RESEARCH_MODE") == "formal" else "development"


@contextmanager
def db(timeout=5):
    path = Path(os.getenv("ARK_RESEARCH_DB", str(Path.home() / ".local" / "share" / "fanzha-ark" / (dataset() + ".sqlite3"))))
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    con = sqlite3.connect(path, timeout=timeout)
    os.chmod(path, 0o600)
    con.row_factory = sqlite3.Row
    try:
        con.execute("PRAGMA foreign_keys=ON")
        con.executescript("""
        CREATE TABLE IF NOT EXISTS participants (
            id TEXT PRIMARY KEY, export_id TEXT UNIQUE NOT NULL,
            consent INTEGER NOT NULL DEFAULT 0, version TEXT, consent_dataset TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS server_runs (
            module TEXT NOT NULL, source_key TEXT NOT NULL,
            participant_id TEXT NOT NULL REFERENCES participants(id) ON DELETE CASCADE,
            run_id TEXT NOT NULL UNIQUE, dataset TEXT NOT NULL,
            PRIMARY KEY(module,source_key,dataset)
        );
        CREATE TABLE IF NOT EXISTS events (
            participant_id TEXT NOT NULL REFERENCES participants(id) ON DELETE CASCADE,
            event_id TEXT NOT NULL, run_id TEXT NOT NULL,
            module TEXT NOT NULL, event_type TEXT NOT NULL,
            occurred_at TEXT NOT NULL, dataset TEXT NOT NULL,
            correct INTEGER, total INTEGER, score REAL,
            PRIMARY KEY(participant_id,event_id),
            UNIQUE(participant_id,dataset,module,run_id,event_type)
        );
        """)
        with con:
            yield con
    finally:
        con.close()


def participant_id(value):
    try:
        parsed = UUID(value)
        if parsed.version != 4 or str(parsed) != value:
            raise ValueError()
        return value
    except (ValueError, TypeError, AttributeError):
        raise HTTPException(400, "需要随机 UUID v4 标识")


class Consent(BaseModel):
    model_config = ConfigDict(extra="forbid")
    accepted: StrictBool
    version: Literal["midterm-v1"]


class Event(BaseModel):
    model_config = ConfigDict(extra="forbid")
    event_id: UUID4
    run_id: UUID4
    module: Literal["theater", "battle", "soup", "knowledge", "assessment"]
    event_type: Literal["started", "completed", "aborted", "reviewed"]
    correct: Optional[int] = Field(default=None, ge=0, le=1000)
    total: Optional[int] = Field(default=None, ge=1, le=1000)
    score: Optional[float] = Field(default=None, ge=0, le=100)

    @model_validator(mode="after")
    def validate_result(self):
        if (self.correct is None) != (self.total is None):
            raise ValueError("correct 与 total 必须同时提供")
        if self.correct is not None and self.correct > self.total:
            raise ValueError("correct 不得大于 total")
        if self.event_type != "completed" and any(x is not None for x in (self.correct, self.total, self.score)):
            raise ValueError("仅完成事件可包含得分")
        if self.correct is not None and self.module != "knowledge":
            raise ValueError("仅知识自测使用客观正确率")
        return self


@router.get("/notice")
def notice():
    return {"version": VERSION, "text": NOTICE, "dataset": dataset()}


def check_ready() -> tuple[bool, str]:
    """就绪探针：检查研究数据库可读且表结构可用。

    与 liveness（/api/health，只表示进程存活）区分：数据库损坏/不可写/被占用时，
    本函数返回 (False, "research_db_unavailable")，供 /api/health/ready 返回 503。
    不返回数据库路径或底层异常信息，避免泄漏部署细节。
    """
    try:
        with db() as con:
            con.execute("SELECT COUNT(*) FROM participants").fetchone()
        return True, "ok"
    except (sqlite3.Error, OSError):
        return False, "research_db_unavailable"


@router.get("/consent")
def consent_status(x_anonymous_id: str = Header(...)):
    pid = participant_id(x_anonymous_id)
    with db() as con:
        row = con.execute("SELECT consent,version,consent_dataset FROM participants WHERE id=?", (pid,)).fetchone()
    return {"accepted": bool(row and row["consent"] and row["version"] == VERSION and row["consent_dataset"] == dataset()), "version": VERSION}


@router.put("/consent")
def set_consent(body: Consent, x_anonymous_id: str = Header(...)):
    pid = participant_id(x_anonymous_id)
    with db() as con:
        con.execute("BEGIN IMMEDIATE")
        if not body.accepted:
            # Withdrawal removes all records, including the participant row.
            con.execute("DELETE FROM participants WHERE id=?", (pid,))
        else:
            con.execute("""INSERT INTO participants(id,export_id,consent,version,consent_dataset,updated_at)
                VALUES(?,?,1,?,?,?) ON CONFLICT(id) DO UPDATE SET consent=1,version=excluded.version,
                consent_dataset=excluded.consent_dataset,updated_at=excluded.updated_at""", (pid, str(uuid4()), VERSION, dataset(), now()))
    return {"accepted": body.accepted, "version": VERSION}


def store_event(con, pid, body):
    # Caller owns the transaction and checks current consent atomically.
    allowed = con.execute("SELECT 1 FROM participants WHERE id=? AND consent=1 AND version=? AND consent_dataset=?", (pid, VERSION, dataset())).fetchone()
    if not allowed:
        return {"recorded": False, "reason": "consent_required"}
    mode = dataset()
    if body.event_type != "started":
        started = con.execute("""SELECT 1 FROM events WHERE participant_id=? AND dataset=?
            AND module=? AND run_id=? AND event_type='started'""", (pid,mode,body.module,str(body.run_id))).fetchone()
        if not started:
            raise HTTPException(409, "缺少训练开始事件")
        ended = con.execute("""SELECT 1 FROM events WHERE participant_id=? AND dataset=?
            AND module=? AND run_id=? AND event_type IN ('completed','aborted','reviewed')""", (pid,mode,body.module,str(body.run_id))).fetchone()
        if ended:
            return {"recorded": False, "reason": "duplicate"}
    cur = con.execute("""INSERT OR IGNORE INTO events
        (participant_id,event_id,run_id,module,event_type,occurred_at,dataset,correct,total,score)
        VALUES(?,?,?,?,?,?,?,?,?,?)""", (pid,str(body.event_id),str(body.run_id),body.module,
        body.event_type,now(),mode,body.correct,body.total,body.score))
    return {"recorded": cur.rowcount == 1, "reason": None if cur.rowcount == 1 else "duplicate"}


async def track_async(module, source_id, event_type, anonymous_id=None, **fields):
    if not anonymous_id:
        return False
    return await asyncio.to_thread(track_training, module, source_id, event_type, anonymous_id, **fields)


def track_training(module, source_id, event_type, anonymous_id=None, **fields):
    """Only invoked by actual training handlers. Data errors must not break learning."""
    if not anonymous_id or not source_id:
        return False
    try:
        pid = participant_id(anonymous_id)
        key = hashlib.sha256(str(source_id).encode()).hexdigest()
        mode = dataset()
        with db(timeout=0.2) as con:
            con.execute('BEGIN IMMEDIATE')
            allowed = con.execute('SELECT 1 FROM participants WHERE id=? AND consent=1 AND version=? AND consent_dataset=?', (pid, VERSION, mode)).fetchone()
            if not allowed:
                return False
            if event_type == 'started':
                con.execute('INSERT OR IGNORE INTO server_runs(module,source_key,participant_id,run_id,dataset) VALUES(?,?,?,?,?)', (module,key,pid,str(uuid4()),mode))
            row = con.execute('SELECT run_id FROM server_runs WHERE module=? AND source_key=? AND participant_id=? AND dataset=?', (module,key,pid,mode)).fetchone()
            if not row:
                return False
            body = Event(event_id=uuid4(),run_id=row['run_id'],module=module,event_type=event_type,**fields)
            return store_event(con,pid,body)['recorded']
    except (HTTPException, ValueError):
        return False
    except (sqlite3.Error, OSError):
        logger.warning('Research storage unavailable; training continues')
        return False


@router.post('/events')
def record_event(body: Event, x_anonymous_id: str = Header(...)):
    # Legacy event endpoint cannot be used to manufacture training or formal data.
    raise HTTPException(403, '训练事件仅由服务器记录；自查请使用版本化测评接口')


# A group's current educational self-check, versioned independently of consent.
# Not a validated personality scale. Keep disabled for formal research until D3 approves.
SELF_CHECK_KEY = (1, 0, 2, 0, 1, 2)


class SelfCheck(BaseModel):
    model_config = ConfigDict(extra='forbid')
    instrument: Literal['ark-self-check-v1']
    attempt_id: UUID4
    answers: list[StrictInt] = Field(min_length=6, max_length=6)

    @model_validator(mode='after')
    def valid_answers(self):
        if any(a not in (0, 1, 2) for a in self.answers):
            raise ValueError('选项无效')
        return self


@router.post('/assessment')
def assessment(body: SelfCheck, x_anonymous_id: str | None = Header(default=None)):
    correct = sum(a == b for a, b in zip(body.answers, SELF_CHECK_KEY))
    score = round(correct / len(SELF_CHECK_KEY) * 100, 2)
    recorded = False
    if dataset() == 'development':
        track_training('assessment', body.attempt_id, 'started', x_anonymous_id)
        recorded = track_training('assessment', body.attempt_id, 'completed', x_anonymous_id, score=score)
    return {'instrument':body.instrument, 'correct':correct, 'total':len(SELF_CHECK_KEY), 'score':score, 'recorded':recorded}


@router.get("/profile")
def profile(x_anonymous_id: str = Header(...)):
    pid = participant_id(x_anonymous_id)
    with db() as con:
        rows = con.execute("""SELECT e.module, e.event_type, COUNT(*) n, SUM(e.correct) correct,
            SUM(e.total) total FROM events e JOIN participants p ON e.participant_id=p.id
            WHERE p.id=? AND e.dataset=? AND p.consent=1 AND p.version=? AND p.consent_dataset=?
            AND (e.dataset!='formal' OR e.module!='assessment') GROUP BY e.module,e.event_type""", (pid,dataset(),VERSION,dataset())).fetchall()
        latest = con.execute("""SELECT e.score,e.occurred_at FROM events e JOIN participants p ON e.participant_id=p.id
            WHERE p.id=? AND e.dataset=? AND p.consent=1 AND p.version=? AND p.consent_dataset=?
            AND e.dataset='development' AND e.module='assessment' AND e.event_type='completed' AND e.score IS NOT NULL
            ORDER BY e.occurred_at DESC,e.rowid DESC LIMIT 1""", (pid,dataset(),VERSION,dataset())).fetchone()
    modules = {m: {"started":0,"completed":0,"aborted":0,"reviewed":0,"correct":0,"total":0,"accuracy":None} for m in MODULES}
    for row in rows:
        item = modules[row["module"]]
        item[row["event_type"]] = row["n"]
        if row["total"]:
            item["correct"], item["total"] = row["correct"], row["total"]
            item["accuracy"] = row["correct"] / row["total"]
    correct = sum(m["correct"] for m in modules.values())
    total = sum(m["total"] for m in modules.values())
    return {"dataset":dataset(), "modules":modules, "training_count":sum(m["completed"] for k,m in modules.items() if k != "assessment"),
            "accuracy":correct/total if total else None, "correct":correct, "total":total,
            "latest_assessment":dict(latest) if latest else None}


@router.get("/export.csv")
def export_csv(dataset_name: Literal["formal","development"] = "formal", authorization: str = Header(default="")):
    token = os.getenv("ARK_RESEARCH_EXPORT_TOKEN")
    if not token:
        raise HTTPException(503, "导出未配置")
    if not secrets.compare_digest(authorization.encode(), ("Bearer " + token).encode()):
        raise HTTPException(403, "无权导出")
    with db() as con:
        rows = con.execute("""SELECT p.export_id AS participant_id,e.run_id,e.module,e.event_type,
            substr(e.occurred_at,1,10) AS date_utc,e.dataset,e.correct,e.total,e.score
            FROM events e JOIN participants p ON e.participant_id=p.id
            WHERE e.dataset=? AND p.consent_dataset=e.dataset AND p.consent=1 AND p.version=? AND (e.dataset!='formal' OR e.module!='assessment') ORDER BY e.occurred_at,e.rowid""",
            (dataset_name,VERSION)).fetchall()
    stream = io.StringIO(newline="")
    writer = csv.writer(stream, lineterminator='\n')
    writer.writerow(["participant_id","run_id","module","event_type","date_utc","dataset","correct","total","score"])
    writer.writerows(tuple(r) for r in rows)
    return Response(content="\ufeff"+stream.getvalue(), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition":f'attachment; filename="research-{dataset_name}.csv"',
                             "Cache-Control":"no-store"})
