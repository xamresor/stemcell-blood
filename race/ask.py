#!/usr/bin/env python3
"""Many questions at once to one real cell, pipeline-tracker: "who is overdue, who went quiet?". For each question it reads
the contact book from the disk, counts the days and writes the answer into the queue. No model and no network.

  python3 race/ask.py QUESTIONS [WORKERS] [ROUNDS] [blood,steps,engine]

blood   the cell in Blood (`stem track`); it keeps the journal of steps and runs, as the release does
steps   its own steps on Node in the same bare loop
engine  its own steps on Node inside the whole engine, as the release runs it; it keeps the journal and also writes two files for each run
All questions lie in the queue before the first worker starts. The answers of all sides are compared letter by letter, and so are
the journals of blood and engine (without times and durations)."""
import json, os, pathlib, random, shutil, signal, sqlite3, statistics, subprocess, sys, time
signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))   # the folder is removed also when somebody stops the race
here = pathlib.Path(__file__).resolve().parent; stem = os.path.realpath(os.environ.get("STEM_CELL", here / "../../stem-cell")); env = {**os.environ, "STEM_CELL": stem}
asks = int(sys.argv[1]) if len(sys.argv) > 1 else 500; workers = int(sys.argv[2]) if len(sys.argv) > 2 else 1; rounds = int(sys.argv[3]) if len(sys.argv) > 3 else 3
sides = sys.argv[4].split(",") if len(sys.argv) > 4 else ["blood", "steps", "engine"]; blood = str(here / "../out-stem"); cell = "pipeline-tracker"; TODAY = "2026-09-10"
d = pathlib.Path(os.environ.get("AT", here)) / f"db.ask-{os.getpid()}"; book = d / "book"

def make_book():
    r = random.Random(7); day = lambda ago: time.strftime("%Y-%m-%d", time.gmtime(1788998400 + 86400 - ago * 86400))   # ago days before TODAY
    first, last = "Anna Jānis Māra Bo Елена Pēteris Ilze Megan Oskars Līga".split(), "Bērziņš Li Kalniņa Baum Moritz Ozols Иванова Berg Liepa Krūmiņš".split()
    w = lambda p, x: (p.parent.mkdir(parents=True, exist_ok=True), p.write_text(json.dumps(x, ensure_ascii=False)))
    for i in range(40): w(book / f"company/co_{i}.json", {"id": f"co_{i}", "name": f"Firm {i}", "status": "client", "created": day(300), "updated": day(300)})
    for i in range(200):
        p = {"id": f"p_{i}", "first_name": r.choice(first), "last_name": f"{r.choice(last)} {i}", "emails": [f"p{i}@example.org"], "phones": [], "skills": ["sql", "sales"], "tags": [], "status": r.choice(["active"] * 5 + ["do_not_contact"]),
             "gdpr": {"legal_basis": "legitimate_interest", "source_of_data": "owner_note", "outcome_status": "active", "last_contact_date": day(r.randrange(200)), "delete_after": "2029-01-01"}, "created": day(200), "updated": day(200)}
        if r.random() < .7: p["current_title"] = r.choice(["Founder", "Buyer", "HR"])
        if r.random() < .6: p["current_company_id"] = f"co_{r.randrange(40)}"
        if p["status"] != "active": p["gdpr"]["do_not_contact"] = True
        w(book / f"person/p_{i}.json", p)
    for i in range(60): w(book / f"assignment/as_{i}.json", {"id": f"as_{i}", "ref": f"R{i}", "role_title": f"Workshop {i}", "client_company_id": f"co_{i % 40}", "client_contact_ids": [], "engagement_type": "training", "status": "open", "target_company_ids": [], "opened": day(60)})
    cands = []
    for i in range(150):
        c = {"id": f"cd_{i}", "person_id": f"p_{r.randrange(200)}", "assignment_id": f"as_{r.randrange(60)}", "role_on_mandate": "candidate", "stage": r.choice(["Sourced", "Contacted", "Interview", "Offer", "Placed"]), "created": day(90), "updated": day(r.randrange(60))}
        if r.random() < .4: c["next_action_date"] = day(r.randrange(-12, 12))
        if r.random() < .7: c["last_activity_at"] = day(r.randrange(60)) + "T12:00:00Z"
        if r.random() < .1: c["disqualify_reason"] = "price"
        cands.append(c)
    w(book / "candidacies.json", cands)
    w(book / "activities.json", [{"id": f"act_{i}", "type": "note", "body": r.choice(["send the  proposal deck", "piezvanīt par līgumu", "ping about the dates\nand the room", "garš teksts " * 30]), "date": day(20) + "T12:00:00Z",
        "parent_type": r.choice(["person", "candidacy", "assignment", "company"]), "parent_id": "", "follow_up_date": day(r.randrange(-12, 25)), "done": r.random() < .4} for i in range(200)])
    acts = json.loads((book / "activities.json").read_text())
    for a in acts: a["parent_id"] = {"person": f"p_{r.randrange(200)}", "candidacy": f"cd_{r.randrange(150)}", "assignment": f"as_{r.randrange(60)}", "company": f"co_{r.randrange(45)}"}[a["parent_type"]]
    w(book / "activities.json", acts)

