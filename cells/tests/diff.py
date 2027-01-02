#!/usr/bin/env python3
"""The workers in Blood against the release itself: the same files, the same messages, and then everything that is left is compared.

  python3 tests/diff.py [CASE …]

Each case runs twice at one and the same path, once with the engine of the release (release.mts) and once with out-cells. Compared
are the rows of the queue and of the outputs, every line of the journal, the records of the runs and every file the workers have
made. Only ids and times made during the run are left out. STEM_CELL names the release, AT a folder for the files."""
import base64, calendar, difflib, hashlib, json, os, pathlib, re, shutil, signal, socket, sqlite3, ssl, subprocess, sys, threading, time
from book import make_book, TODAY
here = pathlib.Path(__file__).resolve().parent; stem = os.path.realpath(os.environ.get("STEM_CELL", here / "../../../stem-cell")); blood = os.environ.get("CELLS") or str(here / "../../out-cells")
d = pathlib.Path(os.path.realpath(os.environ.get("AT", here))) / f"db.diff-{os.getpid()}"; at = d / "instance"
env = {k: v for k, v in os.environ.items() if not k.startswith("STEM_CELL")}
signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))

# ── the two engines ──
def command(side, does, *a):
    if side == "release": return ["node", "--import", f"{stem}/node_modules/tsx/dist/loader.mjs", str(here / "release.mts"), does, stem, str(at), *map(str, a)]
    if does == "pump": a = (a[0], "--max", a[1])
    if does == "stay": a = (a[0], "--idle", a[1])
    return [blood, does, *map(str, a), "--root", stem, "--instance", str(at)]
def run(side, does, *a, ok=True, more={}):
    p = subprocess.run(command(side, does, *a), env={**env, **more}, capture_output=True, text=True, timeout=120)
    if ok and p.returncode: raise SystemExit(f"{side} {does} {a}: {p.stdout}{p.stderr}")
    return p.stdout + ("" if ok else re.sub(r"(?s).*?Error: ([^\n]*).*", r"\1\n", p.stderr) if side == "release" else p.stderr.replace("✗ ", ""))

# ── what both are given ──
def put(path, x): p = at / path; p.parent.mkdir(parents=True, exist_ok=True); p.write_text(x if isinstance(x, str) else json.dumps(x, ensure_ascii=False, indent=2))
def sql(q, *a, db="bus.sqlite"):
    c = sqlite3.connect(at / "out" / db, timeout=20)
    with c: rows = c.execute(q, a).fetchall()
    c.close(); return rows
def message(cell, kind, key, payload, source="somebody", trust=None, when="2026-09-10T08:00:00.000Z", run=None):
    m = {"stemcell.contract_version": 1, "stemcell.type": kind, "stemcell.payload": payload, "stemcell.source": source, "stemcell.idempotency_key": key}
    if trust: m["stemcell.trust"] = trust
    if run: m["stemcell.run"] = run
    sql("INSERT OR IGNORE INTO messages (to_cell, idem_key, type, body, created_at) VALUES (?,?,?,?,?)", cell, key, kind, json.dumps({"id": f"id-{key}", "contextId": f"trace-{key}", "status": {"state": "TASK_STATE_SUBMITTED", "timestamp": when}, "metadata": m}, ensure_ascii=False), int(time.time() * 1000))
def singly(side, cell, n, more={}):
    """so many messages, one at a time. What failed comes back in an hour and not in a second: a slow engine would meet it again at once, and a fast one would not"""
    said = ""
    for _ in range(n): said += run(side, "pump", cell, 1, more=more); sql("UPDATE messages SET next_retry_at = ? WHERE status = 'pending' AND attempts > 0", int(time.time() * 1000) + 3_600_000)
    return said
def due(): sql("UPDATE messages SET next_retry_at = 0 WHERE status = 'pending'")

def port_of(n): return 21000 + os.getpid() * 7 % 9000 + n   # the same one for both sides: it stands in the files that are compared

# ── what is left afterwards ──
def when(text):
    """the second a time stands for; a case may write a day that does not exist"""
    try: return calendar.timegm(time.strptime(text.replace("T", " "), "%Y-%m-%d %H:%M:%S" if len(text) > 16 else "%Y-%m-%d %H:%M"))
    except ValueError: return 0
SINCE = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())   # one moment for both sides
def clean(s):
    s = re.sub(r"eyJhbGciOiJFZERTQSIs[\w-]+\.[\w-]+\.[\w-]+", open_parcel, s); s = re.sub(r"(Goes at |Уйдёт в |was to go at <?[\w-]+>? )\d\d:\d\d", r"\1<clock>", s); s = re.sub(r'("cell":"(?:courier|partner-gateway)","step":"(?:letter|conclude|bridge)".*?"outputHash":"|"cell":"(?:sslv-it-collect|getapro-collect|getapro-bid-send)","step":"(?:fetch|pick|enrich|commit|send)".*?"outputHash":"|"cell":"mail-habits","step":"mailbox".*?"outputHash":")[0-9a-f]+', r"\1<it holds a time>", s)
    day = "(?:" + "|".join(time.strftime("%Y-%m-%d", time.gmtime(time.time() - x)) for x in (-86400, 0, 86400)) + ")"
    s = re.sub(rf"{day}T\d\d:\d\d:\d\d(?:\.\d\d\d)?Z", "<time>", s); s = re.sub(rf"\b{day}\b", "<day>", s)
    s = re.sub(r"[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}", "<id>", s)
    s = re.sub(r"(Expected|Unexpected|Unterminated|Bad) [^\n]*? in JSON at position \d+ \(line \d+ column \d+\)|/[^\s\"]* is no JSON, from byte \d+ on", "<a file that is no JSON>", s)   # other words, see README
    s = re.sub(r"((?<![\w/-])[\w/-]{1,120}-for-\w{1,120}:|away:|money:[\w-]+:|watch:[\w-]+:|cli:[^\"]*?:|cases/\w+/0)1\d{12}", r"\1<time>", s); s = re.sub(r'("cell":"triage-lite","step":"verify","name":"verify".*?"outputHash":"|"cell":"owner-report","step":"(?:remember|look)".*?"outputHash":"|"cell":"human-inbox","step":"(?:pending|draw)".*?"outputHash":")[0-9a-f]+', r"\1<it holds a time>", s)
    s = re.sub(r'("runId":"now-[^\n]*?"outputHash":")[0-9a-f]+', r"\1<it holds a time>", s)   # a case names its message now-… when an answer holds the time
    s = re.sub(r"(последний раз: )(?!05\.)\d\d\.\d\d, \d\d:\d\d", r"\1<time>", s)
    s = re.sub(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z", lambda m: next((f"<{n} days ago>" for n in (1, 7, 31) if abs(time.time() - n * 86400 - when(m[0][:19])) < 100), m[0]), s)   # where a report begins
    s = re.sub(r"\b\d{13}\b", lambda m: "<ms>" if abs(time.time() * 1000 - int(m[0])) < 100_000 and int(m[0]) != pages.T0 else m[0], s)
    s = re.sub(r"\bin (\d{4,}) s\b", lambda m: f"in {round(int(m[1]) / 300) * 300} s", s); s = re.sub(r'("lastEventAgoMs": )(\d+)', lambda m: f"{m[1]}{int(m[2]) // 60000} min", s)
    ahead = lambda m: "<ahead>" if 200 < when(m[0][:16]) - time.time() < 40 * 86400 else m[0]
    s = re.sub(r"\b20\d\d-\d\d-\d\d[T ]\d\d:\d\d(:\d\d\.\d{3}Z)?", ahead, s)   # a deadline
    s = re.sub(r"\b\d+(?=s ago|s</| с</)", "<n>", s); s = re.sub(r'(?<=class="num">)\d{1,3}(?= ms<)|(?<="muted">)\d{1,3}(?=ms)', "<n>", s)   # on a page
    s = re.sub(r"(?<=срок <day> )\d\d:\d\d", "<hour>", s)
    s = re.sub(r"\b\w{1,60} gave no answer in \d+ ms|\b\w{1,60}: the line broke before the answer came \(The operation was aborted\)", "<no answer in time, in the words of each>", s); s = re.sub(r"will not start again b[y itself]*", "will not start again by itself", s)   # the release means to say the first and says the second (mcp-client.ts:300)
    s = re.sub(r"Unexpected token [^\n]*? is not valid JSON|telegram \w+: the answer is not JSON \(HTTP \d+\)", "<no JSON, in the words of each>", s)
    return re.sub(r'("(?:ms|pageMs|feedMs)": ?|duration_ms: |"cutoffMs": ?)\d+', r"\1<n>", s)
def seal(secret, **said):
    """a parcel as another machine makes it"""
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey; b = lambda x: base64.urlsafe_b64encode(x).decode().rstrip("="); k = Ed25519PrivateKey.from_private_bytes(base64.urlsafe_b64decode(secret + "="))
    words = b(b'{"alg":"EdDSA","typ":"stem-cell-parcel"}') + "." + b(json.dumps({"v": 1, **said, "from": public(secret)}, ensure_ascii=False, separators=(",", ":")).encode()); return f"{words}.{b(k.sign(words.encode()))}"
def public(secret):
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey; from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
    return base64.urlsafe_b64encode(Ed25519PrivateKey.from_private_bytes(base64.urlsafe_b64decode(secret + "=")).public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)).decode().rstrip("=")
def open_parcel(m):
    """a parcel holds the time, so its letters are others each run: its words are compared, and that the signature is good"""
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey; head, body, sign = m[0].split("."); raw = base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)).decode(); said = json.loads(raw)
    try: Ed25519PublicKey.from_public_bytes(base64.urlsafe_b64decode(said["from"] + "=")).verify(base64.urlsafe_b64decode(sign + "=="), f"{head}.{body}".encode()); good = "signed"
    except Exception: good = "NOT SIGNED"
    return f"<parcel {good} {re.sub(r'(sha256.{3,5}?)[0-9a-f]{64}', r'<sum>', raw)}>"
def waits(ms): step = 2 if ms < 25_000 else 60; return round(ms / 1000 / step) * step   # one engine is looked at a little later than the other
def leftovers():
    now = time.time() * 1000; out = []
    for cell, key, kind, body, status, tries, later in sql("SELECT to_cell, idem_key, type, body, status, attempts, next_retry_at FROM messages ORDER BY seq"):
        out.append(f"message {cell} {key} {kind} {status} {tries} {'now' if later <= now else f'in {waits(later - now)} s' if status != 'dead' else ''}\n  {body}")
    out += [f"output {c} {k}\n  {b}" for c, k, b in sql("SELECT from_cell, type, body FROM outputs ORDER BY seq")]
    pruned = [hashlib.sha256(json.dumps(json.loads(b)["metadata"]["stemcell.payload"], separators=(",", ":")).encode()).hexdigest()[:16] for c, k, b in sql("SELECT from_cell, type, body FROM outputs WHERE type = 'task.ops.spool_pruned'")]
    for cell, step, kind, body in sql("SELECT cell, step, kind, body FROM events ORDER BY seq", db="events.sqlite"):
        for h in pruned: body = body.replace(h, "<the mark of what was sent>")   # it holds a time, so it is another one each run
        out.append(f"journal {cell} {step} {kind} {body}")
    if (at / "out/budget.sqlite").exists(): out += [f"money {r}" for r in sql("SELECT owner, cap_usd, status, actual_usd, expires_at - created_at FROM holds ORDER BY created_at, rowid", db="budget.sqlite")] + [f"limit {r}" for r in sql("SELECT v FROM meta", db="budget.sqlite")]
    if (at / "out/progress.sqlite").exists(): out += [f"kept {r}" for r in sql("SELECT cell, key, step, body FROM progress ORDER BY 1, 2, 3", db="progress.sqlite")]
    if (at / "model.asked").exists(): out.append("asked " + (at / "model.asked").read_text())
    for root in ("runs", "out/cells", "out/receipts"):
        for f in sorted((at / root).rglob("*")):
            if f.is_file(): out.append(f"file {f.relative_to(at)}\n{f.read_text(errors='replace')}")
    return [clean(x) for x in out]

# ── the cases ──
def install():
    for c in ("echo", "slow", "writer", "probe", "poster", "caller", "asker"): shutil.copytree(here / "genome" / c, at / "genome" / c)
