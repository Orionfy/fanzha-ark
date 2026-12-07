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
    return TestClient(app), path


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
    assert c.post("/api/knowledge/quiz/submit",headers=h,json=body).status_code == 409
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
    assert c.post(f"/api/soup/{sid}/reveal",headers=h).json()["is_over"]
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


def test_assessment_feedback_only_and_training_survives_fresh_process(client,monkeypatch):
    c,path=client
    h=identity()
    body={"instrument":"ark-self-check-v1","attempt_id":str(uuid4()),"answers":[1,0,2,0,1,0]}
    assert not c.post(ROOT+"/assessment",headers=h,json=body).json()["recorded"]
    consent(c,h)
    result=c.post(ROOT+"/assessment",headers=h,json=body).json()
    assert not result["recorded"] and result["correct"]==5 and result["score"]==83.33
    assert not c.post(ROOT+"/assessment",headers=h,json=body).json()["recorded"]
    assert c.post(ROOT+"/assessment",json=body).json()==result
    with sqlite3.connect(path) as db:
        assert db.execute("SELECT COUNT(*) FROM events").fetchone()[0]==0
        assert db.execute("SELECT COUNT(*) FROM server_runs").fetchone()[0]==0
    quiz(c,h)
    output=subprocess.check_output([sys.executable,"-c","import json,sys; from fastapi.testclient import TestClient; from api import app; print(json.dumps(TestClient(app).get('/api/research/profile',headers={'X-Anonymous-ID':sys.argv[1]}).json()))",h["X-Anonymous-ID"]],text=True)
    p=json.loads(output)
    assert p["training_count"]==1 and p["latest_assessment"] is None
    assert p["modules"]["assessment"]["completed"]==0
    monkeypatch.setenv("ARK_RESEARCH_MODE","formal")
    assert not c.get(ROOT+"/consent",headers=h).json()["accepted"]
    consent(c,h)
    assert not c.post(ROOT+"/assessment",headers=h,json=body).json()["recorded"]
    assert c.get(ROOT+"/export.csv",headers=AUTH).text.count("\n")==1
    monkeypatch.delenv("ARK_RESEARCH_EXPORT_TOKEN")
    assert c.get(ROOT+"/export.csv").status_code==503


def test_legacy_assessment_excluded_from_profile_and_export(client):
    c,path=client
    h=identity()
    consent(c,h)
    with sqlite3.connect(path) as db:
        db.execute("INSERT INTO events(participant_id,event_id,run_id,module,event_type,occurred_at,dataset,score) VALUES(?,?,?,?,?,?,?,?)",
                   (h["X-Anonymous-ID"],str(uuid4()),str(uuid4()),"assessment","completed","2026-12-06T00:00:00+00:00","development",100))
    p=c.get(ROOT+"/profile",headers=h).json()
    assert p["latest_assessment"] is None and p["modules"]["assessment"]["completed"]==0
    assert c.get(ROOT+"/export.csv?dataset_name=development",headers=AUTH).text.count("\n")==1
    consent(c,h,False)
    with sqlite3.connect(path) as db:
        assert db.execute("SELECT COUNT(*) FROM events").fetchone()[0]==0
