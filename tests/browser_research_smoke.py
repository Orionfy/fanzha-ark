"""Headless, disposable Chrome smoke test. No real user records or screen interaction.
Run from project root: .venv/bin/python tests/browser_research_smoke.py
Requires playwright and local Chrome (or PLAYWRIGHT_CHROMIUM_EXECUTABLE).
"""
import csv
import io
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
from urllib.request import urlopen

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "theater-module" / "anti-fraud-game"


def port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def wait(url, process):
    for _ in range(100):
        if process.poll() is not None:
            raise RuntimeError("test server exited")
        try:
            with urlopen(url, timeout=1) as r:
                if r.status == 200:
                    return
        except OSError:
            time.sleep(.1)
    raise RuntimeError("test server timeout")


def stop(p):
    if p and p.poll() is None:
        p.terminate()
        try:
            p.wait(timeout=5)
        except subprocess.TimeoutExpired:
            p.kill()
            p.wait()


def main():
    api_port, web_port = port(), port()
    api = f"http://127.0.0.1:{api_port}"
    web = f"http://127.0.0.1:{web_port}"
    token = "isolated-smoke-test-only"
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, ARK_RESEARCH_DB=str(Path(tmp)/"test.sqlite3"),
                   ARK_RESEARCH_MODE="development", ARK_RESEARCH_EXPORT_TOKEN=token)
        def backend():
            p = subprocess.Popen([sys.executable,"-m","uvicorn","api:app","--host","127.0.0.1","--port",str(api_port),"--no-access-log"],
                                 cwd=BACKEND,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            try:
                wait(api+"/api/scenarios",p)
                return p
            except BaseException:
                stop(p)
                raise
        bp = wp = None
        try:
            bp = backend()
            wp = subprocess.Popen([sys.executable,"-m","http.server",str(web_port),"--bind","127.0.0.1"],
                                  cwd=ROOT,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            wait(web+"/index.html",wp)
            with sync_playwright() as pw:
                executable = os.environ.get("PLAYWRIGHT_CHROMIUM_EXECUTABLE","/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
                browser = pw.chromium.launch(executable_path=executable,headless=True)
                ctx = browser.new_context()
                ctx.add_init_script("window.ARK_API_BASE_URL = "+repr(api))
                # Test only our disposable local origins; block third-party CDN/network.
                ctx.route("**/*", lambda route: route.continue_() if route.request.url.startswith((web+"/",api+"/")) else route.abort())
                page = ctx.new_page()
                def goto(name):
                    page.goto(web+"/"+name,wait_until="domcontentloaded")
                    page.wait_for_function("window.ArkResearch !== undefined")
                    page.get_by_role("button",name="同意参与",include_hidden=True).wait_for(state="attached",timeout=5000)
                    page.wait_for_function("!Array.from(document.querySelectorAll('button')).find(b=>b.textContent==='同意参与').disabled")
                    return page.evaluate("ArkResearch.status()")
                assert not goto("index.html")["accepted"]
                pid = page.evaluate("localStorage.getItem('ark.research.uuid.v1')")
                page.get_by_text("研究数据与隐私（自愿）",exact=True).click()
                page.get_by_role("button",name="同意参与").click()
                page.get_by_text("已同意，可随时撤回。",exact=True).wait_for()
                page.reload(wait_until="domcontentloaded")
                assert page.evaluate("ArkResearch.status()")["accepted"]
                assert page.evaluate("localStorage.getItem('ark.research.uuid.v1')")==pid
                print("PASS browser UUID persistence and consent UI")
                assert goto("theater.html")["accepted"]
                assert page.evaluate("""async () => {
                    let s=await TheaterAPI.startGame({name:'小北',gender:'1',identity:'1',scenario_id:'1'});
                    for(let i=0;i<100&&!s.is_ending;i++) s=s.type==='auto'?await TheaterAPI.advanceNode(s.game_id):await TheaterAPI.makeChoice(s.game_id,s.allow_alert?'报警':'1');
                    await TheaterAPI.endGame(s.game_id); return s.is_ending;
                }""")
                print("PASS theater browser API completion")
                assert goto("battle.html")["accepted"]
                assert page.evaluate("""async () => {const b=await BattleAPI.startBattle('4','小北'); const r=await BattleAPI.reply(b.battle_id,'我现在报警并打96110核实'); await BattleAPI.cleanup(b.battle_id); return r.is_over;}""")
                print("PASS battle browser API completion")
                assert goto("soup.html")["accepted"]
                assert page.evaluate("""async () => {const p=await SoupAPI.getPuzzles(); const s=await SoupAPI.startPuzzle(p[0].id); const r=await SoupAPI.revealAnswer(s.session_id); await SoupAPI.exitSession(s.session_id); return r.is_over;}""")
                print("PASS soup browser API completion")
                assert goto("knowledge.html")["accepted"]
                grade=page.evaluate("""async () => {const q=await KnowledgeAPI.getQuiz(5); return KnowledgeAPI.submitQuiz(q.map(x=>({qid:x.qid,choice:0})));}""")
                assert grade["total"]==5
                print("PASS knowledge browser API completion")
                selfcheck=page.evaluate("ArkResearch.assessment([1,0,2,0,1,2])")
                assert not selfcheck["recorded"] and selfcheck["score"]==100
                profile=page.evaluate("ArkResearch.profile()")
                assert profile["training_count"]==4 and profile["latest_assessment"] is None
                assert profile["accuracy"]==grade["correct_count"]/5
                print("PASS profile from server, assessment and actual grade")
                stop(bp)
                bp=backend()
                assert page.evaluate("ArkResearch.profile()")==profile
                print("PASS real Uvicorn restart: all learning records retained")
                exported=ctx.request.get(api+"/api/research/export.csv?dataset_name=development",headers={"Authorization":"Bearer "+token})
                assert exported.ok
                data=exported.text().lstrip("\ufeff")
                rows=list(csv.DictReader(io.StringIO(data)))
                assert len(rows)==8 and pid not in data
                assert all(row["dataset"]=="development" and row["module"]!="assessment" for row in rows)
                for run_id in {row['run_id'] for row in rows}:
                    assert [row['event_type'] for row in rows if row['run_id']==run_id]==['started','completed']
                assert ctx.request.get(api+"/api/research/export.csv").status==403
                print("PASS authorized de-identified CSV: 8 synthetic training event rows")
                # Explicit opt-in writes only this isolated synthetic export, never a real database.
                if "--write-synthetic-example" in sys.argv:
                    example = ROOT / "tests" / "fixtures" / "synthetic-research-example.csv"
                    example.parent.mkdir(parents=True, exist_ok=True)
                    example.write_text(exported.text(), encoding="utf-8")
                page.get_by_text("研究数据与隐私（自愿）",exact=True).click()
                page.get_by_role("button",name="拒绝 / 撤回并删除").click()
                page.get_by_text("已停止并删除服务器记录。",exact=True).wait_for()
                assert page.evaluate("ArkResearch.profile()")["training_count"]==0
                assert page.evaluate("""async () => {const q=await KnowledgeAPI.getQuiz(5); return KnowledgeAPI.submitQuiz(q.map(x=>({qid:x.qid,choice:0})));}""")["total"]==5
                assert page.evaluate("ArkResearch.profile()")["training_count"]==0
                assert len(ctx.request.get(api+"/api/research/export.csv?dataset_name=development",headers={"Authorization":"Bearer "+token}).text().splitlines())==1
                print("PASS withdrawal deletes records; education remains usable")
                browser.close()
        finally:
            stop(bp)
            stop(wp)


if __name__=="__main__":
    main()