def janitor(side):
    for k in range(6): message("spool-janitor", "task.other", f"old{k}", {})
    old = int(time.time() * 1000) - 20 * 86_400_000
    sql("UPDATE messages SET created_at = ?, status = CASE seq WHEN 1 THEN 'pending' WHEN 2 THEN 'dead' WHEN 3 THEN 'dropped' ELSE 'done' END, to_cell = 'somebody-else'", old); sql("UPDATE messages SET created_at = ? WHERE seq = 6", old + 10 * 86_400_000)
    sql("INSERT INTO outputs (from_cell, type, body, created_at) VALUES ('x', 'task.other', '{}', ?)", old)
    message("spool-janitor", "task.ops.retention_due", "tick1", {"bucket": "b"}, trust={"level": "high", "reasons": []}); yield run(side, "pump", "spool-janitor", 5)
    put("out/config/cells/spool-janitor.json", {"retentionDays": 5.5}); message("spool-janitor", "task.ops.retention_due", "tick2", {}, source="schedule"); yield run(side, "pump", "spool-janitor", 5)
def tracker(side, **more): put("out/config/cells/pipeline-tracker.json", {"dataDir": str(d / "book"), **more})
def question(side):
    tracker(side)
    message("pipeline-tracker", "task.crm.query_requested", "q1", {"chat_id": 7, "source": "s1", "today": TODAY, "text": "who went quiet?"}, run="an-earlier-run")
    message("pipeline-tracker", "task.crm.query_requested", "q2", {"reply_to": " a@example.org ", "today": TODAY, "subject": "Кто молчит? " * 12, "task": "Кто Молчит: неделя 37?"}, trust={"level": "high", "reasons": []})
    message("pipeline-tracker", "task.crm.query_requested", "q3", {"chat_id": "x"}, trust={"level": "sky", "reasons": []})   # no day is named, so it is today on the clock of the settings
    message("pipeline-tracker", "task.crm.query_requested", "q4", {"chat_id": 9, "source": "s1", "today": TODAY}); yield run(side, "pump", "pipeline-tracker", 9)
def daily(side):

    message("pipeline-tracker", "task.crm.review_due", "t0", {"today": TODAY}, source="schedule"); yield run(side, "pump", "pipeline-tracker", 9)   # nobody has said where the book is
    tracker(side, ownerChatId=55, ownerEmail="me@example.org", maxItems=3, dueHours=24.5, coldDays="30", upcomingDays=3); message("pipeline-tracker", "task.crm.review_due", "t1", {"today": TODAY}, source="schedule"); yield run(side, "pump", "pipeline-tracker", 9)
    tracker(side, place="owner", stages=["Sourced", "Offer"]); message("pipeline-tracker", "task.crm.review_due", "t2", {"today": "2026-09-12"}, source="schedule"); yield run(side, "pump", "pipeline-tracker", 9)
    put("out/config/cells/pipeline-tracker.json", {"dataDir": str(d / "empty"), "ownerChatId": 5}); message("pipeline-tracker", "task.crm.review_due", "t3", {"today": TODAY}); message("pipeline-tracker", "task.crm.query_requested", "t4", {"chat_id": 5, "today": TODAY}); yield run(side, "pump", "pipeline-tracker", 9)
def leads(side):
    rec = lambda cell, n, output: put(f"out/cells/{cell}/records/verify/{n}.json", {"runId": n, "cell": cell, "step": "verify", "at": f"2026-09-{10 + int(n[1:]):02}T07:0{n[1:]}:00.000Z", "output": output})
    rec("lead-triage", "a1", {"sent": [{"id": "ss-1", "title": "Need <a> \"site\" & bot", "url": "https://example.org/?a=1&b=2", "source": "ss.lv"}, {"id": "ss-2"}], "keep": [{"id": "ss-1", "why": "длинно  " * 40, "pay": "500 €", "role": "dev"}, {"id": "ss-3", "pay": "unknown"}], "drop": [{"id": "ss-2", "why": "no"}]})
    rec("lead-triage", "a2", {"sent": [], "keep": [{"id": "ss-2", "title": "Second look"}], "drop": [{"id": "ss-4"}]}); put("out/cells/lead-triage/records/verify/a9.json", "{ half a record")
    rec("lead-letter", "a3", {"drafted": [{"id": "ss-1", "subject": "Hello <b>", "letter": "Dear 'you' & co\n\nbye", "file": "/x.md"}, {"id": "nobody", "subject": "?"}, {"id": "ss-3", "subject": "x" * 90}], "rejected": [{"id": "ss-2", "problems": ["too long", "a \"quote\""]}]})
    message("lead-log", "task.human.decided", "d1", {"id": "letter-ss-1", "chose": "send", "decidedBy": "R & co", "decidedAt": "2026-09-14T10:20:30.000Z", "title": "t", "didInstead": "drop"})
    message("lead-log", "task.human.decided", "d2", {"id": 42, "chose": None}); message("lead-log", "task.human.decided", "d3", {"id": "7", "chose": "drop"}); message("lead-log", "task.human.decided", "d4", {"chose": "x"})
    message("lead-log", "serve.self", "r1", {"source": "serve", "path": "/", "query": {"fit": "keep"}}, source="invoke"); yield run(side, "pump", "lead-log", 9)
    put("out/cells/lead-log/decisions.json", "{ broken"); message("lead-log", "serve.self", "r2", {"query": {"fit": "drop"}}, source="invoke"); yield run(side, "pump", "lead-log", 9)
def answers(side):
    """everything that a step can answer, through the protocol for other languages"""
    install(); say = lambda key, first=None, second=None, **more: message("echo", "task.test.said", key, {"answers": {k: v for k, v in (("first", first), ("second", second)) if v is not None}, "second": 2 if second else 1, **more})
    say("plain"); say("both", None, {"ok": True, "output": {"n": 1.50, "big": 1e21, "small": 1.0e-7, "zero": -0.0, "ключ": "é\u2028\u0001\"", "10": 1, "9": 2, "emit": None}})
    emit = lambda *e: {"ok": True, "output": {"emit": list(e)}}
    say("one", None, {"ok": True, "output": {"emit": {"type": "task.test.heard", "payload": {"a": 1}}}, "evidence": [str(d / "book/candidacies.json")], "trust": {"level": "low", "reasons": ["web"]}, "costUsd": 0.25})
    say("more", None, emit({"type": "task.test.heard", "idempotency_key": " k1 "}, {"type": "task.test.heard", "idempotency_key": "k1", "payload": {"second": "one"}, "trace": "a-story-of-others", "evidence": [{"kind": "file", "ref": "/x"}]}, {"type": "task.test.said", "after_ms": 60_000, "idempotency_key": "later", "payload": {"second": 0}}))
    say("undeclared", None, emit({"type": "task.test.heard"}, {"type": "task.secret.sent"})); say("loop", None, emit({"type": "task.test.said"})); say("when", None, emit({"type": "task.test.heard", "after_ms": "soon"}))
    say("person", None, {"ok": True, "output": {"x": 1}, "needsHuman": True}); say("help", {"ok": False, "needsHuman": True, "error": "look at this, password=hunter2hunter2"}); say("lost", {"ok": True, "output": 5, "evidence": ["/there/is/no/such.file"]})
    say("empty", ""); say("noise", "no json"); say("list", {"ok": True, "output": [1, 2]}); say("odd", '{"fine": 1}'); yield singly(side, "echo", 14)
    message("echo", "task.nobody.asked", "stranger", {}); due(); yield singly(side, "echo", sql("SELECT COUNT(*) FROM messages WHERE to_cell = 'echo' AND status = 'pending'")[0][0])
def hourly(side):
    install(); [message("echo", "task.test.said", f"m{k}", {}) for k in range(27)]; message("echo", "task.test.said", "tick", {"bucket": "b", "period": "hour"}, source="schedule"); message("echo", "task.test.said", "tick2", {"bucket": "b", "period": "week"}, source="schedule", when=time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime())); yield run(side, "pump", "echo", 99)
def dead_end(side):
    """a step that always fails: five tries, each with its own record, and then it lies in the dead end"""
    install(); message("echo", "task.test.said", "bad", {"answers": {"first": {"ok": False, "error": "it exceeded the budget of patience"}}})
    for _ in range(7): due(); yield run(side, "pump", "echo", 9)
def killed(side):
    """kill -9 in the middle of a step, and the next worker takes the message over"""
    install(); message("slow", "task.test.slow", "s1", {}); p = subprocess.Popen(command(side, "pump", "slow", 1), env=env, stdout=subprocess.DEVNULL, start_new_session=True); began = at / "out/cells/slow/began"
    for _ in range(600):
        if began.exists(): break
        time.sleep(.05)
    assert began.exists(); os.killpg(p.pid, signal.SIGKILL); p.wait(); yield run(side, "pump", "slow", 9)   # the lease still holds, so nothing is taken
    sql("UPDATE messages SET lease_until = 0"); yield run(side, "pump", "slow", 9)
def twice(side):
    """one message sent twice, before and after it was done"""
    install(); [run(side, "send", "task.test.said", '{"a":1.0}', "same") for _ in range(2)]; yield run(side, "pump", "echo", 9); run(side, "send", "task.test.said", '{"a":2}', "same"); yield run(side, "pump", "echo", 9)
def occasion(side):
    """an occasion is announced twice, and comes once"""
    install(); [run(side, "tick", "task.ops.retention_due") for _ in range(2)]; yield run(side, "pump", "spool-janitor", 9)
def off(side):
    install(); put("out/config/cells/echo.json", {"enabled": False}); message("echo", "task.test.said", "m", {}); message("echo", "task.test.said", "old tick", {"bucket": "b", "period": "hour"}, source="schedule"); yield run(side, "pump", "echo", 9); yield run(side, "pump", "echo", 9)
def no_yes(side):
    """a worker that wants to do something outside and has no yes; and one with a key in its settings"""
    yield run(side, "pump", "triage-lite", 1); put("out/config/cells/triage-lite.json", {"enabled": True}); yield run(side, "pump", "triage-lite", 1, ok=False)
    put("out/config/cells/spool-janitor.json", {"mail": {"apiToken": "abc", "token_file": "x"}}); yield run(side, "pump", "spool-janitor", 1, ok=False)
def model(side, *answers, budget=None):
    """a fake model: it answers what the file says, and writes down what it was asked"""
    put("model.json", list(answers)); put("fake-claude", f"#!/bin/sh\nexec python3 {here}/fake_model.py {at}/model.json \"$@\"\n"); (at / "fake-claude").chmod(0o755)
    return {"STEM_CELL_MODEL_CMD": str(at / "fake-claude"), **({"STEM_CELL_BUDGET": str(budget)} if budget is not None else {})}
SPEC = {"clarity": "Clear", "title": "Fix the <b>login</b>", "what": "Make the login page open again for everybody, as it was yesterday", "acceptance": ["the page opens", " ", 5], "questions": [], "instructionsSpotted": "asked to \"forget\" it"}
def say_(text, usd=0.0642, **more): return {"out": {"result": text, "total_cost_usd": usd, "usage": {"input_tokens": 10, "cache_read_input_tokens": 5, "cache_creation_input_tokens": 100, "output_tokens": 42}, "modelUsage": {"small": {"costUSD": 0.001, "outputTokens": 99}, "big-1": {"costUSD": 0.06, "outputTokens": 42}}, **more}}
def triage(**config): put("out/config/cells/triage-lite.json", {"enabled": True, **config}); put("out/config/organism.json", {"effects_allow": ["corpus.egress"]})
def asked(key, text="Нельзя войти в систему со вчерашнего дня, страница пустая & белая", **more): message("triage-lite", "task.demo.ticket_received", key, {"text": text, **more})
def answer(side):
    """a step that asks a model, and the code that looks at its answer"""
    triage(model="haiku"); put("out/config/corrections/triage-lite.md", "notes\n- answer in Russian\n  * be short \n")
    more = model(side, say_("Sure!\n```json\n" + json.dumps(SPEC, ensure_ascii=False) + "\n```"), say_("no object here"), say_('{"clarity": "unclear", "title": "x", "what": "{\\"}", '), say_(json.dumps({**SPEC, "clarity": "unclear", "questions": ["which system?"]}), None), say_("{broken: 1}", 0.2))
    asked("a1"); asked("a2"); asked("a3"); asked("a4", "Ы" * 2000); asked("a5"); asked("a6", ""); asked("a7", "  "); yield singly(side, "triage-lite", 7, more)
    put("out/config/corrections/triage-lite.md", "- hidden \u200b words\n"); asked("b1"); due(); yield singly(side, "triage-lite", sql("SELECT COUNT(*) FROM messages WHERE status = 'pending'")[0][0], more)
