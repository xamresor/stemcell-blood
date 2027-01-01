"""The panel against files that the real Stem Cell code makes, and that code again after the panel's changes. ../out-panel must be built."""
import http.client, json, os, pathlib, re, shutil, sqlite3, subprocess, sys, tempfile, time, urllib.parse
from concurrent.futures import ThreadPoolExecutor
HERE = pathlib.Path(__file__).parent; EXE = HERE.parent.parent / "out-panel"; SC = os.environ.get("STEM_CELL", str(HERE.resolve().parent.parent.parent / "stem-cell")); PORT = 8897
bad = []
def check(name, cond, note=""): print(("ok   " if cond else "FAIL ") + name, note if not cond else "", flush=True); bad.append(name) if not cond else None
os.environ["STEM_CELL"] = SC   # a checkout of github.com/xamresor/stemcell with its node_modules
def node(*a): return json.loads(subprocess.run(["npx", "tsx", str(HERE / "node_side.mts"), *map(str, a)], cwd=SC, capture_output=True, text=True, check=True).stdout.strip().splitlines()[-1])
def web(method, path, form=None, cookie="", **head):
    c = http.client.HTTPConnection("127.0.0.1", PORT, timeout=30); h = {"Cookie": cookie, **head}
    if form is not None: h["Content-Type"] = "application/x-www-form-urlencoded"
    c.request(method, path, urllib.parse.urlencode(form) if form is not None else None, h); r = c.getresponse(); return r.status, dict(r.getheaders()), r.read().decode()
def start(**env):
    p = subprocess.Popen([EXE, D, S], env={**os.environ, "PANEL_PORT": str(PORT), **env}, stderr=subprocess.PIPE, text=True); print("    ", p.stderr.readline().strip()); return p
