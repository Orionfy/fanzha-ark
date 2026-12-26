import asyncio
import importlib
from pathlib import Path

import api
import research

import csv
import io
import sqlite3
import json
import subprocess
import sys
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from api import app

ROOT = "/api/research"
AUTH = {"Authorization": "Bearer test-only-export-token"}


@pytest.fixture
def client(tmp_path, monkeypatch):
    path = tmp_path / "research.sqlite3"
    monkeypatch.setenv("ARK_RESEARCH_DB", str(path))
    monkeypatch.setenv("ARK_RESEARCH_EXPORT_TOKEN", "test-only-export-token")
    monkeypatch.delenv("ARK_RESEARCH_MODE", raising=False)
    return TestClient(app, client=("research-fixture", 50001)), path


def identity():
    return {"X-Anonymous-ID": str(uuid4())}


def consent(c, h, accepted=True):
    assert c.put(ROOT+"/consent",headers=h,json={"accepted":accepted,"version":"midterm-v1"}).json()["accepted"] is accepted


def quiz(c,h):
    response = c.get("/api/knowledge/quiz?count=5", headers=h)
    assert response.status_code == 200
    q = response.json()
    body = {"quiz_id":q["quiz_id"],"answers":[{"qid":x["qid"],"choice":0} for x in q["questions"]]}
    result = c.post("/api/knowledge/quiz/submit",headers=h,json=body)
    assert result.status_code == 200, result.text
    assert c.post("/api/knowledge/quiz/submit",headers=h,json=body).json() == result.json()
    return q,result.json()


def test_consent_persistence_export_and_withdrawal(client):
    c,path = client
    h = identity()
    assert not c.get(ROOT+"/consent",headers=h).json()["accepted"]
    quiz(c,h)
    with sqlite3.connect(path) as db:
        assert db.execute("SELECT COUNT(*) FROM events").fetchone()[0] == 0
        assert db.execute("SELECT COUNT(*) FROM participants").fetchone()[0] == 0
    consent(c,h)
    q,result = quiz(c,h)
    assert c.post(ROOT+"/events",headers=h,json={"event_id":str(uuid4()),"run_id":str(uuid4()),"module":"knowledge","event_type":"completed","correct":5,"total":5}).status_code == 403
    profile = TestClient(app).get(ROOT+"/profile",headers=h).json()
    assert profile["training_count"] == 1
    assert profile["accuracy"] == result["correct_count"]/result["total"]
    assert c.get(ROOT+"/profile",headers=identity()).json()["training_count"] == 0
    assert c.get(ROOT+"/export.csv").status_code == 403
    assert c.get(ROOT+"/export.csv",headers=AUTH).text.count("\n") == 1
    exported = c.get(ROOT+"/export.csv?dataset_name=development",headers=AUTH)
    rows = list(csv.DictReader(io.StringIO(exported.text.lstrip("\ufeff"))))
    assert len(rows) == 2
    assert h["X-Anonymous-ID"] not in exported.text and q["quiz_id"] not in exported.text
    assert rows[0]["participant_id"] == rows[1]["participant_id"]
    assert rows[0]["run_id"] == rows[1]["run_id"]
    consent(c,h,False)
    assert c.get(ROOT+"/profile",headers=h).json()["training_count"] == 0
    quiz(c,h)
    assert c.get(ROOT+"/export.csv?dataset_name=development",headers=AUTH).text.count("\n") == 1
    with sqlite3.connect(path) as db:
        assert db.execute("SELECT COUNT(*) FROM server_runs").fetchone()[0] == 0


def test_all_four_modules_server_tracking(client):
    c,_ = client
    h = identity()
    consent(c,h)
    t = c.post("/api/game/start",headers=h,json={"name":"小北","gender":"1","identity":"1","scenario_id":"1"}).json()
    tid = t["game_id"]
    for _ in range(100):
        if t["is_ending"]:
            break
        if t["type"] == "auto":
            response = c.post(f"/api/game/{tid}/advance",headers=h)
        else:
            response = c.post(f"/api/game/{tid}/choice",headers=h,json={"choice":"报警" if t["allow_alert"] else "1"})
        assert response.status_code == 200, response.text
        t = response.json()
    assert t["is_ending"]
    c.delete(f"/api/game/{tid}",headers=h)
    b = c.post("/api/battle/start",headers=h,json={"scenario_id":"4","player_name":"小北"}).json()
    bid=b["battle_id"]
    assert c.post(f"/api/battle/{bid}/reply",headers=h,json={"text":"我现在报警并打96110核实"}).json()["is_over"]
    c.delete(f"/api/battle/{bid}",headers=h)
    puzzles = c.get("/api/soup/puzzles").json()["puzzles"]
    s = c.post("/api/soup/start",headers=h,json={"puzzle_id":puzzles[0]["id"]}).json()
    sid=s["session_id"]
    assert c.post(f"/api/soup/{sid}/reveal?submitted=true",headers=h).json()["is_over"]
    c.delete(f"/api/soup/{sid}",headers=h)
    quiz(c,h)
    p=c.get(ROOT+"/profile",headers=h).json()
    assert p["training_count"] == 4
    for module in ("theater","battle","soup","knowledge"):
        assert p["modules"][module]["started"] == 1
        assert p["modules"][module]["completed"] == 1
        assert p["modules"][module]["aborted"] == 0