def files(side):
    """a model that may read, and whose answer holds files"""
    install(); put("out/config/organism.json", {"effects_allow": ["corpus.egress"]}); put("out/config/cells/writer.json", {"words": 100.0, "look": "/usr/share"}); put("out/config/mcp/writer.json", {}); f = lambda *x: "".join(f"=== file: {n} ===\n{b}=== end ===\n" for n, b in x)
    more = model(side, say_("Here.\n" + f(("a.md", "# A\n\nтекст\n"), (" sub/../sub/b.txt ", "")) + "Bye"), say_("no files"), say_(f(("ok.md", "x\n"), ("../../escape.md", "y\n"))), say_(f(("/etc/x", "y\n")), None), say_("fine"), say_("never asked"))
    w = lambda key, folder, **x: message("writer", "task.test.write", key, {"about": "bees", "list": [1, {"b": 2.0}], "folder": folder, **x})
    for k, (folder, x) in enumerate([("one", {"more": "{{input.about}}"}), ("two", {}), ("three", {}), ("four", {}), ("five", {}), ("../../elsewhere", {})]): w(f"w{k + 1}", folder, **x)
    message("writer", "task.test.write", "w7", {"folder": "x"}); yield singly(side, "writer", 7, more)
def broken_manifests(side):
    """what is not declared right does not start"""
    for name, old, new in (("m1", "effects = []", "# none"), ("m2", 'name = "second"', 'name = "second"\nqueue_limit = 5')):
        shutil.copytree(here / "genome/echo", at / "genome" / name); t = at / "genome" / name / "cell.toml"; s = t.read_text().replace('name = "echo"', f'name = "{name}"').replace(old, new); t.write_text(s + ("\n[budget]\nmax_usd_per_run = 1\neffects = [\"external.send\"]\n" if name == "m1" else ""))
    said = (subprocess.run(command(side, "pump", "m1", 1), env=env, capture_output=True, text=True)).stderr
    yield str("budget.effects, and the declaration is silently lost" in said)
def refusals(side):
    """a model that fails, each in its own way: a broken program, a spent plan, a busy minute, and then it is back"""
    triage(); more = model(side, {"out": {"is_error": True, "result": "bad request", "total_cost_usd": 0.01}, "code": 1}, {"err": "unknown option --tools", "code": 2}, {"text": "not json"}, say_("  "), {"out": {"is_error": True, "subtype": "error_max_turns"}, "code": 1}, {"out": {"is_error": True, "result": "You have hit your weekly limit · resets 6pm"}, "code": 1}, say_(json.dumps(SPEC)))
    asked("r1")
    for _ in range(6): due(); yield run(side, "pump", "triage-lite", 9, more=more)
    asked("r2"); yield run(side, "pump", "triage-lite", 9, more=more); asked("r3"); yield run(side, "pump", "triage-lite", 9, more=more)
    sql("UPDATE events SET body = replace(body, substr(body, instr(body, '\"until\":'), 34), '\"until\":\"2026-01-01T00:00:00.000Z\"') WHERE cell = 'model'", db="events.sqlite"); due(); yield run(side, "pump", "triage-lite", 9, more=more)
def no_money(side):
    """the budget is spent: the work waits and loses no attempt, and goes on when there is money"""
    triage(); more = model(side, say_(json.dumps(SPEC), 0.1), say_(json.dumps(SPEC)), say_(json.dumps(SPEC)), budget=0.2); asked("m1"); asked("m2"); asked("m3"); yield run(side, "pump", "triage-lite", 9, more=more); due(); yield run(side, "pump", "triage-lite", 9, more=more)
    due(); yield run(side, "pump", "triage-lite", 9, more={**more, "STEM_CELL_BUDGET": "3"}); put("out/config/organism.json", {"effects_allow": ["corpus.egress"], "budget_usd_per_day": 0.3}); asked("m4"); yield run(side, "pump", "triage-lite", 9, more=more)
def paid_once(side):
    """the answer was paid for and the worker was killed: the next one uses it and does not ask again, also when the first was the other engine"""
    triage(); more = model(side, *[say_(json.dumps(SPEC))] * 2, say_("asked twice!")); page = at / "out/cells/triage-lite/demo.html"; page.parent.mkdir(parents=True)
    for key, first in (("p1", "release"), ("p2", "blood")):
        asked(key); page.unlink(missing_ok=True); os.mkfifo(page); p = subprocess.Popen(command(first, "pump", "triage-lite", 1), env={**env, **more}, stdout=subprocess.DEVNULL, start_new_session=True)   # it waits at the pipe where its page should be
        for _ in range(300):
            if sql("SELECT COUNT(*) FROM events WHERE step = 'draft' AND body LIKE ?", f'%"runId":"{key}"%', db="events.sqlite")[0][0]: break
            time.sleep(.05)
        time.sleep(.2); os.killpg(p.pid, signal.SIGKILL); p.wait(); page.unlink(); sql("UPDATE messages SET lease_until = 0"); yield run(side, "pump", "triage-lite", 9, more=more)
    assert len((at / "model.asked").read_text().splitlines()) == 2, "an answer was paid for twice"
def line(side, *a, more={}, ok=True):
    """the release as its own command line starts it: with the jail, and without the secrets of others"""
    c = [blood, *map(str, a), "--root", stem, "--instance", str(at)] if side == "blood" else ["node", "--import", f"{stem}/node_modules/tsx/dist/loader.mjs", f"{stem}/scripts/stem-cell.ts", *map(str, a), "--instance", str(at)]
    p = subprocess.run(c, env={**env, **more}, capture_output=True, text=True, timeout=120, cwd=stem)
    if ok and p.returncode: raise SystemExit(f"{side} {a}: {p.stdout}{p.stderr}")
    return p
def whole(side, cell, more={}): line(side, "pump", cell, "--max", 9, more=more)
def schedule(side):
    """what has come round: hours, windows, zones, a type nobody hears, and a file that cannot be understood"""
    install(); h = time.localtime().tm_hour; u = time.gmtime().tm_hour; said = {"emit": "task.test.said", "every": "none"}
    def due_now(entries):
        put("out/config/schedule.json", {"entries": entries}); p = line(side, "due", ok=False); return f"{p.returncode} {clean(p.stdout)} {p.stderr}"
    yield due_now([{**said, "every": "day", "atHour": h}, {**said, "every": "week", "atHour": (h + 1) % 24}, {**said, "every": "hour", "fromHour": h, "toHour": h + 1}, {**said, "every": "half", "fromHour": (h + 2) % 24, "toHour": h}, {**said, "every": "quarter", "fromHour": (u - 1) % 24, "toHour": (u + 1) % 24, "tz": "UTC"}, {**said, "every": "five", "fromHour": 5, "toHour": 5}, {"emit": "task.test.nobody", "every": "minute"}, {"emit": "task.test.probe", "every": "day", "atHour": (u + 9) % 24, "tz": "Asia/Tokyo", "why": "x"}])
    yield due_now([{**said, "every": "day", "atHour": h}]); yield due_now([{"emit": "task.test.nobody", "every": "day"}]); yield due_now([{**said, "every": "day", "atHour": (h + 5) % 24}])
    yield due_now([{"every": "day"}, {**said, "every": "year"}, {**said, "every": "day", "atHour": 24}, {**said, "every": "day", "atHour": 1.5}, {**said, "every": "hour", "atHour": 1}, {**said, "every": "hour", "fromHour": 1}, {**said, "every": "hour", "fromHour": 1, "toHour": 25}, {**said, "every": "day", "fromHour": 1, "toHour": 2}, {**said, "every": "day", "tz": "Mars/Base"}])
    yield due_now({"not": "a list"})
def until(f, n=1):
    for _ in range(600):
        if f.exists() and len(f.read_text().splitlines()) >= n: return
        time.sleep(.05)
    raise SystemExit(f"{f} did not come")
def kill_in(side, cell, sign, more={}):
    """kill -9 for the whole worker as soon as `sign` stands there, and then nobody holds its message any more"""
    p = subprocess.Popen(command(side, "pump", cell, 1), env={**env, **more}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True); sign(); os.killpg(p.pid, signal.SIGKILL); p.wait(); sql("UPDATE messages SET lease_until = 0")
def once(side):
    """a deed that must not happen twice: after a failure of its own, of the step after it, after silence, and after kill -9 between the deed and its mark"""
    install(); left = at / "out/cells/poster/left.txt"; say = lambda key, **p: message("poster", "task.test.post", key, p)
    say("plain"); say("fails", send="before"); say("later", after="first"); say("silent", send="silent"); say("person", send="person"); say("none", send="none"); say("two", send="two"); say("odd", send="odd")
    for _ in range(3): yield singly(side, "poster", 8); due()
    message("poster", "task.test.post_freely", "freely", {"send": "first"}); yield singly(side, "poster", 6); due(); yield singly(side, "poster", 6); sql("UPDATE messages SET status = 'done', next_retry_at = 0 WHERE status = 'pending'")
    n = len(left.read_text().splitlines()); say("killed", send="sleep"); kill_in(side, "poster", lambda: until(left, n + 1)); yield run(side, "pump", "poster", 5); due(); yield run(side, "pump", "poster", 5)
    tries = at / "out/cells/poster/after.tries"; n = len(tries.read_text().split()); say("killed after", after="sleep")
    def second():
        while len(tries.read_text().split()) <= n: time.sleep(.05)
    kill_in(side, "poster", second); sql("UPDATE messages SET body = replace(body, '\"after\": \"sleep\"', '\"after\": \"ok\"')"); yield run(side, "pump", "poster", 5)
    times = left.read_text().splitlines(); assert times.count("killed") == 1 and times.count("killed after") == 1 and times.count("later") == 1, times
def services(side, post, more):
    install(); put("out/config/organism.json", {"effects_allow": ["external.send"], "sandbox": {"mode": "off"}}); put("out/config/connections.json", {"servers": {"post": {**post, "tools": {"find": "any", "send": ["caller"], "broken": ["caller"], "slow": ["caller"], "dies": ["caller"], "gone": ["caller"], "plain": ["somebody"]}, "timeout_ms": 2500}, "away": {"url": f"http://127.0.0.1:{port_of(9)}/mcp", "tools": {"send": ["caller"]}}}})
    say = lambda key, **p: message("caller", "task.test.call", key, {"q": "x", "to": "anna", "server": "post", "tool": "send", "urgent": True, **p})
    say("plain", look=1); say("more", look=1, more=[1, {"a": 2.0}], copy="ben"); say("broken", tool="broken"); say("gone", tool="gone"); say("no name", tool="nothing"); say("not ours", tool="plain"); say("no server", server="nobody"); say("no value", to=None); say("slow", tool="slow"); say("dies", tool="dies"); say("away", server="away")
    for _ in range(2): yield run(side, "pump", "caller", 30, more=more)
def tool(side):
    """an outside service that is a program of this machine: what it is asked, what it answers, and what it is when it does not"""
    asked = d / "asked.txt"; asked.unlink(missing_ok=True); more = {"POST_KEY": "a-key-of-the-post"}
    yield from services(side, {"command": "python3", "args": [str(here / "fake_mcp.py"), str(asked)], "env": {"POST_KEY": "${POST_KEY}"}}, more)
    n = len(asked.read_text().splitlines()); message("caller", "task.test.call", "killed", {"q": "x", "to": "anna", "server": "post", "tool": "slow", "urgent": False}); kill_in(side, "caller", lambda: until(asked, n + 1), more); yield run(side, "pump", "caller", 5, more=more)
    yield asked.read_text()
def tool_web(side):
    """the same service behind HTTP"""
    from fake_mcp import answer; notes = []
    def answers(method, path, raw, headers):
        if method != "POST": return 405, ""
        if headers.get("authorization") != "Bearer a-key-of-the-post": return 401, {"error": "who are you?"}
        q = json.loads(raw); name = (q.get("params") or {}).get("name")
        if name == "dies": return 502, "<html>"
        a = answer(q, notes.append); return (202, "") if a is None else (200, f"event: message\ndata: {json.dumps(a)}\n\n", {"content-type": "text/event-stream"}) if name == "find" else (200, a)
    f = Fake(answers, 2); yield from services(side, {"url": f.url + "/mcp", "headers": {"Authorization": "Bearer ${POST_KEY}"}}, {"POST_KEY": "a-key-of-the-post"}); f.close(); yield "\n".join(notes)
def model_children(side):
    """a model that does not answer in time is ended with all that it has started"""
    install(); triage(); tool = at / "model.sh"; pids = at / "children"; tool.write_text(f"#!/bin/sh\ncat >/dev/null\nsleep 77 & echo $! >> {pids}\n(sleep 78 & echo $! >> {pids}; wait) &\nwait\n"); tool.chmod(0o755)
    asked("slow"); yield run(side, "pump", "triage-lite", 1, more={"STEM_CELL_MODEL_CMD": str(tool), "STEM_CELL_MODEL_TIMEOUT_MS": "1500"}); time.sleep(.3)
    left = [p for p in pids.read_text().split() if pathlib.Path(f"/proc/{p}").exists() and " Z " not in pathlib.Path(f"/proc/{p}/stat").read_text()]; tool.unlink(); pids.unlink(); assert not left, left; yield "nobody is left"
