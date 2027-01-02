"""The cases of the drawn pages and of the steps that compare. `t` is diff.py itself: both engines get the same installation,
with a history that is made up here, and then everything they have left is compared."""
import hashlib, json, pathlib, re, shutil, sqlite3, time
here = pathlib.Path(__file__).resolve().parent
T0 = int(time.time() * 1000)   # one time for both engines, so that their pages can be compared
MIN, HOUR, DAY = 60_000, 3_600_000, 86_400_000
iso = lambda ms: time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(ms // 1000)) + f".{ms % 1000:03}Z"
ago = lambda ms: iso(T0 - ms)

# ── the installation ──
def lines(t, rows):
    c = sqlite3.connect(t.at / "out/events.sqlite", timeout=20)
    with c: c.executemany("INSERT INTO events (ts, cell, step, kind, body) VALUES (?,?,?,?,?)", [(r["ts"], r["cell"], r["step"], r.get("kind"), json.dumps(r, ensure_ascii=False, separators=(",", ":"))) for r in rows])
    c.close()
def step(back, cell, name, run, status="ok", executor="code", ms=1200, out="aaaa", **more):
    note = {"note": more.pop("note")} if "note" in more else {}
    return {"ts": ago(back), **note, "runId": run, "cell": cell, "step": name, "name": name, "executor": executor, "ms": ms, "outputHash": out if status == "ok" else "", "status": status, **more}
def run_line(back, cell, run, emitted=(), outcome="ok", **more):
    return {"ts": ago(back), "kind": "run", "step": "run", "executor": "code", "outputHash": "", "status": "ok", "cell": cell, "runId": run, "type": "task.x", "outcome": outcome, "ms": 20, "spend": {"costUsd": 0}, "trace": "t-" + run, "source": "invoke", "emitted": list(emitted), **more}
AI = {"executor": "ai", "costUsd": 0.0642, "tokens": {"input": 115, "cachedInput": 5, "output": 42}, "model": "big-1", "provider": "anthropic"}
def history(t, learned=True):
    """what a busy installation has written down in some weeks"""
    shutil.copytree(here / "genome/echo", t.at / "genome/echo")
    rows = [step(95 * DAY, "echo", "first", "ancient", "needs_human", note="long forgotten"), step(40 * DAY, "lead-triage", "verify", "feed", "needs_human", note="old and open 12 things")]
    for k in range(30):   # a feed that stands for weeks, and was repaired yesterday
        rows.append(step(28 * DAY - k * 22 * HOUR, "sslv-it-collect", "fetch", f"task.leads.scan_due:2026-12-{k % 28 + 1:02}T0{k % 10}", "failed", note=f"page {k} has no list <ul> \"{k}\"", costUsd=0))
    rows += [step(20 * HOUR + 5 * MIN, "sslv-it-collect", "fetch", "task.leads.scan_due:2026-12-31T05"), step(20 * HOUR, "sslv-it-collect", "draw", "task.leads.scan_due:2026-12-31T05", "skipped", note="state.fetch.fresh is 0, and this step runs when state.fetch.fresh > 0")]
    for k in range(9): rows.append(step(6 * DAY - k * 15 * HOUR, "mail-habits", "read", f"task.ops.x:{k}", "needs_human" if k % 4 else "failed", note=f"wrong password for box {k}"))
    for k in range(3): rows.append(step(50 * MIN - k * MIN, "courier", "send", f"tg:{k}", "failed", note="no network"))
    for k in range(14):   # a model with a draft beside it
        run = f"m{k}"; at = 13 * DAY - k * 20 * HOUR - 7 * MIN
        rows.append(step(at, "lead-triage", "brief", run, out="same" if k > 2 else f"o{k}", costUsd=0))
        rows.append(step(at - 9000, "lead-triage", "judge", run, out=f"h{k}", ms=61_500 + k, **{**AI, "executor": "shadow", "costUsd": 0.01 * k + 0.0031}, shadowMatched=k % 5 != 4, **({"lost": True, "note": "differs: 7.fit"} if k % 5 == 4 else {}), **({"replayed": True, "resumed": True} if k == 6 else {})))
        rows.append(step(at - 9100, "lead-triage", "verify", run, *(["needs_human"] if k in (4, 12) else []), out="v", **({"note": f"2 usable verdicts out of {k}"} if k in (4, 12) else {})))
        rows.append(run_line(at - 9200, "lead-triage", run, ["task.leads.judged"] if k % 2 else [], "needs_human" if k in (4, 12) else "ok"))
    for k in range(7):   # a model with an unknown price, one on a plan, and a code that is not sure
        rows.append(step(5 * DAY - k * 3 * HOUR, "task-intake", "classify", f"i{k}", ms=950 + k * 20, **[{"executor": "ai", "countedUsd": 0.25}, {"executor": "ai", "costUsd": 0, "onPlan": True}, {"executor": "ai", "tokens": {"input": 7, "output": 3}}, {**AI, "executor": "code", "unsure": True, "note": "the model was asked: no rule"}][k % 4]))
        rows.append(step(5 * DAY - k * 3 * HOUR - 50, "task-intake", "route", f"i{k}", ms=12 * MIN, out=f"{k % 2}"))
        rows.append(run_line(5 * DAY - k * 3 * HOUR - 60, "task-intake", f"i{k}", ["task.x"] * (k % 3)))
    rows += [step(3 * DAY, "human-inbox", "remember", "tg:1001", "needs_human", note="about 1001"), step(2 * DAY, "human-inbox", "remember", "tg:1002", note="fine"), step(2 * DAY - MIN, "human-inbox", "remember", "ask:1", "needs_human"), step(DAY, "human-inbox", "remember", "ask", "needs_human", key="ask"), step(30 * HOUR, "human-inbox", "remember", "x y", "needs_human", note="a name with a space"),
             step(26 * HOUR, "nurse", "look", "n1", "needs_human", note="asked first"), step(25 * HOUR, "nurse", "look", "n1:1", key="n1"),
             step(4 * HOUR, "dashboard", "draw", "serve:dashboard:1", ms=5), step(4 * HOUR, "owner-report", "view", "view:owner-report:2", ms=0), step(3 * HOUR, "echo", "money", f"money:echo:{T0 - 3 * HOUR}", "needs_human", note="budget refused", needsUsd=0.5),
             step(2 * HOUR, "model", "cli:x", "cli:1", "needs_human", note="weekly limit"), step(40 * MIN, "echo", "first", "e1", ms=999, note="<i>\"quoted\" & 'so'</i>"), step(40 * MIN, "echo", "second", "e1", ms=59_960), step(39 * MIN, "gone-worker", "only", "g1", "failed", note="nobody has this worker")]
    rows += [{"ts": ago(2 * DAY + k * HOUR), "kind": "dtc", "code": c, "cell": w, "step": s, "runId": f"d{k}", "signature": g, "freeze": {"executor": "code", "inputHash": g, "costUsd": 0, "note": "n"}} for k, (c, w, s, g) in enumerate([("S0-step-failed", "courier", "send", "g"), ("S0-step-failed", "courier", "send", "g"), ("S0-needs-human", "nurse", "look", "h"), ("S0-timeout", "echo", "first", "i")])]
    lines(t, sorted(rows, key=lambda r: r["ts"]))
    for k, (who, state, back) in enumerate([("echo", "pending", 9 * HOUR), ("echo", "dead", 2 * DAY), ("echo", "dead", 20 * DAY), ("lead-letter", "waiting", HOUR), ("lead-letter", "waiting", 2 * HOUR), ("courier", "dead", 3 * DAY), ("contact-intake", "pending", 2 * DAY)]):
        t.message(who, "task.x", f"q{k}", {}); t.sql("UPDATE messages SET status = ?, created_at = ? WHERE idem_key = ?", state, T0 - back, f"q{k}")
    for k, (cap, status, usd) in enumerate([(0.5, "captured", 0.31), (0.2, "captured", 1.005), (0.25, "assumed", None), (1, "released", None)]): t.sql("INSERT INTO holds (id, owner, cap_usd, status, actual_usd, created_at, expires_at) VALUES (?,?,?,?,?,?,?)", f"hold{k}", "lead-triage:judge:m1", cap, status, usd, T0 - DAY * 2, T0 - DAY, db="budget.sqlite")
    t.put("out/config/organism.json", {"timezone": "Europe/Riga", "policy": {"codability": {"minRuns": 4}}})
    t.put("out/config/cells/apprentice.json", {"enabled": False}); t.put("out/config/schedule.json", {"entries": [{"emit": "task.b.due", "every": "day", "atHour": 3}, {"emit": "task.a.due", "every": "never"}, {"emit": "task.a.due", "every": "hour", "fromHour": 8, "toHour": 20}, {"emit": "task.c.due", "every": "hour", "atHour": 3}]})
    receipt = lambda n, back, deed, **more: t.put(f"out/receipts/{ago(back)[:10]}-{n}.json", {"id": n, "at": ago(back), "cell": "courier", "step": "send", "run": "r", "deed": deed, **more, "story": [], "cost": {"costUsd": 0}})
    receipt("aa1", 2 * DAY, {"what": "mail", "to": "x"}, approved={"by": "me"}); receipt("aa2", DAY, {"what": "letters moved to trash", "n": 12, "to": "bin"}, approved={"rule": "r"}); receipt("aa3", 3 * DAY, {"what": "mail", "to": "y"}); receipt("aa4", 30 * DAY, {"what": "mail", "to": "z"}); t.put("out/receipts/2999-01-01-bad.json", "{")
    t.put("out/copied.json", {"at": "2026-12-20T22:30:00.000Z"})
    if learned: taught(t)
def taught(t):
    """two steps with code that this machine has written; the release owns that code, and the pages speak of it"""
    exam = {"agreed": 7, "differed": 1, "unsure": 2, "failed": 0}; v = lambda n, q, **more: {"n": n, "at": ago(9 * DAY), "from": 40, "exam": exam, "question": q, **more}
    t.put("out/learned/lead-triage/judge/state.json", {"state": "trying", "use": 0, "since": "", "question": "old", "versions": [], "tried": {"at": ago(4 * DAY), "said": "x", "question": "old", "misses": 6}})
    t.put("out/learned/task-intake/classify/state.json", {"state": "on", "use": 2, "since": ago(3 * DAY), "question": "old", "versions": [v(1, "older"), v(2, "old", by="big-1")], "goal": {"goal": 90, "sample": 20}})
    t.put("out/learned/task-intake/classify/2.mjs", "export default () => 1\n"); t.put("out/learned/task-intake/classify/1.mjs", "export default () => 0\n")
    t.put("out/cells/task-intake/ways/classify.json", {"version": 2, "question": "old", "since": ago(2 * DAY), "all": [1, 0], "ways": []})
    for k in range(3): t.put(f"out/cells/task-intake/cases/classify/{T0 - k * DAY:014}-i{k}.json", {"at": ago(k * DAY), "runId": f"i{k}", "type": "x", "input": {}, "state": {}, "output": {"text": "a"}})
    t.put("out/quarantine.json", [{"cell": "task-intake", "step": "classify", "since": ago(DAY), "reason": "canary drift"}])

def look(t, side, page_of, key, query=None, file=None, **more):
    """one page, drawn now. What it wrote into the journal is read and taken out, so that the next page is not about this one"""
    cell = page_of; t.message(cell, "serve.self", key, {"source": "serve", "path": "/", **({"query": query} if query is not None else {}), **more}, source="invoke")
    said = t.run(side, "pump", cell, 1); c = sqlite3.connect(t.at / "out/events.sqlite", timeout=20)
    marks = [(b.get("step"), b.get("status"), b.get("outputHash") if b.get("step") not in ("look", "week", "pending") and file != "inbox.html" or file == "runs.html" else "", b.get("note")) for (b,) in ((json.loads(r[0]),) for r in c.execute("SELECT body FROM events WHERE cell = ? ORDER BY seq", (cell,)))]
    with c: c.execute("DELETE FROM events WHERE cell = ?", (cell,))
    c.close(); page = t.at / "out/cells" / cell / (file or "none"); return f"{said}{marks}\n{page.read_text() if page.is_file() else 'no page'}"
def record(t, run, cell, head, *rest):
    (t.at / "runs" / cell).mkdir(parents=True, exist_ok=True); (t.at / "runs" / cell / f"{run}.md").write_text("---\n" + head + "\n---\n" + "\n".join(rest))
def cases(t):
    def runs(side):
        """every run on one page, with the filters of its address"""
        history(t)
        for k, q in enumerate([None, {"cell": "lead-triage"}, {"status": "failed", "limit": "3"}, {"status": "needs_human", "pages": "1"}, {"status": "odd", "limit": "-2", "cell": " "}, {"limit": "many", "cell": "a&b=<c> é"}, {"limit": 7.9, "pages": True, "other": "x"}]): yield look(t, side, "runs-page", f"r{k}", q, "runs.html")
        t.put("out/config/cells/runs-page.json", {"openFirst": 1}); yield look(t, side, "runs-page", "r9", {"cell": "echo", "pages": "1"}, "runs.html")
    def views(side):
        """all that the views say, word for word, and not only what the pages show of it"""
        history(t); shutil.copytree(here / "genome/looker", t.at / "genome/looker"); marks(t)
        # the marks of the outputs hold the time; the outputs themselves are on the disk and are compared there
        see = lambda key, m: (t.message("looker", "task.test.look", key, m), t.run(side, "pump", "looker", 1), t.sql("DELETE FROM events WHERE cell = 'looker'", db="events.sqlite"))[1]
        for k, m in enumerate([{"cell": "lead-triage"}, {"cell": "task-intake", "since": ago(4 * DAY)}, {"cell": "echo", "since": "yesterday"}, {"cell": "courier"}, {"cell": "gone-worker", "since": ago(40 * DAY)}]): yield see(f"l{k}", m)
        # a goal that cannot be meant, a goal of one's own, and a step that is on again
        t.put("out/config/cells/task-intake.json", {"learned": {"goal": 91, "sample": 4, "tries": 1}}); t.put("out/quarantine.json", []); t.put("out/config/cells/lead-triage.json", {"learned": {"goal": 7}})
        yield see("l9", {"cell": "task-intake"})
    def marks(t):
        record(t, "a1", "task-intake", 'run: "i1"\ntask: "task.x <b>"\noutcome: ok\nts: "' + ago(DAY) + '"\ncost_usd: 0.25\ncounted_usd: 0.5\nduration_ms: 1500\nmistakes: ["one", "two <i>"]', "", "steps: draft(ai) → verify(code)", "- out/a.txt", "- two words", "- b")
        record(t, "a2", "task-intake", "run: i2\noutcome: failed\non_plan: true\ncost_usd: \nmistakes: [broken", "steps: "); record(t, "a3", "task-intake", "outcome: needs_human\nts: " + ago(3 * HOUR), "- x"); (t.at / "runs/task-intake/a0.md").write_text("no head at all\n- a\n")
        for k in range(33): record(t, f"b{k:02}", "lead-triage", f'run: "m{k}"\noutcome: ok\nts: "{ago(k * HOUR)}"\ncost_usd: 0.00{k}')
        (t.at / "out/config/corrections").mkdir(parents=True, exist_ok=True); (t.at / "out/config/corrections/task-intake.md").write_text("# mine\n- never say <never>\n* be short\n")
        t.put("out/cells/task-intake/measured/classify.json", {"step": "classify", "at": ago(5 * DAY), "reference": "big-1", "cases": [1, 2, 3], "models": [{"name": "big-1", "self": True, "agreed": 3, "compared": 3, "failed": 0, "usdEach": 1.5, "ms": 1250}, {"name": "small <1>", "agreed": 1, "compared": 2, "failed": 1, "countedEach": 0.02, "onPlan": True, "out": "too <slow>"}, {"name": "own", "agreed": 0, "compared": 0, "failed": 0, "free": True, "onPlan": True}], "code": {"agreed": 2, "compared": 3, "failed": 0}, "stopped": "no money"})
    def cell_page(side):
        """one worker from close by: its parts, its settings, its history"""
        history(t); marks(t); k = 0
        for q in [None, {}, {"cell": "nobody <x>"}, {"cell": " task-intake "}, {"cell": "lead-triage"}, {"cell": "echo"}, {"cell": "gone-worker"}, {"cell": "apprentice"}, {"cell": "human-inbox"}, {"cell": "courier"}, {"cell": "owner-report"}]: k += 1; yield look(t, side, "cell-page", f"c{k}", q, "cell.html")
        yield look(t, side, "cell-page", "c20", None, "cell.html", cell="nurse")
        t.put("out/config/cells/cell-page.json", {"promptChars": 40, "recentRuns": 2}); t.put("out/config/cells/task-intake.json", {"apiKey": "k", "deep": {"password": ["p"], "tokenPolicy": "x"}})
        yield look(t, side, "cell-page", "c21", {"cell": "task-intake"}, "cell.html")
        for state in ("off", "trying", "on"):
            l = json.loads((t.at / "out/learned/task-intake/classify/state.json").read_text()); l["state"] = state; l["tried"] = {"at": ago(DAY), "said": "x", "question": "old", "misses": 5}; t.put("out/learned/task-intake/classify/state.json", l); t.put("out/quarantine.json", [])
            yield look(t, side, "cell-page", f"c-{state}", {"cell": "task-intake"}, "cell.html")
    def overview(side):
        """the first page: what is owed, what was done in a week, who works"""
        history(t); yield look(t, side, "dashboard", "d1", None, "dashboard.html"); yield (t.at / "out/cells/dashboard/state.json").read_text()
        t.put("out/config/organism.json", {"timezone": "America/New_York", "language": "ru", "budget_usd_per_day": None}); yield look(t, side, "dashboard", "d2", {}, "dashboard.html")
        t.put("out/config/organism.json", {"timezone": "Mars/Base"}); yield look(t, side, "dashboard", "d3", {}, "dashboard.html")
        t.put("out/config/cells/echo.json", {"token": "abc"}); yield look(t, side, "dashboard", "d4", {}, "dashboard.html")
    def letter(side):
        """the owner's letter: once a week, with the questions that wait"""
        history(t); mine = "out/config/cells/owner-report.json"; file = t.at / "out/cells/owner-report/memory.json"
        ask = lambda kind, key, body: (t.message("owner-report", "task.human." + kind, key, body), t.run(side, "pump", "owner-report", 1), file.read_text() if file.exists() else "")[1:]; told = lambda x: "\n".join(x)
        t.message("owner-report", "task.ops.report_due", "task.ops.report_due:x0", {}); yield t.run(side, "pump", "owner-report", 1); t.sql("DELETE FROM messages WHERE to_cell = 'owner-report'"); t.put(mine, {"enabled": True})
        for k, (kind, body) in enumerate([("decision_requested", {"id": "q1", "title": "Pay <b>them</b>?"}), ("decision_requested", {"decisionRequest": {"id": "q2"}}), ("decision_requested", {"id": "q1", "title": "again"}), ("decision_requested", {"title": "no id"}), ("decision_requested", {"id": 7}), ("decision_overdue", {"id": "q2"}), ("decision_overdue", {"id": "q2"}), ("decision_requested", {"id": "q3", "title": 5}), ("decided", {"id": "q3", "chose": "x"}), ("decided", {"id": "other"})]): yield told(ask(kind, f"a{k}", body))
        due = lambda key: (t.message("owner-report", "task.ops.report_due", key, {"bucket": "b", "period": "day"}), t.run(side, "pump", "owner-report", 1), file.read_text())[1:]
        yield told(due("r1")); yield told(due("r2")); t.put(mine, {"enabled": True, "every": "day", "to": "me"}); yield told(due("r3"))
        for k, (back, lang, zone) in enumerate([(3 * DAY, "ru", "Asia/Tokyo"), (60 * DAY, "en", "UTC"), (7 * DAY, "ru", "Europe/Riga")]):
            m = json.loads(file.read_text()); m["last"] = {"key": "old", "since": ago(back + DAY), "until": ago(back)}; file.write_text(json.dumps(m)); t.put("out/config/organism.json", {"timezone": zone, "language": lang}); yield told(due(f"s{k}"))
        (t.at / "out/copied.json").unlink(); shutil.rmtree(t.at / "out/receipts"); t.sql("DELETE FROM events", db="events.sqlite"); t.sql("DELETE FROM messages WHERE to_cell <> 'owner-report'")
        m = json.loads(file.read_text()); m.pop("last"); m["questions"] = []; file.write_text(json.dumps(m)); yield told(due("t1"))
    def no_runs(side):
        for c, f in (("runs-page", "runs.html"), ("cell-page", "cell.html"), ("dashboard", "dashboard.html")): yield look(t, side, c, c, {}, f)
    def twin(side, *answers, **more):
        shutil.copytree(here / "genome/twin", t.at / "genome/twin"); t.put("out/config/organism.json", {"effects_allow": ["corpus.egress"], "policy": {"confirmAfter": 2, **more}}); return t.model(side, *answers)
    rows = lambda *r: "\n".join(json.dumps(x, ensure_ascii=False) for x in r)
    said = lambda text, **more: {"ok": True, "output": {"text": text}, **more}
    def beside(side):
        """shadow: the model's answer counts, and the program beside it is judged by it"""
        pairs = [  # what the model says, and what the program says
            (rows({"id": 1, "fit": "keep", "price": {"from": 5}}, {"id": "b", "fit": "Drop  it "}), said(rows({"id": "1.00", "fit": " KEEP", "price": {"from": "5.001"}}, {"id": "B", "fit": "drop it", "why": "x"}))),
            ("```json\n" + rows({"id": "a", "fit": "keep"}, {"id": "b", "fit": "drop"}, {"id": "b2", "fit": "drop"}) + "\n```", said("Here:\n" + rows({"id": "a", "fit": "drop"}, {"id": "c", "fit": "keep"}) + "\n{half")),
            (rows({"id": "a", "price": {"from": 5.0}}), said("")), ("nothing to say", said("nothing either")), (rows(*[{"id": k, "fit": "x" * 30} for k in range(14)]), said(rows(*[{"id": k, "fit": None} for k in range(14)]))),
            (rows({"id": "q", "fit": "drop"}), {"ok": False, "error": "no such rule " * 20}), (rows({"id": "q", "fit": "drop"}), {"ok": True, "askModel": "no rule fits"}), (rows({"id": "q", "fit": "drop"}), {"ok": True, "output": {"records": [{"id": "q", "fit": "drop"}, 5]}, "costUsd": 0.5}),
            (rows({"id": "q"}), {"ok": True, "output": [{"id": "q", "fit": None}]}), (rows({"fit": "keep"}), {"ok": True, "output": {"fit": "keep", "text": "two names"}}), (rows({"id": "q", "fit": [1, {"a": "B"}]}), {"ok": True, "output": {"id": "q", "fit": [1, {"a": "B"}]}})]
        more = twin(side, *[t.say_(a) for a, _ in pairs], t.say_("same"), t.say_("same"), {"out": {"is_error": True, "result": "bad request", "total_cost_usd": 0.01}, "code": 1}, t.say_(" "))
        for k, (_, c) in enumerate(pairs): t.message("twin", "task.test.beside", f"b{k}", {"beside": 1, "text": f"no {k}", "code": c})
        yield t.run(side, "pump", "twin", 20, more=more)
        t.message("twin", "task.test.beside", "c1", {"bare": 1, "text": "x", "code": said("same")}); t.message("twin", "task.test.beside", "c2", {"bare": 1, "text": "x", "code": said("other")}); t.message("twin", "task.test.beside", "c3", {"bare": 1, "text": "x", "code": said("same")}); t.message("twin", "task.test.beside", "c4", {"bare": 1, "text": "x", "code": said("same")}); yield t.run(side, "pump", "twin", 20, more=more)
    def checked(side):
        """canary: the program's answer counts, and the model is asked beside it, until the two part for good"""
        j = lambda fit: json.dumps({"fit": fit}); ok = {"checked": 1, "text": "one", "code": said(j("drop"))}
        more = twin(side, t.say_(j("drop")), t.say_("So: " + j("drop") + " and that is all"), t.say_(j("other")), t.say_(j("keep")), t.say_(j("drop")), {"out": {"is_error": True, "result": "bad request", "total_cost_usd": 0.01}, "code": 1}, t.say_(j("drop")), t.say_(j("drop")), t.say_(j("other")), t.say_(j("other")), t.say_(j("drop")), t.say_(j("x")))
        t.message("twin", "task.test.checked", "broke", {**ok, "code": {"ok": False, "error": "broke"}}); yield t.run(side, "pump", "twin", 1, more=more); t.sql("UPDATE messages SET status = 'done', next_retry_at = 0")
        for k, p in enumerate([ok, ok, {**ok, "text": "dear"}, {**ok, "code": {"ok": True, "askModel": "never seen"}}, {**ok, "text": "its model fails"}, {**ok, "code": {"ok": False, "needsHuman": True, "error": "look"}}, {**ok, "text": "two"}, {**ok, "text": "two"}, ok, {**ok, "code": said(j("x"), costUsd=0.25)}]): t.message("twin", "task.test.checked", f"k{k}", p)
        yield t.run(side, "pump", "twin", 20, more=more)
        for k in range(8): t.message("twin", "task.test.checked", f"s{k}", {"sampled": 1, "text": "s", "code": said("x")})
        yield t.run(side, "pump", "twin", 20, more=twin_again(side, *[t.say_("x")] * 8))
    def twin_again(side, *answers): (t.at / "model.asked").unlink(missing_ok=True); return t.model(side, *answers)
    def unsure(side):
        """a program that is not sure asks for the model; one without a question for it cannot"""
        more = twin(side, t.say_("the model knows"), {"out": {"is_error": True, "result": "bad request"}, "code": 1}, {"out": {"is_error": True, "result": "You have hit your weekly limit · resets 6pm"}, "code": 1}, t.say_("late"))
        ask = {"ok": True, "askModel": "no rule " * 40}
        for k, p in enumerate([{"unsure": 1, "code": ask}, {"unsure": 1, "code": said("sure")}, {"mute": 1, "code": ask}, {"unsure": 1, "code": ask}, {"unsure": 1, "code": ask}]): t.message("twin", "task.test.unsure", f"u{k}", {"text": "t", **p})
        yield t.singly(side, "twin", 5, more)
        t.put("out/quarantine.json", [{"cell": "twin", "step": "unsure", "since": "2026-09-01T00:00:00.000Z", "reason": "seen"}]); t.sql("DELETE FROM events WHERE cell = 'model'", db="events.sqlite")
        t.message("twin", "task.test.unsure", "w1", {"unsure": 1, "text": "t", "code": said("sure")}); yield t.singly(side, "twin", 1, more); t.due()
    def revision(side):
        send = lambda kind, key, **p: t.message("revision-page", "task." + kind, key, p); page = lambda key: look(t, side, "revision-page", key, None, "revision.html"); go = lambda: t.run(side, "pump", "revision-page", 9)
        yield page("r1"); row = lambda k, **m: {"id": f"R{k}", "requirement": f"do <{k}>", "quote": "сделай & \"так\"", **m}
        send("revision.manifested", "m1", version=3, text="Сделай <b>так</b> & \"иначе\"", by="owner's", rows=[row(1), row(2, implicit=True), row(3), row(4)], problems=["line <5>"], redactions=[{"kind": "pass<word>", "count": 2}, {"kind": "key", "count": 1}]); yield go(); yield page("r2")
        send("revision.audited", "a0", version=2, verdicts=[{"id": "R1", "status": "covered"}]); send("human.decided", "h0", id="letter-1", chose="send"); yield go()
        props = [{"kind": "forge", "name": "new-cell", "purpose": "to <do>", "consumes": ["a", "b"], "produces": [], "decision": "revision:3:1", "for": ["R1", "R2"]}, {"kind": "enable", "cell": "lead log&x", "what": "switch it on", "decision": "revision:3:2"}, {"kind": "tune", "cell": "echo", "what": "w", "for": [], "decision": "revision:3:3"}]
        send("revision.audited", "a1", version="3", verdicts=[{"id": "R1", "status": "covered", "why": "it \"is\"", "by": ["echo", "lead log&x"]}, {"id": "R2", "status": "partial", "by": []}, {"id": "R3", "status": "odd<"}, {"id": "R3", "status": "missing", "why": None}], proposals=props, problems=["p"], counts={"covered": 1, "partial": 1, "missing": 1, "proposals": 3, "problems": 2}); send("human.decided", "h1", id="revision:3:1", chose="approve", decidedBy="R & co", decidedAt="2026-09-14T10:20:30.000Z"); send("human.decided", "h2", id="revision:3:2", chose="no", at="2026-09-15"); yield go(); yield page("r3")
        send("revision.manifested", "m2", text=5, rows="none"); yield go(); send("revision.audited", "a2"); yield go(); yield page("r4")
        t.put("out/cells/revision-page/state.json", "{ broken"); yield page("r5"); t.put("out/cells/revision-page/state.json", {"version": 7, "extra": 1, "audit": {"verdicts": [], "proposals": []}}); yield page("r6")
    def may_ask(*cells): t.put("out/config/organism.json", {"effects_allow": ["corpus.egress"]})
    def triage(side):
        """lead-triage: a model judges listings, and a draft in rules judges them beside it"""
        may_ask(); texts = ["Need a WEBSITE for a shop", "Praktikants birojā", "Java programmētājs, tikai klātienē", "We want java - only .NET and 1С here", "Laravel backend, integrācijas", "корректура текста, вычитка", "garden work", "", "datora remonts mājās", "Мобильное приложение для клуба"]
        fresh = [{"id": f"ss-{k}", "source": "ss.lv" if k % 2 else None, "title": ["\u00a0Work offered here ", "x"][k == 7], "url": f"https://example.org/{k}", "body": x, **({"fullText": x + " " + "é𝄞" * 600} if k == 4 else {}), **({"company": "SIA <X>", "schedule": "full"} if k == 2 else {})} for k, x in enumerate(texts)] + [{"id": " "}, {"id": 42, "title": "a number"}, {"id": "done", "title": "x"}, {"id": "over-1", "title": "", "url": "u"}, {"id": "over-2", "title": " Over "}]
        v = lambda k, fit="keep", **m: {"id": f"ss-{k}", "fit": fit, "why": "потому что " + "я" * 220 * (k == 4), "pay": "500 €" if k == 4 else " ", "role": "dev " * 30, **m}
        t.put("out/config/cells/lead-triage.json", {"alreadyAnswered": [" done ", ""], "maxListingsPerRun": 11})
        good = rows(v(0), v(1, "drop"), v(2, "Drop"), v(3, "drop"), v(4, " KEEP "), v(5), v(6, "drop"), v(7, "drop"), v(8, "drop"), v(9), {"id": 42, "fit": "drop", "why": "a number"})
        odd = "Here you are:\n```json\n" + rows(v(0), v(0), v(1, "maybe"), v(2, why="ok"), {"id": "ghost", "fit": "keep", "why": "never sent"}, {"fit": "keep"}) + '\n{"id": "ss-3", half\n```\n' + rows(*[v(k, "drop") for k in (3, 4, 5, 6)])
        more = t.model(side, t.say_(good), t.say_(odd), t.say_("I cannot judge these.\n" + rows(v(0))), t.say_(rows(v(6, "drop"))))
        for k, m in enumerate([{"fresh": fresh, "readAtIso": "2026-09-01T00:00:00Z", "source": "feed"}, {"fresh": fresh[:10], "source": "feed"}, {"fresh": fresh[:6]}, {"fresh": fresh[6:7]}, {"fresh": fresh[12:13]}, {}]): t.message("lead-triage", "task.leads.collected", f"c{k}", m)
        yield t.run(side, "pump", "lead-triage", 20, more=more)
    def letters(side):
        """lead-letter: a model writes, and code looks whether anybody has allowed what the letter claims"""
        may_ask(); kept = lambda k, **m: {"id": f"g-{k}", "title": f"Vajag mājaslapu №{k} " + "ļoti garš nosaukums " * (4 * (k == 2)), "url": f"https://example.org/{k}", "source": "getapro" if k % 2 else "ss.lv", "text": "Web shop with Magento and Power BI", "why": "fits", "role": "web", "pay": "unknown" if k % 2 else "100 €", **m}
        ask = lambda key, *k: t.message("lead-letter", "task.leads.judged", key, {"keep": list(k)})
        more = t.model(side, *[t.say_("never")] * 0, *[])
        ask("n1", kept(1)); yield t.run(side, "pump", "lead-letter", 9, more=more)
        t.put("out/config/cells/lead-letter.json", {"applicant": "Anna Example", "facts": ["12 years of PHP", "Built e-shops, APIs (REST) — Kotlin too"], "stack": ["PHP", "Laravel", "Node.js", "C#", "PostgreSQL"], "styleRules": ["no jokes", "«вы»"], "floorEurPerHour": 40, "maxYears": 12, "undercutBySource": {"getapro": 0.9}, "maxLettersPerRun": 6})
        base = "Labdien! Es uztaisīšu šo darbu ar Laravel un PHP. " * 9; w = lambda k, text="", price=None, **m: {"id": f"g-{k}", "subject": f"Par darbu {k}", "letter": base + text, **({"price": price} if price is not None else {}), **m}
        p = lambda a, b, kind="fixed", basis="20 h × 50 €": {"kind": kind, "marketFrom": a, "marketTo": b, "basis": basis}
        say = lambda *x: t.say_(x[0] if isinstance(x[0], str) else rows(*x))
        answers = [say(w(1, "\\n\\nAr cieņu", p(100, 200)), w(2, " React. Spring is here. I use Spring and Magento.", p(1234, 23456, "Range")), w(3, " I know Kubernetes, kubernetes and AWS; SAFe; a safe start. Python-Flask, flask, Next.js", p(1, 2)), w(4, " 15 years, 12 gadus, 20 лет, 99 yearsold; 30 EUR/hour, 45 € per hour", p(5, 6)), w(5, " Cena 1 500 EUR vai 20 € stundā, 300,5 eiro, 7 € h", p(5, 6)), w(6, " TODO {{x}} [Insert] XXX")),
            t.say_("```json\n" + json.dumps(w(1, price=p("400", 2499.5, "RANGE")), indent=2, ensure_ascii=False) + "\n```\nHere is the \"second: " + json.dumps(w(2, price=p(5, 4))) + " } " + '{"id": broken}' + json.dumps(w(9)) + json.dumps(w(1)) + json.dumps(w(3, price=p(20000, 180000, "range", "короткий расчёт"))) + json.dumps(w(4, price="a lot")) + json.dumps(w(5, price=p(30, 31, basis="short"))) + ' {"id": "g-6", "subject": "cut'),
            say("no json here"), say({"id": "g-1", "subject": "", "letter": "short"}), say({"id": "g-1", "subject": "ab", "letter": "L" * 2100}, {"letter": None}), say(w(1, price=p(900, 1100)), w(2, price=p(99999, 99999)))]
        more = t.model(side, *answers); ask("l1", *[kept(k) for k in range(1, 9)]); ask("l2", *[kept(k) for k in range(1, 7)]); ask("l3", kept(1)); ask("l4", kept(1), *[kept(k) for k in range(2, 9)]); ask("l5", kept(1, text="", pay=None, role=None, source=None, url=None)); ask("l6", kept(1, title="", role="only a role"), kept(2, title=None, role=None)); ask("l7"); ask("l8", {"id": " "}, {"title": "no id"})
        yield t.run(side, "pump", "lead-letter", 20, more=more)
        t.put("out/config/cells/lead-letter.json", {"applicant": " Anna ", "facts": ["x"], "buttons": {"rewrite": "", "send": "go"}, "undercut": 0, "dueHours": 5.5}); ask("z1", kept(2)); yield t.run(side, "pump", "lead-letter", 20, more=t.model(side, say(w(2, " Kafka", p(199, 201))))); ask("z2", kept(2)); yield t.run(side, "pump", "lead-letter", 20, more=t.model(side, say(w(2, "", p(199, 201)))))
    def inbox(side):
        """human-inbox: what is stuck, and the questions with an owner and a deadline"""
        history(t); t.sql("DELETE FROM events WHERE cell = 'human-inbox'", db="events.sqlite"); cell = "human-inbox"
        page = lambda key, **m: look(t, side, cell, key, None, "inbox.html", **m); go = lambda: t.run(side, "pump", cell, 9)
        send = lambda kind, key, **p: t.message(cell, "task." + kind, key, p); asked = lambda key, **p: send("human.decision_requested", key, **p)
        yield page("i1")
        asked("d1", id=" q1 ", title=" Send <it>? ", detail="why & \"how\"", options=["send", "rewrite", "", "drop"], labels={"send": "отправлю", "drop": 5, "x": "y", "rewrite": None}, words_for="rewrite", words_from="Dear <you>", dueHours=5, subject={"listing": 7, "emitOn": {"option": "send", "type": "task.cell.build_requested"}}, askedBy="lead-letter", owner=" R ")
        asked("d1b", id="q1", title="again", options=["a", "b"]); asked("d2", id="q2", title="No owner", options=["yes", "no"], dueHours="soon"); asked("d3", options=["one"], words_for=None); asked("d4", decisionRequest={"id": 9, "title": "nested", "options": [1, 2], "subject": "s", "dueHours": 30}); asked("d6", options=5)
        send("ops.wiring_broken", "w1", cell="nurse", type="task.x.y"); send("ops.wiring_broken", "w2", cell="nurse"); yield go()
        asked("d5", id="late", title="Too late", options=["a", "b"], dueHours=-3, subject=None); yield t.run(side, "pump", cell, 1); t.sql("UPDATE messages SET status = 'done', next_retry_at = 0 WHERE idem_key = 'waits:due:late'"); yield page("i2")
        t.put("out/config/cells/human-inbox.json", {"askAt": "owner", "language": "ru", "timezone": "Europe/Riga", "defaultOwner": "Anna & co", "defaultDueHours": 4, "remindHours": 1.5})
        asked("e1", id="q3", title="С кнопками", detail="две\nстроки", options=["да", "нет"], labels=["a"]); asked("e2", id="q4", title="Своими словами", options=["a", "b"], words_for="b", dueHours=0.5)
        asked("a1", decide={"id": "q1", "chose": "sell"}); asked("a2", decide={"id": "q1", "chose": "rewrite", "text": " "}); asked("a3", decide={"id": "q1", "chose": "send", "who": "Anna"}); asked("a4", decide={"id": "q1", "chose": "drop"}); asked("a5", decide={"id": "nobody", "chose": "x"}); asked("a6", decide={"id": "q4", "chose": "b", "text": " my words "}); asked("a7", decide={"id": "late", "chose": "a", "who": ""}); asked("a8", decide={"id": "wiring:nurse:task.x.y", "chose": "forge"})
        yield go(); code = lambda i, n: hashlib.sha256(i.encode()).hexdigest()[:12] + f":{n}"
        send("comms.answered", "b1", code=code("q3", 1), who="a button"); yield go(); send("comms.answered", "b2", code=code("q3", 0), who="b"); send("comms.answered", "b3", code="0:0", who="b"); send("comms.answered", "b4", code=code("q2", 0)); yield go()
        for k, c in enumerate([{"id": "q1", "didInstead": "drop", "who": "Bob", "why": "it <went> out"}, {"id": "q1", "didInstead": "send"}, {"id": "q1", "didInstead": "x"}, {"id": "9", "didInstead": "1"}, {"id": "zz"}]): asked(f"c{k}", correct=c)
        asked("f1", id="q5", title="Waits", options=["a", "b"], dueHours=9); yield go(); send("human.decision_waits", "n1", id="q5", why="remind"); send("human.decision_waits", "n2", id="q5", why="due"); send("human.decision_waits", "n3", id="q3", why="due"); send("human.decision_waits", "n4", id="gone"); yield go(); yield page("i3")
        store = t.at / "out/cells/human-inbox/decisions.json"; store.write_text(store.read_text().replace('"overdue"', '"open"')); yield page("i4", x=1); t.put("out/config/cells/human-inbox.json", {"askAt": "owner", "timezone": "Mars/Base"}); asked("z1", id="q9", title="zone", options=["a", "b"]); yield t.run(side, "pump", cell, 1); t.sql("UPDATE messages SET status = 'done', next_retry_at = 0 WHERE idem_key = 'z1'")
        t.put("out/config/cells/human-inbox.json", {}); store.write_text("{ broken"); yield re.sub(r"corrupt-\d+", "corrupt-<ms>", page("i5")); [f.rename(f.with_name("decisions.json.corrupt-1")) for f in store.parent.glob("*corrupt-*")]; yield page("i6")
    def office(side):
        """the overview as a small office: switched off as it is shipped"""
        history(t); yield look(t, side, "office", "o1", None, "office.html"); t.put("out/config/cells/office.json", {"enabled": True}); yield look(t, side, "office", "o2", None, "office.html"); t.put("out/config/cells/office.json", {"enabled": True, "dashboardUrl": "/x?a=1&b", "inboxUrl": "/in"}); yield look(t, side, "office", "o3", None, "office.html")
    def sweeps(side):
        """nurse: what has changed since her last round, and which step could become code"""
        history(t); t.sql("DELETE FROM events WHERE cell = 'nurse'", db="events.sqlite"); sweep = lambda key, **c: (t.put("out/config/cells/nurse.json", c), t.message("nurse", "task.ops.sweep_due", key, {}), t.run(side, "pump", "nurse", 1), t.sql("DELETE FROM events WHERE cell = 'nurse'", db="events.sqlite"))[2]
        old = lambda cell, key, status, ms: (t.message(cell, "task.x", key, {}), t.sql("UPDATE messages SET status = ?, created_at = ? WHERE idem_key = ?", status, T0 - ms, key))
        yield sweep("n1"); taught(t); old("echo", "x1", "dead", HOUR); old("courier", "x2", "pending", HOUR); yield sweep("n2", complexityMax=0, onStabilityAlone=True, codifiabilityMin=0.1)
        for k in range(3): old("lead-log", f"y{k}", "pending", MIN); yield sweep(f"n3{k}", stallAfterMinutes=90)
        t.sql("UPDATE messages SET status = 'done' WHERE to_cell != 'nurse'"); t.sql("DELETE FROM events WHERE kind = 'dtc' AND cell = 'courier'", db="events.sqlite"); yield sweep("n4", complexityMax=None, codifiabilityMin=None, rewriteAt=None); old("echo", "x3", "dead", MIN); yield sweep("n5"); yield sweep("n6")
        t.put("out/config/cells/step-smith.json", {"enabled": True}); t.put("out/config/cells/lead-triage.json", {"learned": {"goal": 50, "sample": 5, "every": 3}}); t.put("out/config/cells/task-intake.json", {"learned": {"goal": 50, "sample": 2, "every": 2, "tries": 50}}); yield sweep("n7"); yield sweep("n8", rewriteUsd=0.01, rewriteAt=0.01); old("step-smith", "g1", "pending", MIN); yield sweep("n9")
        t.put("out/cells/nurse/sweeps.json", {"sweep": 41, "cells": {"echo": {"status": "stalled", "deadBaseline": 0, "depthHistory": [0, 1], "commands": {"wiring:old": True, "dtc:gone:S0-x": True, "gathered:first:never:1": True, "complexity": False, "codable:first": True}, "transitionSweeps": [30, 39, 40]}}}); yield sweep("m1", codifiabilityMin=0); t.put("out/cells/nurse/sweeps.json", "{ broken"); yield sweep("m2")
        yield (t.at / "out/cells/nurse/sweeps.json").read_text()
    def ripe(side):
        """nurse: every reason to write code, and every word about a step that could go without its model"""
        lines(t, [step(30 * DAY - k * HOUR, "lead-triage", "judge", f"bad{k}", out=f"b{k}", **{**AI, "executor": "shadow"}, shadowMatched=False) for k in range(50)]); history(t, learned=False); t.sql("DELETE FROM events WHERE cell = 'nurse'", db="events.sqlite"); asks = lambda cell, name: t.run("release", "asks", cell, name); settle = lambda: t.sql("UPDATE messages SET status = 'done' WHERE status = 'pending'")
        def sweep(key, more={}, **c): t.put("out/config/cells/nurse.json", c); t.message("nurse", "task.ops.sweep_due", key, {}); said = t.run(side, "pump", "nurse", 1, more=more); t.sql("DELETE FROM events WHERE cell = 'nurse'", db="events.sqlite"); return said
        def quiet(key, **c):   # nothing is new, so the output holds no time, and its mark can be compared
            t.put("out/config/cells/nurse.json", c); t.message("nurse", "task.ops.sweep_due", key, {}); said = t.run(side, "pump", "nurse", 1); got = [json.loads(b) for (b,) in t.sql("SELECT body FROM events WHERE cell = 'nurse' AND step = 'judge'", db="events.sqlite")]; t.sql("DELETE FROM events WHERE cell = 'nurse'", db="events.sqlite"); return said + str([(b["status"], b["outputHash"]) for b in got])
        own = lambda cell, **l: t.put(f"out/config/cells/{cell}.json", {"enabled": True, "learned": l}); state = lambda cell, name, **l: t.put(f"out/learned/{cell}/{name}/state.json", {"state": "trying", "use": 0, "since": "", "question": asks(cell, name), "versions": [], **l})
        for w in ("step-smith", "step-switch"): t.put(f"out/config/cells/{w}.json", {"enabled": True})
        lines(t, [{"ts": ago(HOUR + k), "kind": "dtc", "code": c, "cell": w, "step": s, "runId": f"z{k}", "signature": g, "freeze": {"executor": "code", "inputHash": g, "costUsd": 0}} for k, (c, w, s, g) in enumerate([("S0-step-failed", "lead-log", "draw", "a"), ("S0-step-failed", "lead-log", "draw", "a"), ("S0-timeout", "lead-triage", "verify", "b"), ("S0-\"odd\"", "task-intake", "classify", "c")])])
        own("lead-triage", goal=50, sample=5, every=3); own("task-intake", goal=50, sample=2, every=2); settle(); yield sweep("r1"); settle(); yield quiet("r2")
        lines(t, [step(20 * MIN - k * MIN, "lead-triage", "judge", f"fine{k}", out=f"f{k}", **{**AI, "executor": "shadow"}, **({"unsure": True} if k == 2 else {"shadowMatched": True})) for k in range(8)]); settle(); yield sweep("r3")
        own("lead-triage", goal=100, sample=7, every=3); settle(); yield sweep("r4"); own("lead-triage", goal=100, sample=14, every=3); settle(); yield sweep("r5")
        state("task-intake", "classify", use=3, tried={"at": ago(5 * DAY), "said": "x", "question": "old", "misses": 9}); settle(); yield sweep("r6")
        mark = asks("lead-triage", "judge")
        for k, misses in enumerate((5, 4)): state("lead-triage", "judge", tried={"at": ago(27 * DAY - k * HOUR), "said": "x", "question": mark, "misses": misses}); own("lead-triage", goal=99, sample=30, every=3); settle(); yield sweep(f"r7{k}"); yield (t.at / "out/cells/nurse/sweeps.json").read_text()
        settle(); yield sweep("r8", rewriteAt=0.9); t.sql("DELETE FROM events WHERE kind = 'dtc' AND cell = 'lead-log'", db="events.sqlite"); settle(); yield sweep("r9", more={"STEM_CELL_BUDGET": "0.01"}); settle(); yield sweep("r10"); settle(); yield quiet("r11")
        yield look(t, side, "cell-page", "c1", {"cell": "lead-triage"}, "cell.html"); yield look(t, side, "cell-page", "c2", {"cell": "task-intake"}, "cell.html")
    return {f.__name__: f for f in (runs, views, cell_page, overview, letter, no_runs, beside, checked, unsure, revision, triage, letters, inbox, office, sweeps, ripe)}