def test_invalid_quiz_and_wrong_identity(client):
    c,_=client
    h,other=identity(),identity()
    consent(c,h)
    consent(c,other)
    q=c.get("/api/knowledge/quiz?count=5",headers=h).json()
    bad={"quiz_id":q["quiz_id"],"answers":[{"qid":q["questions"][0]["qid"],"choice":0}]*5}
    assert c.post("/api/knowledge/quiz/submit",headers=h,json=bad).status_code == 400
    valid={"quiz_id":q["quiz_id"],"answers":[{"qid":x["qid"],"choice":0} for x in q["questions"]]}
    assert c.post("/api/knowledge/quiz/submit",headers=other,json=valid).status_code == 200
    assert c.get(ROOT+"/profile",headers=other).json()["training_count"] == 0
    assert c.get(ROOT+"/profile",headers=h).json()["training_count"] == 0
    q=c.get("/api/knowledge/quiz?count=5",headers=h).json()
    c.delete("/api/knowledge/quiz/"+q["quiz_id"],headers=h)
    assert c.get(ROOT+"/profile",headers=h).json()["modules"]["knowledge"]["aborted"] == 1


def test_assessment_survives_fresh_process(client,monkeypatch):
    c,_=client
    h=identity()
    body={"instrument":"ark-self-check-v1","attempt_id":str(uuid4()),"answers":[1,0,2,0,1,0]}
    assert not c.post(ROOT+"/assessment",headers=h,json=body).json()["recorded"]
    consent(c,h)
    result=c.post(ROOT+"/assessment",headers=h,json=body).json()
    assert result["recorded"] and result["correct"]==5 and result["score"]==83.33
    assert not c.post(ROOT+"/assessment",headers=h,json=body).json()["recorded"]
    output=subprocess.check_output([sys.executable,"-c","import json,sys; from fastapi.testclient import TestClient; from api import app; print(json.dumps(TestClient(app).get('/api/research/profile',headers={'X-Anonymous-ID':sys.argv[1]}).json()))",h["X-Anonymous-ID"]],text=True)
    p=json.loads(output)
    assert p["training_count"]==0 and p["latest_assessment"]["score"]==83.33
    monkeypatch.setenv("ARK_RESEARCH_MODE","formal")
    assert not c.get(ROOT+"/consent",headers=h).json()["accepted"]
    consent(c,h)
    assert not c.post(ROOT+"/assessment",headers=h,json=body).json()["recorded"]
    monkeypatch.delenv("ARK_RESEARCH_EXPORT_TOKEN")
    assert c.get(ROOT+"/export.csv").status_code==503

quizzes = importlib.import_module("knowledge.router")


def test_versioned_transitions(client):
    c, _ = client
    start = dict(name="AB", gender="1", identity="1", scenario_id="3", versioned=True)
    assert c.post("/api/game/start", json={**start, "name":"a b"}).status_code == 400
    state = c.post("/api/game/start", json=start).json()
    base = "/api/game/" + state["game_id"]
    for rev in range(2):
        route = base + f"/advance?revision={rev}"
        node = c.post(route).json()
        assert node["revision"] == rev + 1
        assert c.post(route).json() == node == c.post(base+"/advance").json()
    route = base+"/choice?revision=2"
    chosen = c.post(route,json={"choice":"1"}).json()
    assert chosen["revision"] == 3
    assert c.post(route,json={"choice":"1"}).json() == chosen