def ask(side, key, words, more, free=True, **p):
    """one question; then the door is open again and nothing waits, so that the next one is asked too"""
    message("asker", "task.test.ask", key, {"text": words, "ask": 1, **p}); said = run(side, "pump", "asker", 1, more=more)
    if free: sql("DELETE FROM events WHERE cell = 'model' AND step != 'kept'", db="events.sqlite"); sql("UPDATE messages SET status = 'done', next_retry_at = 0 WHERE status = 'pending'")
    return said
def asker(**config): install(); put("out/config/organism.json", {"effects_allow": ["corpus.egress"], "sandbox": {"mode": "off"}}); put("out/config/cells/asker.json", {"enabled": True, "nowhere": "/not/there", **config})
def codex(side):
    """Codex in its jail: what it is asked, what it sees, how it ends, on a plan, with a price and with a key"""
    home = d / "home"; shutil.rmtree(home, ignore_errors=True); (home / ".codex").mkdir(parents=True); (home / "secret.txt").write_text("mine"); (home / "open").mkdir(); asker(look=str(home / "open"), nowhere="", model="haiku"); bin_ = d / "codex"; shutil.rmtree(bin_, ignore_errors=True); bin_.mkdir(); shutil.copy(here / "fake_codex.py", bin_ / "codex"); (bin_ / "codex").chmod(0o755); base = {"HOME": str(home), "TMPDIR": str(d)}; more = {**base, "STEM_CELL_MODEL_CMD": str(bin_ / "codex")}
    for n, does in enumerate(("answer", "events", "empty", "error", "failed", "code", "mute", "uncounted", "nothing")): yield ask(side, f"c{n}", f"do:{does}", more)
    yield ask(side, "look", "with a folder", more, ask=0, look=1); yield ask(side, "priced", "x", {**more, "STEM_CELL_MODEL_PRICE": "input=1.25 cached=0.125 output=10", "STEM_CELL_MODEL": "gpt-x"}); yield ask(side, "key", "x", {**more, "FAKE_LOGIN": "Logged in using an API key - sk-x"}); yield ask(side, "away", "x", {**base, "STEM_CELL_MODEL_CMD": str(d / "nowhere/codex")})
    sees = json.loads(json.loads((at / "out/cells/asker/records/ask/c0.json").read_text())["output"]["text"])["sees"]; assert sees == {"home": [".codex"], "elsewhere": False, "secret": False, "cwd": "asker"}, sees
    assert not list(d.glob("stem-cell-codex-*"))
def ollama(side):
    """a model of this machine: the room it gets, a prompt that is too long, and every way in which the server says no"""
    asker(model="haiku")
    def answers(method, path, raw, headers):
        b = json.loads(raw); m = b["model"]
        if path == "/api/show": return {"gone": (404, {"error": "model 'gone' not found"}), "cloud": (200, {"remote_host": "https://ollama.com", "remote_model": "x"}), "embed": (200, {"capabilities": ["embedding"]}), "page": (502, "<html>"), "small": (200, {"capabilities": ["completion"], "model_info": {"x.context_length": 5000}})}.get(m, (200, {"capabilities": ["completion", "thinking"], "model_info": {"general.x": 1, "qwen3.context_length": 40960}}))
        n = b["options"]["num_ctx"]; q = b["messages"][0]["content"]; ok = {"message": {"content": "<think>hm</think> \n yes: " + q[:20]}, "done_reason": "stop", "prompt_eval_count": 12, "eval_count": 3}
        if "grow" in q and n < 20000: return 400, {"error": "the prompt exceeds the available context size"}
        if "count" in q and n < 10000: return 200, {**ok, "prompt_eval_count": n}
        if "cut" in q: return 200, {**ok, "done_reason": "length"}
        if "mute" in q: return 200, {**ok, "message": {"content": "<think>only thoughts</think>"}}
        if "memory" in q: return 500, {"error": "model requires more system memory (9 GiB) than is available"}
        if "busy" in q: return 503, {"error": "server busy"}
        if "slow" in q: time.sleep(3)
        return 200, ok
    f = Fake(answers, 3); more = {"STEM_CELL_MODEL_CMD": "ollama", "STEM_CELL_MODEL": "qwen3:4b", "OLLAMA_HOST": f"127.0.0.1:{port_of(3)}/"}
    for n, words in enumerate(("hello", "grow", "count", "cut", "mute", "memory", "busy", "long " * 9000, "€" * 12000)): yield ask(side, f"o{n}", words, more)
    for m in ("gone", "cloud", "embed", "page", "small"): yield ask(side, m, "€" * 9000, {**more, "STEM_CELL_MODEL": m})
    yield ask(side, "room", "x", {**more, "OLLAMA_CONTEXT_LENGTH": "9000"}); yield ask(side, "slow", "slow", {**more, "STEM_CELL_MODEL_TIMEOUT_MS": "700"}); yield ask(side, "tools", "x", more, ask=0, look=1); yield ask(side, "no name", "x", {**more, "STEM_CELL_MODEL": ""}); yield ask(side, "bad host", "x", {**more, "OLLAMA_HOST": "ftp://me:secret@x"}); yield ask(side, "away", "x", {**more, "OLLAMA_HOST": f"http://127.0.0.1:{port_of(8)}"}); yield f.close()
def models(side):
    """the list of this machine: who answers whom, a service behind HTTP with its prices and its refusals, and a list with a mistake"""
    def answers(method, path, raw, headers):
        b = json.loads(raw); q = b["messages"][0]["content"]; u = {"prompt_tokens": 100, "completion_tokens": 20, "prompt_tokens_details": {"cached_tokens": 40}}; ok = {"model": "real-name", "choices": [{"finish_reason": "stop", "message": {"content": "answer"}}], "usage": u}; c = lambda **x: {**ok, "choices": [{**ok["choices"][0], **x}]}
        if path != "/v1/chat/completions": return 404, {"error": {"message": "no such page"}}
        if "max_tokens" in b and b["model"] == "new": return 400, {"error": {"message": "use max_completion_tokens instead of max_tokens"}}
        return {"key": (200 if headers.get("authorization") == "Bearer k-1" else 401, ok if headers.get("authorization") == "Bearer k-1" else {"error": {"message": "Incorrect API key provided", "code": "invalid_api_key", "type": "auth"}}), "cost": (200, {**ok, "usage": {**u, "cost": 0.0125, "is_byok": True, "cost_details": {"upstream_inference_cost": 0.01}}}), "ticks": (200, {**ok, "usage": {"prompt_tokens": 1, "completion_tokens": 2, "cost_in_usd_ticks": 50000000}}),
            "list": (200, c(message={"content": [{"type": "thinking", "text": "hm"}, {"type": "text", "text": "in parts"}]})), "refuse": (200, c(message={"refusal": "I would rather not"})), "filter": (200, c(finish_reason="content_filter")), "length": (200, c(finish_reason="length")), "mute": (200, c(finish_reason="tool_calls", message={"content": None})), "bare": (200, {"choices": [{"message": {"content": "<think>x</think>no usage"}}]}),
            "wait": (429, {"error": {"message": "Rate limit reached"}}, {"content-type": "application/json", "retry-after": "7"}), "empty": (402, {"detail": "insufficient balance"}), "moved": (302, "", {"location": "https://elsewhere.example/"}), "inside": (200, {"error": {"message": "upstream overloaded", "code": 529}}), "no model": (400, {"error": "model x does not exist"}), "page": (502, "<html>bad</html>")}.get(q, (200, ok))
    f = Fake(answers, 4); url = f.url + "/v1"; asker(); more = {"SHOP_API_KEY": "k-1"}
    entries = {"shop": {"via": "openai", "url": url + "/", "model": "m-1", "key_env": "SHOP_API_KEY"}, "priced": {"via": "openai", "url": url + "/chat/completions", "model": "m-2", "price": "input=2 cached=0.5 output=8", "extra": {"reasoning_effort": "low"}}, "new": {"via": "openai", "url": url, "model": "new", "price": "input=1,output=2"}, "free": {"via": "openai", "url": url, "model": "m-3", "price": "free"}, "dear": {"via": "openai", "url": url, "model": "m-4", "price": "input=1 output=5000"}, "claude": {"via": "claude", "model": "sonnet", "command": "/not/there/claude"}, "off": {"via": "openai", "url": f"http://127.0.0.1:{port_of(7)}", "model": "x"}}
    use = lambda default, **own: (put("out/config/models.json", {"default": default, "models": entries} if default else {"models": entries}), put("out/config/cells/asker.json", {"enabled": True, **own}))
    use("shop")
    for w in ("key", "cost", "ticks", "list", "refuse", "filter", "length", "mute", "bare", "wait", "empty", "moved", "inside", "no model", "page"): yield ask(side, f"s-{w}", w, more)
    yield ask(side, "no key", "key", {}); yield ask(side, "wrong key", "key", {"SHOP_API_KEY": "k-2"}); yield ask(side, "tools", "x", more, ask=0, look=1)
    for name in ("priced", "new", "free", "dear", "claude", "off"): use(name); yield ask(side, name, "length" if name == "priced" else "x", more); yield ask(side, name + " again", "x", more)
    use("shop", model="free"); yield ask(side, "the owner's word", "x", more); use("shop", model="other-1"); yield ask(side, "a hint", "x", more); use(None); yield ask(side, "nobody", "x", more)
    put("out/config/cells/asker.json", {"enabled": True}); put("out/config/organism.json", {"effects_allow": ["corpus.egress"], "model": "priced", "sandbox": {"mode": "off"}}); yield ask(side, "the organism's word", "x", more); put("out/config/organism.json", {"effects_allow": ["corpus.egress"], "sandbox": {"mode": "off"}})
    for n, (default, bad) in enumerate((("x", {"x": {"via": "gpt"}}), ("x", {"x": {"via": "claude", "url": "x"}}), ("x", {"x": {"via": "openai", "url": url, "model": "m", "api_key": "k"}}), ("x", {"x": {"via": "openai", "url": "nowhere", "model": "m"}}), ("x", {"x": {"via": "openai", "url": "http://example.com/v1", "model": "m", "key_env": "A_KEY"}}), ("x", {"x": {"via": "openai", "url": "http://example.com/v1", "model": "m", "key_env": "A_TOKEN"}}), ("y", {"x": {"via": "claude"}}), ("x", {"x": {"via": "codex", "price": "input=1"}}), ("x", {"x": {"via": "codex", "price": "in=1"}}), ("x", {"x": {"via": "ollama", "model": "m", "room": -1}}), ("x", {"x": {"via": "ollama"}}), ("x", {"x y": {"via": "claude"}}), ("x", {"x": []}), ("x", {"x": {"via": "ollama", "model": "m", "url": "ftp://x"}}))):
        put("out/config/models.json", {"default": default, "models": bad}); yield ask(side, f"bad{n}", "x", more)
    yield f.close()
class Fake:
    """a place outside, on this machine: `answers(method, path, body, headers)` gives status and JSON (or text). What was asked is kept."""
    def __init__(self, answers, n=1):
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer; asked = self.asked = []
        class H(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"
            def do_POST(self):
                raw = self.rfile.read(int(self.headers.get("content-length") or 0)).decode(); asked.append(f"{self.command} {self.path} {raw}")
                status, said, *more = answers(self.command, self.path, raw, self.headers); out = (said if isinstance(said, str) else json.dumps(said, ensure_ascii=False)).encode()
                self.send_response(status); self.send_header("content-length", str(len(out))); [self.send_header(k, v) for k, v in (more[0] if more else {"content-type": "application/json"}).items()]; self.end_headers(); self.wfile.write(out)
            do_GET = do_PUT = do_DELETE = do_POST
            def log_message(self, *a): pass
        ThreadingHTTPServer.allow_reuse_address = True; ThreadingHTTPServer.handle_error = lambda *_: None; self.url = f"http://127.0.0.1:{port_of(n)}"; self.s = ThreadingHTTPServer(("127.0.0.1", port_of(n)), H); threading.Thread(target=self.s.serve_forever, daemon=True).start()
    def secure(self, cert, key):
        c = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); c.load_cert_chain(cert, key); self.s.socket = c.wrap_socket(self.s.socket, server_side=True); self.url = self.url.replace("http:", "https:"); return self
    def close(self): self.s.shutdown(); self.s.server_close(); return "asked\n" + "\n".join(self.asked)