def run(side, k):
    root = d / f"{side}{k}"; (root / "out/config/cells").mkdir(parents=True); db = root / "out/bus.sqlite"
    if side == "engine":
        shutil.copytree(f"{stem}/genome/{cell}", root / "genome" / cell); t = root / "genome" / cell / "cell.toml"
        t.write_text("\n".join(l for l in t.read_text().splitlines() if not l.startswith(("max_runs_per_hour", "queue_limit"))) + "\n")   # the release lets it run 60 times an hour
        (root / "out/config/organism.json").write_text('{"effects_allow": [], "budget_usd_per_day": 5}'); (root / f"out/config/cells/{cell}.json").write_text(json.dumps({"dataDir": str(book)}))
    subprocess.run([blood, "depth", str(db), "x"], check=True, stdout=subprocess.DEVNULL); q = sqlite3.connect(db); now = int(time.time() * 1000)
    for i in range(asks):
        e = {"id": f"q{i}", "contextId": f"c{i}", "status": {"state": "TASK_STATE_SUBMITTED", "timestamp": "2026-09-10T08:00:00.000Z"}, "metadata": {"stemcell.contract_version": 1, "stemcell.type": "task.crm.query_requested",
             "stemcell.payload": {"chat_id": 1000 + i, "source": f"q{i}", "today": TODAY, "text": "who went quiet?"}, "stemcell.source": "race", "stemcell.idempotency_key": f"q{i}"}}
        q.execute("INSERT INTO messages (to_cell, idem_key, type, body, created_at) VALUES (?, ?, 'task.crm.query_requested', ?, ?)", (cell, f"q{i}", json.dumps(e), now))
    q.commit(); q.close()
    node = f"node --import '{stem}/node_modules/tsx/dist/loader.mjs' '{here}/cell-node.mts' {side} '{db}' '{book}' w$i '{root}'"; cmd = f"'{blood}' track '{db}' '{book}' w$i" if side == "blood" else node
    unit = f"stem-ask-{os.getpid()}-{side}-{k}"
    p = subprocess.Popen(["systemd-run", "--user", "--scope", "--quiet", f"--unit={unit}", "-p", "MemoryMax=3G", "-p", "MemorySwapMax=0", "sh", "-c", f"for i in $(seq {workers}); do {cmd} >'{root}/o'$i 2>'{root}/e'$i & done; wait"], env=env)
    time.sleep(.15); cg = next(pathlib.Path("/sys/fs/cgroup/user.slice").rglob(unit + ".scope"), None); mem = 0; cpu = 0.0
    while p.poll() is None:
        try: s = dict(x.split() for x in (cg / "memory.stat").read_text().splitlines()); mem = max(mem, int(s["anon"]) + int(s["kernel"])); cpu = int((cg / "cpu.stat").read_text().split()[1]) / 1e6
        except (OSError, TypeError): pass
        time.sleep(.05)
    rows = [r.split() for f in root.glob("o*") if f.is_file() for r in f.read_text().splitlines()]; err = "".join(f.read_text()[:300] for f in root.glob("e*") if f.is_file())
    assert len(rows) == asks and all(r[3] == "true" for r in rows), (side, len(rows), err)
    q = sqlite3.connect(db); got = {}
    for key, body in q.execute("SELECT idem_key, body FROM messages WHERE to_cell = 'telegram-gateway'"): b = json.loads(body); b = b["metadata"]["stemcell.payload"] if "metadata" in b else b; got[key] = (b["chat_id"], b["text"])
    left = q.execute("SELECT COUNT(*) FROM messages WHERE to_cell = ? AND status <> 'done'", (cell,)).fetchone()[0]; q.close(); assert left == 0 and len(got) == asks, (side, left, len(got), err)
    log = []
    if side != "steps":
        q = sqlite3.connect(root / "out/events.sqlite")
        for *head, body in q.execute("SELECT cell, step, kind, body FROM events ORDER BY json_extract(body, '$.runId'), seq"): b = json.loads(body); assert b.pop("ts") and b.pop("ms") >= 0; log.append([*head, json.dumps(b)])
        q.close(); assert len(log) == 3 * asks, (side, len(log))
    return (max(int(r[5]) for r in rows) - min(int(r[4]) for r in rows)) / 1000, mem / 1e6, cpu, got, log

d.mkdir(); make_book(); seen = {s: [] for s in sides}; answers = journal = None
try:
    for k in range(rounds):
        for s in sides[k % len(sides):] + sides[:k % len(sides)]:
            t, mem, cpu, got, log = run(s, k); seen[s].append((t, mem, cpu)); answers = answers or got; journal = journal or log
            if log and log != journal: a = next(i for i, x in enumerate(log) if x != journal[i]); print("JOURNAL DIFFERENT", s, "\n", log[a], "\n", journal[a]); sys.exit(1)
            if got != answers: a = next(x for x in got if got[x] != answers.get(x)); print("DIFFERENT", s, a, "\n", got[a], "\n", answers.get(a)); sys.exit(1)
    for s, v in seen.items():
        t = statistics.median(x[0] for x in v); print(f"{s:7} questions={asks} workers={workers} all_answered_in={t:.2f}s per_second={asks / t:.0f} ms_each={t * 1000 * workers / asks:.1f} memory_mb={max(x[1] for x in v):.0f} cpu_s={statistics.median(x[2] for x in v):.1f} rounds={' '.join(f'{x[0]:.2f}' for x in v)}")
    print(f"answers: {asks} from each side, all the same, {len(next(iter(answers.values()))[1])} characters each" + (f"; journals: {len(journal)} lines, the same" if {'blood', 'engine'} <= set(sides) else ""))
finally: shutil.rmtree(d)
