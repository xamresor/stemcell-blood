#!/usr/bin/env python3
"""Many questions at once to pipeline-tracker, in the whole engine of both sides: the release (release.mts) and out-cells.
Each run reads the contact book, writes the answer, the journal, the record of the run and its folder. No model and no network.
Made from race/ask.py, which measures the bare worker.

  python3 tests/race.py QUESTIONS [WORKERS] [ROUNDS] [blood,release]

AT names the folder for the files (/dev/shm: no disk). LIMIT=100000 gives the worker a limit of runs in an hour, as the shipped one
has (60): then the engine has to count them before every run. The answers and the journals of both are compared at the end."""
import json, os, pathlib, shutil, signal, sqlite3, statistics, subprocess, sys, time
from book import make_book, TODAY
signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
here = pathlib.Path(__file__).resolve().parent; stem = os.path.realpath(os.environ.get("STEM_CELL", here / "../../../stem-cell")); blood = str(here / "../../out-cells"); cell = "pipeline-tracker"
asks = int(sys.argv[1]) if len(sys.argv) > 1 else 300; workers = int(sys.argv[2]) if len(sys.argv) > 2 else 1; rounds = int(sys.argv[3]) if len(sys.argv) > 3 else 3
sides = sys.argv[4].split(",") if len(sys.argv) > 4 else ["blood", "release"]; limit = os.environ.get("LIMIT")
d = pathlib.Path(os.environ.get("AT", here)) / f"db.race-{os.getpid()}"; book = d / "book"; env = {k: v for k, v in os.environ.items() if not k.startswith("STEM_CELL")} | {"ENGINE": stem}

def run(side, k):
    root = d / f"{side}{k}"; (root / "out/config/cells").mkdir(parents=True);
    (root / f"out/config/cells/{cell}.json").write_text(json.dumps({"dataDir": str(book)}))
    subprocess.run([blood, "send", "task.demo.ticket_received", "{}", "x", "--root", str(org), "--instance", str(root)], check=True, stdout=subprocess.DEVNULL); q = sqlite3.connect(root / "out/bus.sqlite"); q.execute("DELETE FROM messages")
    for i in range(asks):
        e = {"id": f"q{i}", "contextId": f"c{i}", "status": {"state": "TASK_STATE_SUBMITTED", "timestamp": "2026-09-10T08:00:00.000Z"}, "metadata": {"stemcell.contract_version": 1, "stemcell.type": "task.crm.query_requested",
             "stemcell.payload": {"chat_id": 1000 + i, "source": f"q{i}", "today": TODAY, "text": "who went quiet?"}, "stemcell.source": "race", "stemcell.idempotency_key": f"q{i}"}}
        q.execute("INSERT INTO messages (to_cell, idem_key, type, body, created_at) VALUES (?, ?, 'task.crm.query_requested', ?, ?)", (cell, f"q{i}", json.dumps(e), int(time.time() * 1000)))
    q.commit(); q.close()
    cmd = f"'{blood}' pump {cell} --max {asks} --root '{org}' --instance '{root}'" if side == "blood" else f"node --import '{stem}/node_modules/tsx/dist/loader.mjs' '{here}/release.mts' pump '{org}' '{root}' {cell} {asks}"
    unit = f"stem-race-{os.getpid()}-{side}-{k}"; began = time.time()
    p = subprocess.Popen(["systemd-run", "--user", "--scope", "--quiet", f"--unit={unit}", "-p", "MemoryMax=3G", "-p", "MemorySwapMax=0", "sh", "-c", f"for i in $(seq {workers}); do {cmd} >'{root}/o'$i 2>'{root}/e'$i & done; wait"], env=env)
    time.sleep(.1); cg = next(pathlib.Path("/sys/fs/cgroup/user.slice").rglob(unit + ".scope"), None); mem = 0; cpu = 0.0
    while p.poll() is None:
        try: s = dict(x.split() for x in (cg / "memory.stat").read_text().splitlines()); mem = max(mem, int(s["anon"]) + int(s["kernel"])); cpu = int((cg / "cpu.stat").read_text().split()[1]) / 1e6
        except (OSError, TypeError): pass
        time.sleep(.02)
    wall = time.time() - began; err = "".join(f.read_text()[:400] for f in root.glob("e*") if f.is_file()); q = sqlite3.connect(root / "out/bus.sqlite")
    got = {key: json.loads(body)["metadata"]["stemcell.payload"]["text"] for key, body in q.execute("SELECT idem_key, body FROM messages WHERE to_cell = 'telegram-gateway'")}
    left = q.execute("SELECT COUNT(*) FROM messages WHERE to_cell = ? AND status <> 'done'", (cell,)).fetchone()[0]; q.close(); assert left == 0 and len(got) == asks, (side, left, len(got), err)
    assert len(list((root / "runs" / cell).iterdir())) == asks, side
    q = sqlite3.connect(root / "out/events.sqlite"); log = []; times = []
    for body, in q.execute("SELECT body FROM events ORDER BY json_extract(body, '$.runId'), seq"): b = json.loads(body); ms = b.pop("ms"); t = time.mktime(time.strptime(b["ts"][:19], "%Y-%m-%dT%H:%M:%S")) * 1000 + int(b.pop("ts")[20:23]); times += [t - ms, t]; log.append(json.dumps(b, ensure_ascii=False))
    q.close(); assert len(log) == 3 * asks, (side, len(log)); (None if os.environ.get("KEEP") else shutil.rmtree(root)); return (max(times) - min(times)) / 1000, wall, mem / 1e6, cpu, got, log

d.mkdir(parents=True); make_book(book); org = d / "org"; t = org / "genome" / cell / "cell.toml"   # the shipped workers, and this one without its limits
for x in ("config", "registry", "genome"): shutil.copytree(f"{stem}/{x}", org / x, ignore=shutil.ignore_patterns("node_modules", "test"))
lines = [l for l in t.read_text().splitlines() if not l.startswith(("max_runs_per_hour", "queue_limit"))]; at = next(i for i, l in enumerate(lines) if l.startswith("consumes")); t.write_text("\n".join(lines[:at] + ([f"max_runs_per_hour = {limit}"] if limit else []) + lines[at:]) + "\n")
seen = {s: [] for s in sides}; answers = journal = None
try:
    for k in range(rounds):
        for s in sides[k % len(sides):] + sides[:k % len(sides)]:
            *numbers, got, log = run(s, k); seen[s].append(numbers); answers = answers or got; journal = journal or log
            if got != answers or log != journal: a = next((x for x in zip(log, journal) if x[0] != x[1]), None); print("DIFFERENT", s, a); sys.exit(1)
    for s, v in seen.items():
        t, wall, _, cpu = (statistics.median(x[i] for x in v) for i in range(4)); print(f"{s:7} questions={asks} workers={workers} per_second={asks / t:.0f} ms_each={t * 1000 * workers / asks:.1f} with_start={wall:.2f}s memory_mb={max(x[2] for x in v):.0f} cpu_s={cpu:.1f} rounds={' '.join(f'{x[0]:.2f}' for x in v)}")
    print(f"answers: {asks} from each side, all the same; journals: {len(journal)} lines, the same")
finally:
    if not os.environ.get("KEEP"): shutil.rmtree(d, ignore_errors=True)