def test_capacity_expiry_and_replay(client, monkeypatch):
    c, _ = client
    monkeypatch.setattr(quizzes,"_quizzes",{})
    monkeypatch.setattr(quizzes,"_receipts",{})
    monkeypatch.setattr(quizzes,"MAX_QUIZZES",1)
    now = 1
    monkeypatch.setattr(quizzes,"monotonic",lambda:now)
    url = "/api/knowledge/quiz"
    q = c.get(url).json()
    assert c.get(url).status_code == 503
    data = {"quiz_id":q["quiz_id"],"answers":[dict(qid=a["qid"],choice=0) for a in q["questions"]]}
    send = lambda:c.post(url+"/submit", json=data)
    first = send()
    assert first.status_code == 200 and send().json()==first.json()
    data["answers"][0]["choice"]=1
    assert send().json()["detail"]=="QUIZ_SUBMITTED"
    now += 601
    assert send().json()["detail"]=="QUIZ_EXPIRED"
    assert c.get(url).status_code == 200


def test_review_only(client):
    c,_ = client
    h = identity()
    consent(c,h)
    puzzle = c.get("/api/soup/puzzles").json()["puzzles"][0]["id"]
    sid = c.post("/api/soup/start",headers=h,json=dict(puzzle_id=puzzle)).json()["session_id"]
    assert c.post(f"/api/soup/{sid}/reveal",headers=h).status_code == 200
    c.delete(f"/api/soup/{sid}",headers=h)
    p = c.get(ROOT+"/profile",headers=h).json()
    assert p["training_count"]==0 and p["modules"]["soup"]["reviewed"]==1
    assert p["modules"]["soup"]["aborted"]==0


def test_locked_research_does_not_block_event_loop(client):
    c,path = client
    h = identity()
    consent(c,h)
    async def check():
        with sqlite3.connect(path) as lock:
            lock.execute("BEGIN IMMEDIATE")
            task = asyncio.create_task(research.track_async("knowledge","fake","started",h["X-Anonymous-ID"]))
            await asyncio.sleep(0.04)
            assert not task.done()
            assert (await api.health())["status"]=="ok"
            lock.rollback()
            assert await task
    asyncio.run(check())


def test_backup_and_restore(client,monkeypatch,tmp_path):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[3]/"scripts"))
    import demo_db_tool
    c,path = client
    h = identity()
    consent(c,h)
    quiz(c,h)
    backup,restore = str(tmp_path/"copy.db"),str(tmp_path/"restore.db")
    demo_db_tool.backup(str(path),backup)
    demo_db_tool.restore(backup,restore)
    monkeypatch.setenv("ARK_RESEARCH_DB",restore)
    assert c.get(ROOT+"/profile",headers=h).json()["training_count"]==1
    consent(c,h,False)
    assert c.get(ROOT+"/profile",headers=h).json()["training_count"]==0


def test_synthetic_formal_feedback_only(client,monkeypatch):
    c,_=client
    monkeypatch.setenv("ARK_RESEARCH_MODE","formal")
    h=identity()
    consent(c,h)
    data=dict(instrument="ark-self-check-v1",attempt_id=str(uuid4()),answers=[1,0,2,0,1,2])
    assert c.post(ROOT+"/assessment",headers=h,json=data).json()["recorded"] is False
    assert c.get(ROOT+"/profile",headers=h).json()["latest_assessment"] is None
    assert c.get(ROOT+"/export.csv",headers=AUTH).text.count("\n")==1
    with research.db() as db:
        assert db.execute("SELECT COUNT(*) FROM events").fetchone()[0]==0


def test_restart_session_boundaries(client):
    c,_ = client
    old = c.post("/api/game/start",json=dict(name="小北",gender="1",identity="1")).json()
    battle = c.post("/api/battle/start",json=dict(scenario_id="4",player_name="小北")).json()
    puzzle = c.get("/api/soup/puzzles").json()["puzzles"][0]["id"]
    soup = c.post("/api/soup/start",json=dict(puzzle_id=puzzle)).json()
    sheet = c.get("/api/knowledge/quiz?count=1").json()
    body = dict(quiz_id=sheet["quiz_id"],answers=[dict(qid=sheet["questions"][0]["qid"],choice=0)])
    # A fresh interpreter has no session or retry state from the previous process.
    script = """
import json,sys
from api import app
from fastapi.testclient import TestClient
c=TestClient(app)
gid,bid,sid,body=json.load(sys.stdin)
assert c.get(f'/api/game/{gid}/node').status_code==404
assert c.post(f'/api/battle/{bid}/reply',json={'text':'test'}).status_code==404
assert c.post(f'/api/soup/{sid}/hint').status_code==404
assert c.post('/api/knowledge/quiz/submit',json=body).json()['detail']=='QUIZ_EXPIRED'
assert c.get('/api/knowledge/quiz').status_code==200
"""
    ids=[old["game_id"],battle["battle_id"],soup["session_id"],body]
    subprocess.run([sys.executable,"-c",script],input=json.dumps(ids),text=True,check=True,timeout=30)