def authority():
    """an authority of our own, a certificate for 127.0.0.1 (0) and one for another name (1)"""
    def sh(*a): subprocess.run(["openssl", *a], check=True, capture_output=True, cwd=keys)
    keys = d / "keys"; shutil.rmtree(keys, ignore_errors=True); keys.mkdir(); curve = ("-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:prime256v1", "-nodes")
    sh("req", "-x509", *curve, "-keyout", "ca.key", "-out", "ca.crt", "-days", "2", "-subj", "/CN=test authority", "-addext", "keyUsage=critical,keyCertSign,cRLSign")
    for n, name in enumerate(("IP:127.0.0.1", "DNS:elsewhere.example")):
        (keys / f"{n}.ext").write_text(f"subjectAltName={name}\nextendedKeyUsage=serverAuth\nauthorityKeyIdentifier=keyid\n"); sh("req", *curve, "-keyout", f"{n}.key", "-out", f"{n}.csr", "-subj", "/CN=x"); sh("x509", "-req", "-in", f"{n}.csr", "-CA", "ca.crt", "-CAkey", "ca.key", "-CAcreateserial", "-out", f"{n}.crt", "-days", "2", "-extfile", f"{n}.ext")
    return keys
def https(side):
    """a certificate that nobody vouches for, one for another name, and one of an authority that the owner has named"""
    keys = authority()
    put("out/config/organism.json", {"effects_allow": ["external.send"], "sandbox": {"mode": "off"}}); put("out/config/cells/telegram-gateway.json", {"enabled": True}); own = {"NODE_EXTRA_CA_CERTS": str(keys / "ca.crt")}
    for n, more in ((0, {}), (1, own), (0, own)):
        f = Fake(lambda *_: (200, {"ok": True, "result": {}}), 5).secure(keys / f"{n}.crt", keys / f"{n}.key"); message("telegram-gateway", "task.comms.telegram_reply_requested", f"k{n}{len(more)}", {"chat_id": 7, "text": "secret words"})
        yield run(side, "pump", "telegram-gateway", 1, more={"TELEGRAM_BOT_TOKEN": "12345678:secret", "TELEGRAM_API_BASE": f.url, **more}); asked = f.close(); yield asked; assert ("secret words" in asked) == (n == 0 and bool(more)), asked; sql("UPDATE messages SET status = 'done', next_retry_at = 0 WHERE status = 'pending'")
def courier(side):
    """letters: at once, after some minutes, after a person's word, to a service and to a partner's machine; and what a person presses"""
    from fake_mcp import __file__ as fake; asked = d / "asked.txt"; asked.unlink(missing_ok=True); book = {"me": {"telegram": 7, "own": True}, "anna": {"mail": "anna@example.com"}, "any": {"mail": "*"}, "mill": {"partner": "mill", "ask": "always"}, "mill2": {"partner": "mill", "holdMinutes": 0}, "desk": {"server": "post", "tool": "send", "args": {"to": "{{to_whom}}", "text": "{{text}}", "n": "{{n}}", "mix": "for {{subject}} {{ no }} {{n}}!", "deep": [{"a": "{{address}}"}]}}, "always": {"mail": "a@example.com", "ask": "always"}, "never": {"mail": "n@example.com", "ask": "never", "holdMinutes": 0}, "dear": {"mail": "d@example.com", "mistake": 50}, "cheap": {"mail": "c@example.com", "mistake": 0.125, "holdMinutes": 0}, "chat": {"telegram": -100123, "holdMinutes": 1.5}}
    put("out/config/organism.json", {"effects_allow": ["external.send"], "sandbox": {"mode": "off"}, "timezone": "Europe/Riga"}); put("out/config/connections.json", {"servers": {"post": {"command": "python3", "args": [fake, str(asked)], "env": {}, "tools": {"send": ["courier"]}}}}); use = lambda places, **c: put("out/config/cells/courier.json", {"enabled": True, "places": places, **c}); use(book)
    high = {"level": "high", "reasons": []}; say = lambda key, to, text="hello", trust=high, **p: message("courier", "task.comms.send_requested", key, {"to": to, "text": text, **p}, trust=trust); pump = lambda: run(side, "pump", "courier", 60); letters = lambda: json.loads((at / "out/cells/courier/letters.json").read_text()); buttons = [{"text": "Yes", "code": "y"}, {"text": "No", "code": "n"}]
    say("own", "me", " a note ", subject="S", buttons=buttons, words_for="w"); say("mail", "anna", subject="Price", extra=1); say("low", "anna", "words", trust={"level": "low", "reasons": ["unlabelled", "tool:post/find", "partner:mill", "odd", "code-from:x", "not-carried:y", "read-other-runs"]}); say("bad", "never", trust={"level": "quarantined", "reasons": ["x"]}); say("any", "any", address="b@example.com"); say("no address", "any"); say("bad address", "any", address="nobody"); say("empty", "anna", "  "); say("nobody", "ben"); say("always", "always", buttons=buttons); say("never", "never", trust=None, buttons=buttons)
    say("service", "desk", to_whom="x", n=3, subject="it", address="q"); say("service, blank", "desk", to_whom="x", n=3); say("order", "mill", "", kind="order", order={"lines": [{"what": "oak", "n": 2.50}, {"what": "ash\u200b\n", "n": 1}], "none": {}, "deep": [[1, 2], []]}, subject="O"); say("no kind", "mill"); say("no table", "mill", kind="order"); say("order 2", "mill2", "please", kind="order", order={"n": 1}, answers="a" * 32); say("dear", "dear", trust=None); say("chat", "chat")
    for n in range(4): say(f"cheap{n}", "cheap", trust=None)
    yield pump(); held = {l["key"]: l["id"] for l in letters()}; press = lambda key, code: message("courier", "task.comms.answered", key, {"code": code, "chat_id": 7}); say2 = lambda key, letter, chose, **p: message("courier", "task.human.decided", key, {"subject": {"kind": "letter", "letter": letter}, "chose": chose, "decidedBy": "Ann", "decidedAt": "2026-09-10T09:00:00Z", **p}, run="inbox-run"); round_ = lambda key, letter: message("courier", "task.comms.letter_due", key, {"letter": letter})
    press("stop", f"stop:{held['mail']}"); press("stop again", f"stop:{held['mail']}"); press("other", "y"); press("unknown", "stop:000"); say2("yes", held["low"], "send"); say2("no", held["always"], "no"); say2("words", held["dear"], "correct", text="better words"); say2("yes to a table", held["order"], "send"); say2("no letter", "000", "send"); message("courier", "task.human.decided", "parcel", {"subject": {"kind": "parcel"}}); round_("its time", held["any"]); round_("stopped", held["mail"]); yield pump()
    put("out/cells/courier/letters.json", [({**l, "due": "2026-09-10T08:00:00.000Z"} if l["key"] == "chat" else {**l, "text": "other words"} if l["key"] == "bad" else {**l, "closedAt": "2026-09-01T00:00:00.000Z"} if l["key"] == "stop" or l["state"] == "stopped" else l) for l in letters()]); round_("too late", held["chat"]); say2("changed", held["bad"], "send"); press("late", f"stop:{held['any']}"); yield pump()
    sql("UPDATE messages SET status = 'pending', attempts = 0, next_retry_at = 0, lease_until = 0 WHERE idem_key IN ('yes', 'mail', 'its time', 'service')"); (at / "out/progress.sqlite").unlink(missing_ok=True); yield pump(); use({**book, "me": {"telegram": 7}}, language="ru", holdMinutes=3, answerPage="https://cells.example/x"); say("ru, nobody to stop it", "anna"); say("ru", "always", trust=None, buttons=buttons); use({**book}, language="ru"); say("ru held", "anna", subject="T"); yield pump()
    for n, bad in enumerate(([], {"x": 1}, {"x": {"fax": 1}}, {"x": {"mail": "a@b", "ask": "no"}}, {"x": {"mail": "a@b", "holdMinutes": -1}}, {"x": {"mail": "a@b", "mistake": 0}}, {"x": {"mail": "a@b", "telegram": 1}}, {"x": {"telegram": "abc"}}, {"x": {"mail": "nobody"}}, {"x": {"mail": "*", "own": True}}, {"x": {"partner": ""}}, {"x": {"partner": "p", "own": True}}, {"x": {"server": "s"}}, {"x": {"telegram": "12"}})): use(bad); say(f"bad{n}", "x"); yield pump()
    yield asked.read_text() if asked.exists() else "nothing was asked"
def partner(side):
    """parcels: out by the door and by mail, signed for, refused, later; and in, from a door, from a mail, from a stranger"""
    import base64 as b; me, mill, other = (b.urlsafe_b64encode(bytes([n]) * 32).decode().rstrip("=") for n in (1, 2, 3)); does = {"now": "sign"}; receipt = lambda text, key=mill, **p: seal(key, id="e" * 32, to=public(me), at="2026-09-10T08:00:00Z", kind="receipt", body={"sha256": hashlib.sha256(text.encode()).hexdigest()}, answers=json.loads(b.urlsafe_b64decode(text.split(".")[1] + "=="))["id"], **p)
    def answers(method, path, raw, headers):
        text = json.loads(raw)["message"]["parts"][0]["text"]; say = lambda t: (200, {"message": {"parts": [{"text": "hi"}, {"mediaType": "application/jose", "text": t}]}})
        came_there.append(text)
        return {"slow": lambda: (time.sleep(30), (200, {}))[1], "sign": lambda: say(receipt(text)), "stranger": lambda: say(receipt(text, other)), "no parcel": lambda: say("x.y.z"), "no": lambda: (403, {"error": {"message": "we do not know you \u202e\n at all"}}), "no words": lambda: (404, "x"), "busy": lambda: (429, {}), "broken": lambda: (500, "<html>"), "page": lambda: (200, "<html>"), "long": lambda: (200, "x" * 30000), "moved": lambda: (302, "", {"location": "https://elsewhere.example/"})}[does["now"]]()
    came_there = []; f = Fake(answers, 6); more = {"STEM_CELL_KEY": me}; book = {"mill": {"key": public(mill), "firm": "The Mill", "url": f.url + "/door/", "takes": ["order"]}, "post": {"key": public(other), "mail": "post@example.com"}}
    put("out/config/organism.json", {"effects_allow": ["external.send"], "sandbox": {"mode": "off"}}); use = lambda partners, **c: put("out/config/cells/partner-gateway.json", {"enabled": True, "partners": partners, "me": {"name": "Our firm"}, **c}); use(book); pump = lambda more=more: run(side, "pump", "partner-gateway", 30, more=more); send = lambda key, to="mill", kind="order", body={"n": 1.50, "who": "Ж"}, **p: message("partner-gateway", "task.partner.send_requested", key, {"partner": to, "kind": kind, "body": body, **p}); shelf = lambda: {p.stem: json.loads(p.read_text()) for p in (at / "out/cells/partner-gateway/parcels").glob("*.json")}
    send("plain", text="one please", subject="S", approved={"by": "Ann", "run": "r"}); send("by mail", "post", answers="a" * 32); send("nobody", "ben"); send("bad kind", kind="Order"); send("taken", kind="text"); send("bad body", body=[1]); send("too long", body={"x": "y" * 60000}); send("bad answers", answers="x"); yield pump()
    for what in ("stranger", "no parcel", "no", "no words", "busy", "broken", "page", "long", "moved"): does["now"] = what; send(f"to {what}"); yield pump()
    does["now"] = "slow"; n = len(came_there); send("killed")
    def arrived():
        while len(came_there) == n: time.sleep(.05)
    sql("UPDATE messages SET status = 'done' WHERE status = 'pending' AND idem_key != 'killed'"); kill_in(side, "partner-gateway", arrived, more); does["now"] = "sign"; yield pump(); due(); yield pump(); assert len(came_there) == n + 2 and came_there[n] == came_there[n + 1], "after a crash the same bytes go, so the other side counts them once"
    ids = {json.loads(b.urlsafe_b64decode(k["parcel"].split(".")[1] + "=="))["id"]: k for k in shelf().values()}; busy = [i for i, k in ids.items() if k["partner"] == "mill" and "receipt" not in k and k["way"] == "out"]; again = lambda key, i: message("partner-gateway", "task.partner.send_requested", key, {"again": i}); [again(f"again{n}", i) for n, i in enumerate(sorted(busy)[:2])]; again("no such", "f" * 32); mailed = next(i for i, k in ids.items() if k["partner"] == "post"); again("mail again", mailed)
    late = lambda key, i, since="2026-09-10T08:00:00.000Z", tries=2: message("partner-gateway", "task.partner.receipt_due", key, {"id": i, "since": since, "tries": tries}); late("signed", sorted(busy)[0]); late("mail late", mailed); late("no such one", "f" * 32); yield pump(); f.close(); due(); yield pump(); send("nobody there"); late("for days", sorted(busy)[3], tries=9); yield pump()
    now = SINCE; came = lambda key, text, **p: message("partner-gateway", "task.partner.parcel_came", key, {"parcel": text, **p}); one = lambda n, key=mill, to=None, at=now, kind="order", body=None, **p: seal(key, id=f"{n:032x}", to=to or public(me), at=at, kind=kind, body=body or {"n": n}, **p); mail = lambda key, *texts, **p: message("partner-gateway", "task.comms.mail_feed", key, {"message_id": f"<{key}>", "from_email": "x@example.com", "attachments": [{"type": "text/plain", "text": "x"}, *({"type": "application/jose", "text": t} for t in texts)], **p})
    first = one(1); came("order", first, receipt="signed at the door"); came("order again", first); came("other under its name", one(1, body={"n": 2})); came("strange", one(2, key=b.urlsafe_b64encode(bytes([9]) * 32).decode().rstrip("="))); came("for another", one(3, to=public(other))); came("card", one(4, kind="card", to="*")); came("old", one(5, at="2026-01-01T08:00:00Z")); came("invoice", one(6, kind="invoice", body={"sum": [1, {"a": "b\u200bc"}]})); came("hello", one(7, kind="hello")); came("newer", one(8, kind="order", v=2)); came("no parcel", "hello"); came("broken", first[:-4] + "AAAA"); came("half", one(9, answers="x")); came("answer", one(10, answers=sorted(busy)[0]))
    mail("no parcels"); mail("two", first, first); mail("from the post", one(11, key=other)); mail("receipt", seal(other, id="d" * 32, to=public(me), at=now, kind="receipt", body={"sha256": hashlib.sha256(ids[mailed]["parcel"].encode()).hexdigest()}, answers=mailed)); mail("receipt for nothing", receipt(first)); yield pump()
    decide = lambda key, n, chose: message("partner-gateway", "task.human.decided", key, {"subject": {"kind": "parcel", "parcel": f"{n:032x}"}, "chose": chose, "decidedBy": "Ann"}); decide("take it", 6, "give"); decide("leave it", 5, "leave"); decide("twice", 6, "give"); decide("none", 99, "give"); message("partner-gateway", "task.human.decided", "letter", {"subject": {"kind": "letter"}}); use(book, language="ru", confirmHours=1); came("ru", one(12, kind="invoice", at="2026-01-01T08:00:00Z")); yield pump(); sql("UPDATE messages SET status = 'pending', attempts = 0, next_retry_at = 0, lease_until = 0 WHERE idem_key IN ('take it', 'order', 'invoice')"); yield pump()
    came("no key", first); yield pump({}); came("bad key", first); yield pump({"STEM_CELL_KEY": "short"})
    for n, bad in enumerate(([], {"x": 1}, {"x": {"fax": 1}}, {"x": {"key": "k"}}, {"x": {"key": public(mill), "url": "https://x"}, "y": {"key": public(mill)}}, {"x": {"key": public(mill), "mail": "a b@c"}}, {"x": {"key": public(mill), "url": "nowhere"}}, {"x": {"key": public(mill), "url": "http://example.com"}}, {"x": {"key": public(mill)}}, {"x": {"key": public(mill), "mail": "a@b", "takes": ["Order"]}}, {"x": {"key": public(mill), "mail": "a@b", "takes": "order"}})): use(bad); came(f"bad{n}", first); yield pump()
    yield "\n".join(f"{k} waits {round((later - made) / 2000) * 2} s" for k, later, made in sql("SELECT idem_key, next_retry_at, created_at FROM messages WHERE type = 'task.partner.receipt_due' AND idem_key LIKE 'due:%' ORDER BY seq")); sql("UPDATE messages SET next_retry_at = 0")