def login(key): s, h, b = web("POST", "/panel/login", {"key": key}); return h.get("Set-Cookie", "").split(";")[0], s, h
def word(c): return re.search(r'name="form" value="(\w+)"', web("GET", "/panel", cookie=c)[2])[1]
row = lambda q, *a: sqlite3.connect(f"file:{D}/bus.sqlite?mode=ro", uri=True).execute(q, a).fetchone()
T = pathlib.Path(tempfile.mkdtemp(dir=os.environ.get("TMPDIR", "/tmp"))); D = T / "out"; S = T / "state"; D.mkdir(); S.mkdir(mode=0o700); p = None
try:
    made = node("make", D); BOSS = subprocess.run([EXE, "key", "boss", S], capture_output=True, text=True).stdout.strip(); check("the command makes a key", len(BOSS) == 64)
    p = start(); check("nobody in", web("GET", "/panel")[1].get("Location") == "/panel/login" and web("GET", "/")[0] == 303); check("a wrong key", login("x" * 64)[1] == 401)
    C, s, h = login(BOSS); check("the boss comes in", s == 303 and "HttpOnly" in h["Set-Cookie"] and "SameSite=Strict" in h["Set-Cookie"]); W = word(C); F = {"form": W}
    b = web("GET", "/panel", cookie=C)[2]; t = re.sub(r"<[^>]+>", " ", b); t = re.sub(r"\s+", " ", t)
    check("overview counts", "Waiting now 129" in t and "For later 1" in t and "In hand 1" in t and "Gave up 1" in t and "Failed steps, 24 hours 3" in t and "$0.25" in t, t[:600])
    check("hostile names are text", "<b>x</b>" not in b and "&lt;b&gt;x" in b)
    s, h, b = web("GET", "/panel/messages?cell=many", cookie=C); check("messages: 100 on a page", b.count("/panel/message?seq=") == 100 and "Older" in b); check("and the rest", web("GET", "/panel/messages?cell=many&page=2", cookie=C)[2].count("/panel/message?seq=") == 20)
    b = web("GET", "/panel/message?seq=1", cookie=C)[2]; check("one message, with its text", "SECRET-mailer-0" in b and "Jūrmala" in b and "Try again" in b)
    b = web("GET", "/panel/steps?end=failed", cookie=C)[2]; check("failed steps", b.count("needs_human</td>") == 0 and b.count(">failed</td>") == 3 and "NOTE-100" in b); b = web("GET", "/panel/steps?run=r_7", cookie=C)[2]; check("one run", "NOTE-7<" in b and "NOTE-77" not in b)
    b = web("GET", "/panel/money", cookie=C)[2]; check("money", "$0.25" in b and "$5.00" in b and "writer" in b)
    check("a form from elsewhere changes nothing", web("POST", "/panel/again", {"form": "x", "seq": 1}, C)[0] == 403 and row("SELECT status FROM messages WHERE seq=1")[0] == "dead")
    # a worker of the real code sleeps, the panel revives its message and rings
    for f in ("ready", "woke"): (D / f).unlink(missing_ok=True)
    ear = subprocess.Popen(["npx", "tsx", str(HERE / "node_side.mts"), "ear", str(D)], cwd=SC)
    while not (D / "ready").exists(): time.sleep(.05)
    t0 = time.time(); s = web("POST", "/panel/again", {**F, "seq": 1}, C)[0]; ear.wait(25); check("a dead message goes again and wakes the sleeping worker", s == 303 and (D / "woke").exists() and json.loads((D / "woke").read_text())["attempts"] == 0, s); print("     woken after", round(time.time() - t0, 2), "s")
    check("what is in hand cannot be tried again or dropped", web("POST", "/panel/again", {**F, "seq": 1}, C)[0] == 409 and web("POST", "/panel/drop", {**F, "seq": 1}, C)[0] == 409 and row("SELECT status FROM messages WHERE seq=1")[0] == "processing")
    check("dropped", web("POST", "/panel/drop", {**F, "seq": 2}, C)[0] == 303 and row("SELECT status FROM messages WHERE seq=2")[0] == "dropped")
    check("a pause needs a reason", web("POST", "/panel/pause", {**F, "hours": 1, "why": " "}, C)[0] == 400); web("POST", "/panel/pause", {**F, "hours": 1, "why": "moving <i>house</i>"}, C); n = node("look", D, "writer"); check("paused, for the real code too", n["paused"] == "moving <i>house</i> (boss)" and n["next"] is None, n)
    b = web("GET", "/panel", cookie=C)[2]; check("the page says so", "take nothing new" in b and "&lt;i&gt;" in b); web("POST", "/panel/go", F, C); n = node("look", D, "writer"); check("and goes on", n["paused"] is None and n["next"], n)
    b = web("POST", "/panel/keys", {**F, "name": "anna"}, C)[2]; ANNA = re.search(r"<pre>(\w{64})</pre>", b)[1]; A = login(ANNA)[0]; AW = word(A)
    check("a key that looks: sees numbers, no texts", "SECRET" not in web("GET", "/panel/message?seq=3", cookie=A)[2] and "NOTE-" not in web("GET", "/panel/steps", cookie=A)[2] and web("GET", "/panel/keys", cookie=A)[0] == 403)
    check("and changes nothing", all(web("POST", x, {"form": AW, "seq": 3, "hours": 1, "why": "x", "name": "z"}, A)[0] == 403 for x in ("/panel/pause", "/panel/go", "/panel/again", "/panel/drop", "/panel/keys", "/panel/keys/switch")) and row("SELECT status FROM messages WHERE seq=3")[0] == "pending")
    web("POST", "/panel/keys/switch", {**F, "name": "anna", "to": "off"}, C); check("switched off: out at once", web("GET", "/panel", cookie=A)[0] == 303 and login(ANNA)[1] == 401)
    b = web("GET", "/panel/journal?check=1", cookie=C)[2]; check("the journal of the panel", all(x in b for x in ("message.again", "message.dropped", "message.read", "pause", "go.on", "key.made", "key.off", "none was changed")) and "SECRET" not in b); check("CSV", web("GET", "/panel/journal.csv", cookie=C)[2].count("\n") > 10)
    with ThreadPoolExecutor(6) as ex: r = list(ex.map(lambda i: web("GET", ("/panel", "/panel/messages", "/panel/steps")[i % 3], cookie=C)[0], range(60))); check("six at once", set(r) == {200}, r)
    c = sqlite3.connect(D / "bus.sqlite"); check("the file is whole", c.execute("PRAGMA integrity_check").fetchone()[0] == "ok"); c.execute("PRAGMA user_version = 3"); c.commit(); n = c.execute("SELECT count(*) FROM messages WHERE status='dropped'").fetchone()
    check("another release: nothing read, nothing changed", web("GET", "/panel/messages", cookie=C)[0] == 503 and web("POST", "/panel/drop", {**F, "seq": 3}, C)[0] == 503 and n == c.execute("SELECT count(*) FROM messages WHERE status='dropped'").fetchone()); c.execute("PRAGMA user_version = 2"); c.commit(); c.close()
    p.terminate(); p.wait(10); p = start(PANEL_LOOK_ONLY="true"); C = login(BOSS)[0]; W = word(C); check("look only: nobody changes the queue", web("POST", "/panel/drop", {"form": W, "seq": 3}, C)[0] == 403 and "Nobody should do it" not in web("GET", "/panel/message?seq=3", cookie=C)[2])
finally:
    if p: p.terminate(); p.wait(10)
    shutil.rmtree(T)
print("FAILED:", bad) if bad else print("all passed"); sys.exit(bool(bad))