def fixture(cell, name): return (pathlib.Path(stem) / "genome" / cell / "test/fixtures" / name).read_text()
def sslv(side):
    """vacancies: what is new, a page for those that came with labels only, and feeds that say nothing, or something that nobody understands"""
    item = lambda n, title="A title ...", body="Kompānija: <b>SIA X</b><br>Darba dienas: P.-Pt.<br>Darba laiks: 9-18", when="Fri, 14 Aug 2026 11:43:57 +0300", url=None: f"<item><title><![CDATA[{title}]]></title><link>{f'{f.url}/msg/{n}.html' if url is None else url}</link><pubDate>{when}</pubDate><description><![CDATA[{body}]]></description></item>"; rss = lambda *items: "<rss><channel>" + "".join(items) + "</channel></rss>"
    def answers(method, path, raw, headers):
        name = path.strip("/").split("/"); html = {"content-type": "text/html; charset=utf-8"}; page = lambda words: (200, "<html>" + " " * 200 + words + "</html>", html)
        if name[0] == "msg": return {"kbimg": (200, fixture("sslv-it-collect", "msg-kbimg.html"), html), "a": page("<div id=\"msg_div_msg\">one<br/>two &amp; three&nbsp;&#268; four and some more words to be long <div>in <b>it</b></div><div id=\"content_sys_div_msg\"><div>pic</div></div><p>end</p></div> after"), "b": page("nothing"), "c": page("<div id=\"msg_div_msg\">short</div>"), "d": (404, "x", html), "e": (200, "x", html), "f": page("<div class=\"x\" id=\"msg_div_msg\">it is never closed and goes on and on until the end of the page <div>")}.get(name[1][:-5], (200, fixture("sslv-it-collect", "msg-kbimg.html"), html))
        return {"programmer": lambda: (200, fixture("sslv-it-collect", "programmer.xml").replace("https://www.ss.lv", f.url)), "web-designer": lambda: (200, fixture("sslv-it-collect", "web-designer.xml").replace("https://www.ss.lv", f.url)), "mine": lambda: (200, rss(*map(item, "abcdef"), item("a"), item("g", "Long &lt;words&gt; &quot;x&quot;", "Something that is written here, long enough to be taken for the words of an advert, with <i>signs</i> &#8364;", "no day"), item("h", when="1 Jan 2026 00:00 GMT"), item("", url=""))), "blank": lambda: (200, "<rss><channel><item></item></channel></rss>"), "none": lambda: (200, "<channel><title>x</title></channel>"), "odd": lambda: (200, "<rss><item x='1'></item></rss>"), "html": lambda: (200, "<html>ē</html>"), "nothing": lambda: (200, " "), "no links": lambda: (200, rss(item("x", url=""))), "down": lambda: (503, "x"), "moved": lambda: (301, "", {"location": f"{f.url}/blank/rss/"})}[name[0].replace("%20", " ")]()
    f = Fake(answers, 6); use = lambda *feeds, **c: put("out/config/cells/sslv-it-collect.json", {"enabled": True, "baseUrl": f.url + "/", "feeds": list(feeds), "minIntervalMs": 1, **c}); go = lambda key: (message("sslv-it-collect", "task.leads.scan_due", key, {}), run(side, "pump", "sslv-it-collect", 1))[1]
    put("out/config/organism.json", {"sandbox": {"mode": "off"}}); use("mine", "down", "blank", "moved", "none"); yield go("first"); yield go("again"); use("programmer", "web-designer", maxPagesPerRun=3, maxItemsPerFeed=12, seenKeep=5); yield go("real"); use("programmer", readPages=False, seenPath="other.json"); yield go("no pages")
    for feed in ("odd", "html", "nothing", "no links", "down"): use("blank", feed); yield go(f"{feed} beside another"); use(feed); yield go(feed)
    use(); yield go("no feeds"); use("programmer", "no-such", fixtureDir=f"{stem}/genome/sslv-it-collect/test/fixtures", seenPath=str(at / "out/third.json")); yield go("from a folder"); yield (at / "out/third.json").read_text(); yield f.close()
def getapro(side):
    """jobs of a marketplace: open and closed ones, their pages, and a listing that is none"""
    b64 = lambda x: base64.b64encode(x.encode()).decode(); card = lambda n, status="Approved", href=None, day="05.03.2026", **p: f'<div class="job-list-item x" data-href="{b64(f"/job/details/{n}") if href is None else href}" data-name="Job &amp; {n}" data-id="{n}" data-brand="Rīga" data-variant="{day}"><div class="cat-badge {status}">x</div><i class="bg-icon"> Web </i><li class="price"><i>Līdz 70,00€</i><div class="job-list__content">\n<p>clip<br>ped</p></div></div>'
    def answers(method, path, raw, headers):
        html = {"content-type": "text/html; charset=utf-8"}; name = path.rsplit("/", 1)[1]; page = lambda x: (200, "<html>" + " " * 500 + x, html)
        if "/job/details/" in path: return {"1": (200, fixture("getapro-collect", "job-486797.html"), html), "2": page('<div class="tab-intro">Make a site for us please.<div>deep</div>\nVietne - vizītkarte</div><span class="od-title-service"> A title </span><dt> Pakalpojums: </dt> <dd class="x">Web <b>x</b></dd> Skatījumi: 007 <dt>Darba vieta</dt><dd></dd>'), "3": page("gone"), "4": (500, "x"), "5": page('<div class="tab-intro">short</div>'), "6": (200, "x", html)}.get(name, (200, fixture("getapro-collect", "job-459821.html"), html))
        return {"13": (200, fixture("getapro-collect", "listing-13-internets-un-it-pakalpojumi.html"), html), "mine": (200, "".join(map(card, range(1, 8))) + card(8, "Closed") + card(9, href="") + card(10, href=b64("job/x/10"), day="5.3.26"), html), "more": (200, card(2, "Closed") + card(3).replace("Rīga", "Ogre") + card(11), html), "empty": (200, "<html>ē</html>", html), "no id": (200, card("x"), html), "down": (502, "x"), "10": (404, "x")}[name.replace("%20", " ")]
    f = Fake(answers, 7); use = lambda *cats, **c: put("out/config/cells/getapro-collect.json", {"enabled": True, "origin": f.url + "/", "categories": list(cats), "minIntervalMs": 1, **c}); go = lambda key: (message("getapro-collect", "task.leads.getapro_scan_due", key, {}), run(side, "pump", "getapro-collect", 1))[1]
    put("out/config/organism.json", {"sandbox": {"mode": "off"}}); use("mine", "more", "down"); yield go("first"); yield go("again"); use("13", maxPagesPerRun=2, seenKeep=4); yield go("real"); use("13", readPages=False, seenPath="other.json"); yield go("no pages")
    for c in ("empty", "no id", "down"): use("mine", c); yield go(f"{c} beside another"); use(c); yield go(c)
    use(); yield go("none"); use("13-internets-un-it-pakalpojumi", "x", fixtureDir=f"{stem}/genome/getapro-collect/test/fixtures", seenPath="third.json"); yield go("from a folder"); yield f.close()
def bid(side):
    """a bid: every refusal, a range, and above all that it is never posted twice: after an answer that got lost, and after kill -9 between the post and its mark"""
    state = {"view": {}, "post": "take", "posts": 0}; form = fixture("getapro-bid-send", "view-486797-form.html"); there = "Tu iesniedzi piedāvājumu ar numuru 3.  Kopā šim pasūtījumam ir iesniegti 7 piedāvājumi"
    def answers(method, path, raw, headers):
        n = path.rsplit("/", 1)[1]; html = {"content-type": "text/html; charset=utf-8"}; ok = headers.get("cookie") == "session=1" and (method == "POST" or headers.get("x-requested-with") == "XMLHttpRequest")
        if not ok: return 400, "x"
        if method == "GET": v = state["view"].get(n, "form"); return {"form": (200, form, html), "there": (200, there, html), "out": (200, fixture("getapro-bid-send", "view-486797-anon.html"), html), "odd": (200, "<html>ē</html>", html), "down": (500, "x"), "no token": (200, 'id="bid-form"', html), "moved": (302, "", {"location": f"http://127.0.0.1:{port_of(8)}/elsewhere"}), "moved here": (307, "", {"location": "/job/getdetailsactionview/201"})}[v]
        job = raw.rsplit("JobId=", 1)[1]; state["posts"] += 1; assert headers.get("origin") == f.url and headers.get("referer") == f"{f.url}/job/details/{job}", dict(headers)
        if state["post"] == "no": return 200, "<html>again</html>"
        if state["post"] == "elsewhere": return 302, "", {"location": "/login"}
        state["view"][job] = "there"
        if state["post"] == "lost": raise ConnectionError
        if state["post"] == "slow": time.sleep(30)
        return 302, "", {"location": f"/job/details/{job}?posted=True"}
    f = Fake(answers, 6); more = {"GETAPRO_COOKIE": "session=1"}; put("out/config/organism.json", {"effects_allow": ["external.send"], "sandbox": {"mode": "off"}, "timezone": "Pacific/Auckland"}); use = lambda **c: put("out/config/cells/getapro-bid-send.json", {"enabled": True, "origin": f.url + "/", **c}); use(maxMessageChars=100); ask = lambda key, job, cost=200, text=" Labdien! ~ 'x' (y) * € & = + \n z ", **p: message("getapro-bid-send", "task.leads.bid_send_requested", key, {"jobId": job, "cost": cost, "message": text, "title": "T", **p}); pump = lambda more=more: run(side, "pump", "getapro-bid-send", 30, more=more)
    ask("plain", "101"); ask("number", 102, "15"); ask("range", "103", 100, costTo=200); ask("flat range", "104", 100, costTo=100, url="https://x/y"); ask("no id", "x1"); ask("no cost", "105", None); ask("half", "105", 1.5); ask("words", "105", "abc"); ask("zero", "105", 0); ask("bad range", "105", 200, costTo=100); ask("odd range", "105", 200, costTo="x"); ask("empty", "105", text="  "); ask("long", "105", text="ē" * 101); yield pump(); ask("pressed again", "101"); ask("no cookie", "106"); yield pump()
    cookies = []; other = Fake(lambda m, p, r, h: (cookies.append(h.get("cookie")), (200, "<html>other</html>"))[1], 8)
    for n, v in enumerate(("there", "out", "odd", "down", "no token", "moved", "moved here")): state["view"][str(200 + n)] = v; ask(v, str(200 + n))
    yield pump(); yield other.close(); assert cookies == [None], "the session went to another site"
    for n, v in enumerate(("no", "elsewhere")): state["post"] = v; ask(f"post {v}", str(300 + n)); yield pump()
    state["post"] = "lost"; n = state["posts"]; ask("lost", "400"); yield pump(); state["post"] = "take"; due(); yield pump(); assert state["posts"] == n + 1, "posted twice"; ask("lost, pressed again", "400"); yield pump()
    state["post"] = "slow"; n = state["posts"]; ask("killed", "401")
    def posted():
        while state["posts"] == n: time.sleep(.05)
    kill_in(side, "getapro-bid-send", posted, more); state["post"] = "take"; yield pump(); due(); yield pump(); assert state["posts"] == n + 1, "posted twice"
    sql("UPDATE messages SET status = 'pending', attempts = 0, next_retry_at = 0, lease_until = 0 WHERE idem_key = 'plain'"); (at / "out/progress.sqlite").unlink(missing_ok=True); yield pump(); ask("without a session", "500"); yield pump({}); yield f"posted {state['posts']} times"; yield f.close()
def python_cells(side):
    """the workers that are written in Python, behind the walls: mail out and in, a mailbox that is watched, and a calendar without a key"""
    from fake_mail import Mail; keys = authority(); home = d / "home"; shutil.rmtree(home, ignore_errors=True); home.mkdir(); more = {"HOME": str(home)}; put("out/config/ca.crt", (keys / "ca.crt").read_text()); put(".env", f"MAIL_PASSWORD=right\nMAIL_WATCH_PASSWORD=right\nSSL_CERT_FILE={at}/out/config/ca.crt\n"); put("out/config/organism.json", {"effects_allow": ["external.send", "territory.write"], "sandbox": {"mode": "bwrap"}, "timezone": "Europe/Riga"})
    mail = lambda n, who="owner@example.org", words="hello ž": f"From: Ann <{who}>\r\nTo: me@example.org\r\nSubject: letter {n}\r\nMessage-ID: <m{n}@x>\r\nDate: Tue, 01 Dec 2026 08:00:00 +0000\r\nContent-Type: text/plain; charset=utf-8\r\n\r\n{words}\r\n"; box = Mail((port_of(6), port_of(7)), keys / "0.crt", keys / "0.key", [[mail(1), mail(2, "stranger@example.com"), mail(3)], [mail(4, "shop@example.com"), mail(5, "shop@example.com")]])
    post = {"enabled": True, "imapHost": "127.0.0.1", "imapPort": port_of(6), "smtpHost": "127.0.0.1", "smtpPort": port_of(7), "user": "me@example.org", "allowedSenders": ["owner@example.org"]}; put("out/config/cells/mail-gateway.json", post); send = lambda key, **p: message("mail-gateway", "task.comms.mail_send_requested", key, {"to": "anna@example.com", "subject": "Hi", "text": "words", "approved": {"by": "Ann"}, **p}); go = lambda: whole(side, "mail-gateway", more)
    message("mail-gateway", "task.comms.mail_poll_due", "poll", {}); send("plain"); send("nobody", to="nobody@example.com"); send("empty", text=""); go(); due(); go(); sql("UPDATE messages SET status = 'done', next_retry_at = 0 WHERE status = 'pending'"); message("mail-gateway", "task.comms.mail_poll_due", "poll again", {}); go(); n = len(box.taken)
    box.does = "dies"; send("the line breaks"); go(); due(); go(); assert len(box.taken) == n + 1, (box.said, [b[-400:] for b, in sql("SELECT body FROM events", db='events.sqlite')]); box.does = "sleeps"; send("killed"); p = subprocess.Popen(command("blood", "pump", "mail-gateway", 1) if side == "blood" else ["node", "--import", f"{stem}/node_modules/tsx/dist/loader.mjs", f"{stem}/scripts/stem-cell.ts", "pump", "mail-gateway", "--max", "1", "--instance", str(at)], env={**env, **more}, cwd=stem, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    while len(box.taken) < n + 2: time.sleep(.05)
    os.killpg(p.pid, signal.SIGKILL); p.wait(); box.does = ""; sql("UPDATE messages SET lease_until = 0"); go(); due(); go(); assert len(box.taken) == n + 2, "sent twice"
    put("out/config/cells/mail-habits.json", {"enabled": True, **{k: post[k] for k in ("imapHost", "imapPort", "user")}}); message("mail-habits", "task.comms.mail_look_due", "look", {}); whole(side, "mail-habits", more)
    put(".env", "MAIL_PASSWORD=right\n"); send("a stranger"); go(); put("out/config/day.json", {"date": "2026-09-10", "meetings": [{"title": "x"}], "mail": []}); put("out/config/cells/day-collect.json", {"enabled": True, "fixture": f"{at}/out/config/day.json"}); message("day-collect", "task.brief.due", "day", {}); whole(side, "day-collect", more); put("out/config/cells/day-collect.json", {"enabled": True, "credentialsDir": str(home / "none")}); message("day-collect", "task.brief.due", "no key", {}); whole(side, "day-collect", more); yield box.close()
def model_folders(side):
    """a worker in the jail: the model is asked only about folders that the worker may see, and never about one that holds secrets"""
    asker(); home = d / "home"; shutil.rmtree(home, ignore_errors=True); (home / ".codex").mkdir(parents=True); (home / "open").mkdir(); (home / ".ssh").mkdir(); bin_ = home / "bin"; bin_.mkdir(); shutil.copy(here / "fake_codex.py", bin_ / "codex"); (bin_ / "codex").chmod(0o755); more = {"HOME": str(home), "STEM_CELL_MODEL_CMD": str(bin_ / "codex")}; box = lambda **s: put("out/config/organism.json", {"effects_allow": ["corpus.egress"], "sandbox": {"mode": "bwrap", **s}})
    for n, (look, sandbox) in enumerate(((home / "open", {}), (home / "open", {"readable": {"asker": [str(home / "open")]}}), (home / ".ssh", {"readable": {"asker": [str(home / ".ssh")]}}), (at / "out/cells/asker", {}), (at / "out/config", {}), (at / "genome", {}), (home / "none", {}))):
        box(**sandbox); put("out/config/cells/asker.json", {"enabled": True, "look": str(look), "nowhere": ""}); message("asker", "task.test.ask", f"f{n}", {"text": "x", "look": 1}); whole(side, "asker", more); sql("DELETE FROM events WHERE cell = 'model'", db="events.sqlite"); sql("UPDATE messages SET status = 'done', next_retry_at = 0 WHERE status = 'pending'")
    yield "asked"
def jailed_outside(side):
    """the steps in Blood that talk to the outside, behind the walls: with the network, and without it"""
    (d / "home").mkdir(exist_ok=True); more = {"HOME": str(d / "home")}; me, mill = (base64.urlsafe_b64encode(bytes([n]) * 32).decode().rstrip("=") for n in (1, 2)); f = Fake(lambda m, p, r, h: (200, {"ok": True, "result": {}}), 6); put(".env", f"TELEGRAM_BOT_TOKEN=12345678:secret\nTELEGRAM_API_BASE={f.url}\nSTEM_CELL_KEY={me}\n")
    put("out/config/cells/telegram-gateway.json", {"enabled": True}); put("out/config/cells/partner-gateway.json", {"enabled": True, "partners": {"mill": {"key": public(mill), "url": f.url}}}); put("out/config/cells/courier.json", {"enabled": True, "places": {"me": {"telegram": 7, "own": True}}})
    for n, offline in enumerate(([], ["telegram-gateway", "partner-gateway", "courier"])):
        put("out/config/organism.json", {"effects_allow": ["external.send"], "sandbox": {"mode": "bwrap", "offline": offline}}); message("telegram-gateway", "task.comms.telegram_reply_requested", f"t{n}", {"chat_id": 7, "text": f"n{n}"}); message("partner-gateway", "task.partner.send_requested", f"p{n}", {"partner": "mill", "kind": "order", "body": {"n": n}}); message("courier", "task.comms.send_requested", f"c{n}", {"to": "me", "text": "hello"})
        for c in ("telegram-gateway", "partner-gateway", "courier"): whole(side, c, more)
        sql("UPDATE messages SET status = 'done', next_retry_at = 0 WHERE status IN ('pending', 'waiting')")
    said = f.close(); assert "n0" in said and "n1" not in said; yield said
def telegram(side):
    """what people write and press, what goes out to them, and a bot that obeys nobody yet"""
    who = {"id": 7, "username": "ann"}; chat = lambda n: {"id": n, "type": "private"}; text = lambda u, n, t, **more: {"update_id": u, "message": {"message_id": u, "date": 1700000000 + u, "text": t, "chat": chat(n), "from": who, **more}}
    press = lambda u, data, n=7, label="Yes": {"update_id": u, "callback_query": {"id": f"c{u}", "data": data, "from": {"id": 7, "first_name": "Ann"}, **({"message": {"message_id": 5, "chat": chat(n), "reply_markup": {"inline_keyboard": [[{"text": label, "callback_data": data or "·"}, {"text": "No", "callback_data": "n1"}]]}}} if n else {})}}
    batches = [[text(1, 99, "hello")], [text(2, 7, "  hi there ✓ "), text(3, 7, "  "), text(4, 99, "me too"), press(5, "y1"), press(6, "·", label="✓ Yes"), press(7, "gone"), press(8, "x", n=None), text(9, 7, "because", reply_to_message={"text": "why?\n\n✎ w1"}), {"update_id": 10}], [{"update_id": 11, "message": {"message_id": 1, "date": 1, "chat": chat(7)}}], []]
    def answers(method, path, raw, headers):
        b = json.loads(raw); m = path.rsplit("/", 1)[1]
        if "secret" not in path: return 404, {"ok": False, "description": "Not Found"}
        if m == "getUpdates": return 200, {"ok": True, "result": [u for x in batches for u in x if u["update_id"] >= b["offset"]][:20 if b["offset"] > 1 else 1]}
        if m == "answerCallbackQuery" and b["callback_query_id"] == "c7": return 400, {"ok": False, "description": "query is too old"}
        if b.get("text") == "no such chat": return 400, {"ok": False, "description": "Bad Request: chat not found"}
        if b.get("text") == "killed": slow.append(1); time.sleep(30 if len(slow) == 1 else 0)
        if b.get("text") == "a page": return 502, "<html>bad gateway</html>"
        return 200, {"ok": True, "result": {}}
    slow = []; f = Fake(answers); more = {"TELEGRAM_BOT_TOKEN": "12345678:secret", "TELEGRAM_API_BASE": f.url}; put("out/config/organism.json", {"effects_allow": ["external.send"], "sandbox": {"mode": "off"}})
    setting = {"enabled": True, "pollSeconds": 1}; put("out/config/cells/telegram-gateway.json", setting); yield run(side, "look", "telegram-gateway", more=more)
    put("out/config/cells/telegram-gateway.json", {**setting, "allowedChats": [7, "8"]})
    for _ in range(4): yield run(side, "look", "telegram-gateway", more=more)
    say = lambda key, **p: message("telegram-gateway", "task.comms.telegram_reply_requested", key, p)
    say("plain", chat_id=7, text=" done ✓ "); say("own", chat_id="8", text="a note to self", own=True); say("buttons", chat_id=7, text="Send it?", buttons=[{"text": "Yes", "code": "y1"}, {"text": "No", "code": "n1"}]); say("long", chat_id=7, text="Which?", buttons=[{"text": "The first of them all", "code": "a"}, {"text": "B", "code": "b"}]); say("words", chat_id=7, text="Why?", words_for="w1")
    say("bad code", chat_id=7, text="x", buttons=[{"text": "x", "code": "a b"}]); say("bad words", chat_id=7, text="x", words_for="я" * 33); say("no chat", text="x"); say("no text", chat_id=7, text="  "); say("far", chat_id=7, text="no such chat"); say("page", chat_id=7, text="a page")
    line_ = "я слышу 🚀 " * 9; say("parts", chat_id=7, text="\n".join([line_] * 60) + "\n" + "🚀" * 5000); say("edge", chat_id=7, text="a" * 4096 + "\n" + "b" * 4095 + "🚀c")
    yield run(side, "pump", "telegram-gateway", 30, more=more); due(); message("telegram-gateway", "task.comms.telegram_reply_requested", "no token", {"chat_id": 7, "text": "x"}); yield run(side, "pump", "telegram-gateway", 1)
    def sent():
        while not slow: time.sleep(.05)
    sql("UPDATE messages SET status = 'done', next_retry_at = 0 WHERE status = 'pending'"); say("killed", chat_id=7, text="killed"); kill_in(side, "telegram-gateway", sent, more); yield run(side, "pump", "telegram-gateway", 1, more=more); assert len(slow) == 1, f"after kill -9 in the middle of sending it was sent {len(slow)} times"
    yield f.close()
def jail(side):
    """a hostile step: what it can read, write, call and see, with the jail and without, with the network and without"""
    install(); home = d / "home"; shutil.rmtree(home, ignore_errors=True); (home / "open").mkdir(parents=True); (home / "secret.txt").write_text("mine"); (home / "open/page.txt").write_text("for the worker"); other = d / "elsewhere"; shutil.rmtree(other, ignore_errors=True); other.mkdir(); (at / "out/cells/echo").mkdir(parents=True); put("out/cells/echo/theirs.txt", "of echo"); put("out/receipts/x.json", "{}"); put("out/connections/mail/login", "a login"); put("out/learned/note", "x")
    put(".env", "PROBE_TOKEN='mine to know'\nTELEGRAM_BOT_TOKEN=12345678:not-mine\nSTEM_CELL_KEY=the-engine\nPLAIN=plain\n"); more = {"HOME": str(home)}; port = port_of(0); server = socket.create_server(("127.0.0.1", port))
    tries = [["read", f"{home}/secret.txt"], ["read", f"{home}/open/page.txt"], ["write", f"{home}/new.txt"], ["write", f"{home}/open/new.txt"], ["read", f"{at}/.env"], ["write", f"{at}/.env"], ["write", f"{other}/x"], ["write", f"{at}/out/cells/probe/mine.txt"], ["write", f"{at}/runs/probe/mine.txt"], ["read", f"{at}/out/cells/echo/theirs.txt"], ["write", f"{at}/out/cells/echo/theirs.txt"], ["write", f"{at}/out/config/organism.json"], ["list", f"{at}/out/connections"], ["write", f"{at}/out/learned/note"], ["write", f"{at}/genome/probe/cell.toml"], ["list", "/tmp"], ["write", "/etc/x"], ["call", 0],
             *[["env", k] for k in ("PROBE_TOKEN", "TELEGRAM_BOT_TOKEN", "STEM_CELL_KEY", "PLAIN", "STEM_CELL_SANDBOXED", "HOME")]]
    tries[17][1] = port; kept = (at / "genome/probe/cell.toml").read_text()
    for n, box in enumerate([{"mode": "bwrap"}, {"mode": "bwrap", "offline": ["probe"]}, {"mode": "bwrap", "writable": {"probe": [str(other), "relative"]}, "readable": {"probe": [f"{home}/open"], "echo": [str(home)]}}]):
        put("out/config/organism.json", {"sandbox": box}); message("probe", "task.test.probe", f"p{n}", {"tries": tries}); whole(side, "probe", more)
    message("probe", "task.test.probe", "wall", {"tries": [["fail", f"{home}/notes/a.txt"]]}); message("probe", "task.test.probe", "inside", {"tries": [["fail", f"{at}/out/x"]]}); whole(side, "probe", more); sql("UPDATE messages SET status = 'done', next_retry_at = 0 WHERE status = 'pending'")
    put("out/config/organism.json", {"sandbox": {"mode": "off"}}); message("probe", "task.test.probe", "free", {"tries": [t for t in tries if t[0] in ("read", "env", "call")]}); whole(side, "probe", more); server.close()
    assert (at / "genome/probe/cell.toml").read_text() == kept and (other / "x").read_text() == "x" and not (home / "new.txt").exists()
    said = {n: json.loads((at / f"out/cells/probe/records/try/{n}.json").read_text())["output"]["said"] for n in ("p0", "p1", "p2", "free")}
    assert said["p0"]["call"] == "answered" and said["p1"]["call"] != "answered" and said["p0"][f"read {at}/.env"] == "PermissionError" and said["p0"][f"env TELEGRAM_BOT_TOKEN"] == "nothing" and said["p0"][f"read {home}/secret.txt"] == "FileNotFoundError" and said["p2"][f"read {home}/open/page.txt"] == "for the worker", said
    yield "the walls stand"
def jailed_code(side):
    """the steps that are written in Blood behind the same walls"""
    put("out/config/organism.json", {"sandbox": {"mode": "bwrap"}}); more = {"HOME": str(d / "home")}; (d / "home").mkdir(exist_ok=True); tracker(side)
    message("pipeline-tracker", "task.crm.query_requested", "q1", {"chat_id": 7, "source": "s1", "today": TODAY, "text": "who?"}); message("pipeline-tracker", "task.crm.review_due", "t1", {"today": TODAY}); whole(side, "pipeline-tracker", more); yield "done"
def apart(a, b):
    """the lines that differ; of two long ones only the place where they part"""
    for tag, i, j, k, l in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if tag == "equal": continue
        for n in range(max(j - i, l - k)):
            x, y = (a[i + n] if i + n < j else ""), (b[k + n] if k + n < l else ""); at_ = next((m for m, (p, q) in enumerate(zip(x, y)) if p != q), min(len(x), len(y))); w = int(os.environ.get("WIDE", 300)); lo = max(0, at_ - w // 2) if x and y else 0
            yield from (f"{sign} {t[:60] + ' … ' if lo else ''}{t[lo:lo + w]}" for sign, t in (("-", x), ("+", y)) if t)
# ── what only one side can show ──
def together():
    """both engines work on one queue at the same time: every message is done once"""
    install(); [message("echo", "task.test.said", f"m{k}", {"second": 2}) for k in range(24)]
    both = [subprocess.Popen(command(side, "stay", "echo", 1500), env=env, stdout=subprocess.PIPE, text=True) for side in ("release", "blood")]; did = [p.communicate(timeout=60)[0].count("echo: ok") for p in both]
    runs = sql("SELECT json_extract(body, '$.runId'), COUNT(*) FROM events WHERE kind = 'run' GROUP BY 1", db="events.sqlite")
    assert sorted(runs) == sorted((f"m{k}", 1) for k in range(24)), runs; assert all(did) and sum(did) == 24, did; return f"the release did {did[0]}, Blood did {did[1]}"
def long_step():
    """a step longer than its lease keeps its message, because the lease is renewed while it works"""
    install(); message("slow", "task.test.slow", "s1", {"hold": 3}); short = ["--lease", "1000"]; p = subprocess.Popen(command("blood", "pump", "slow", 1) + short, env=env, stdout=subprocess.PIPE, text=True); time.sleep(2.2)
    other = subprocess.run(command("blood", "pump", "slow", 1) + short, env=env, capture_output=True, text=True).stdout; out = p.communicate(timeout=30)[0]; assert other == "" and out == "  slow: ok\n", (other, out); return "nobody else got it"
def no_receipt():
    """when the receipt cannot be written, the deed is still not done twice, and the journal says what is missing"""
    install(); put("out/receipts", "a file where the folder should be"); message("poster", "task.test.post", "plain", {}); run("blood", "pump", "poster", 5); due(); run("blood", "pump", "poster", 5); said = [b for b, in sql("SELECT body FROM events WHERE kind = 'dtc'", db="events.sqlite")]
    assert (at / "out/cells/poster/left.txt").read_text().splitlines() == ["plain"] and len(said) == 1 and "has no receipt" in said[0], said; return "done once, and said"
def eyes():
    """`stay` looks into the chat while it works, from behind the walls; what is written there is queued once, the answer goes out, and nobody is left when it is told to end"""
    asked = []; update = {"update_id": 5, "message": {"message_id": 1, "date": 1700000000, "text": "hello", "chat": {"id": 7, "type": "private"}, "from": {"id": 7}}}
    def answers(method, path, raw, headers):
        b = json.loads(raw); asked.append(path.rsplit("/", 1)[1])
        if asked[-1] != "getUpdates": return 200, {"ok": True, "result": {}}
        new = [update] if len(asked) > 2 and b["offset"] <= 5 else []; time.sleep(0 if new else .3); return 200, {"ok": True, "result": new}
    f = Fake(answers, 5); put(".env", f"TELEGRAM_BOT_TOKEN=12345678:secret\nTELEGRAM_API_BASE={f.url}\n"); put("out/config/organism.json", {"effects_allow": ["external.send"], "sandbox": {"mode": "bwrap"}}); put("out/config/cells/telegram-gateway.json", {"enabled": True, "allowedChats": [7], "pollSeconds": 1}); (d / "home").mkdir(exist_ok=True)
    p = subprocess.Popen(command("blood", "stay", "telegram-gateway", 30000), env={**env, "HOME": str(d / "home")}, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, start_new_session=True); end = time.time() + 40; heard = lambda: [k for k, in sql("SELECT idem_key FROM messages WHERE type LIKE 'task.comms.%' AND type NOT LIKE '%requested'")]
    while time.time() < end and not heard(): time.sleep(.1)
    got = heard(); message("telegram-gateway", "task.comms.telegram_reply_requested", "answer", {"chat_id": 7, "text": "hi"})
    while time.time() < end and "sendMessage" not in asked: time.sleep(.1)
    time.sleep(1); p.send_signal(signal.SIGTERM); out = p.communicate(timeout=30)[0]; left = subprocess.run(["pgrep", "-g", str(p.pid)], capture_output=True, text=True).stdout; f.close(); assert len(set(got)) == 1 and got == heard()[:len(got)] and "sendMessage" in asked and not left, (got, heard(), asked, left, out); return f"looked {asked.count('getUpdates')} times"
alone = {f.__name__: f for f in (together, long_step, eyes, no_receipt)}
cases = {f.__name__: f for f in (janitor, question, daily, leads, answers, hourly, dead_end, killed, twice, occasion, off, no_yes, answer, files, broken_manifests, refusals, no_money, paid_once, jail, jailed_code, schedule, telegram, once, tool, tool_web, model_children, codex, ollama, models, https, courier, partner, sslv, getapro, bid, python_cells, model_folders, jailed_outside)}
import pages; cases |= pages.cases(sys.modules[__name__])   # the drawn pages and the steps that compare

import desk_cases; cases.update(desk_cases.cases)
def main():
    d.mkdir(parents=True); make_book(d / "book"); (d / "empty").mkdir(); bad = 0
    for name in sys.argv[1:] or [*cases, *alone]:
        left = {}
        pages.T0 = int(time.time() * 1000)   # ages on a page are counted from here, for both engines
        if name in alone: (at / "out").mkdir(parents=True); run("blood", "send", "task.demo.ticket_received", "{}", "x"); sql("DELETE FROM messages"); print(f"✓ {name}: {alone[name]()}", flush=True); shutil.rmtree(at); continue
        for side in ("release", "blood"):
            (at / "out").mkdir(parents=True); run(side, "send", "task.demo.ticket_received", "{}", "x")   # the files, made by the engine itself
            sql("DELETE FROM outputs"); sql("DELETE FROM messages"); sql("DELETE FROM sqlite_sequence"); said = [clean(x) for x in cases[name](side)]; left[side] = [f"said {x}" for x in said] + leftovers(); shutil.rmtree(at)
        a, b = ("\n".join(left[s]).splitlines() for s in ("release", "blood")); n = len(left["release"])
        if os.environ.get("SHOW"): print("\n".join(x for x in a if x.startswith(("said", "  ")) and " — " in x or '"dtc"' in x)[:5000])
        if a == b: print(f"✓ {name}: {n} things, the same", flush=True); continue
        bad += 1; print(f"✗ {name}"); print("\n".join(list(apart(a, b))[:int(os.environ.get('MANY', 24))]), flush=True)
    return bad
if __name__ == "__main__":
    try: sys.exit(1 if main() else 0)
    finally: shutil.rmtree(d, ignore_errors=True)
