#!/usr/bin/env python3
"""How much the queue carries: the same file format, the same settings, the worker in Node against the worker in Blood.

  python3 race/peak.py rate [WAITING] [ROUNDS]        short tasks: WAITING (500) of them lie in the queue, one worker takes and
                                                      settles them; both programs in turn, a new file each round
  python3 race/peak.py hold blood|node WORKERS [MS]   tasks that last MS (1000), as when a worker waits for a model: how many
                                                      are in work at the same moment, and the memory of all workers together
One worker does one task at a time, as in Stem Cell. All workers of `hold` live under one memory limit (LIMIT, 4G).
On a disk a short task is mostly the disk: it waits twice until it is written. AT=/dev/shm keeps the file in memory and shows
the programs themselves. Nobody else may write to the file while `rate` runs: the one who waits for a busy file sleeps."""
import os, pathlib, shutil, sqlite3, statistics, subprocess, sys, time
here = pathlib.Path(__file__).resolve().parent; stem = os.environ.get("STEM_CELL", str(here / "../../stem-cell")); stem = os.path.realpath(stem)
spool = f"{stem}/dist/medium/src/spool.js"; blood = str(here / "../out-stem")
env = {**os.environ, "STEM_CELL": stem, **({"SPOOL": spool} if os.path.exists(spool) else {})}
run = {"blood": [blood], "node": ["node", str(here / "node-side.mts")] if "SPOOL" in env else ["node", "--import", f"{stem}/node_modules/tsx/dist/loader.mjs", str(here / "node-side.mts")]}
mode = sys.argv[1]; d = pathlib.Path(os.environ.get("AT", str(here))) / f"db.peak-{os.getpid()}"; d.mkdir(); db = d / "bus.sqlite"
def fill(db, many):
    subprocess.run([blood, "put", db, "w", "first", "1"], check=True)          # makes the file with its schema
    q = sqlite3.connect(db); t = int(time.time() * 1000)
    q.executemany("INSERT INTO messages (to_cell, idem_key, type, body, created_at) VALUES ('w', ?, 'task.demo', '{\"n\":1}', ?)", ((f"k{i}", t) for i in range(many - 1))); q.commit(); q.close()
if mode == "rate":
    many = int(sys.argv[2]) if len(sys.argv) > 2 else 500; rounds = int(sys.argv[3]) if len(sys.argv) > 3 else 5; got = {"blood": [], "node": []}
    try:
        for r in range(rounds):
            for side in ("blood", "node") if r % 2 else ("node", "blood"):
                f = d / f"{side}{r}.sqlite"; fill(f, many)
                rows = [x.split() for x in subprocess.run([*run[side], "work", f, "w", "x"], env=env, capture_output=True, text=True, check=True).stdout.splitlines()]
                assert len(rows) == many and all(x[3] == "true" for x in rows), (side, len(rows))
                skip = many // 10; got[side].append((many - skip) * 1000 / max(1, int(rows[-1][5]) - int(rows[skip - 1][5])))   # without the start
        for side, x in got.items(): print(f"rate {side} waiting={many} per_second={statistics.median(x):.0f} rounds={' '.join(f'{v:.0f}' for v in x)}")
    finally: shutil.rmtree(d)
    sys.exit()
side, n = sys.argv[2], int(sys.argv[3]); ms = int(sys.argv[4]) if len(sys.argv) > 4 else 1000
try:
    fill(db, n * 3)
    cmd = f"'{blood}'" if side == "blood" else f"node '{here}/node-side.mts'" if "SPOOL" in env else f"node --import '{stem}/node_modules/tsx/dist/loader.mjs' '{here}/node-side.mts'"
    unit = f"stem-peak-{os.getpid()}"
    p = subprocess.Popen(["systemd-run", "--user", "--scope", "--quiet", f"--unit={unit}", "-p", f"MemoryMax={os.environ.get('LIMIT', '4G')}", "-p", "MemorySwapMax=0",
        "sh", "-c", f"for i in $(seq {n}); do {cmd} work '{db}' w w$i {ms} >'{d}/o'$i 2>'{d}/e'$i & done; wait"], env=env)
    time.sleep(.2); cg = next(pathlib.Path("/sys/fs/cgroup/user.slice").rglob(unit + ".scope"), None); mem = killed = 0; start = time.time(); limit = 3 + ms / 1000 * 1.3 + n * (.02 if side == "node" else .004)
    while p.poll() is None and time.time() - start < limit:
        try:
            s = dict(x.split() for x in (cg / "memory.stat").read_text().splitlines()); mem = max(mem, int(s["anon"]) + int(s["kernel"]))
            killed = int(dict(x.split() for x in (cg / "memory.events").read_text().splitlines())["oom_kill"])
        except (OSError, TypeError): break
        time.sleep(.1)
    if p.poll() is None: subprocess.run(["systemctl", "--user", "stop", unit + ".scope"], stderr=subprocess.DEVNULL)
    p.wait()
    rows = [r.split() for f in d.glob("o*") for r in f.read_text().splitlines()]; rows = [r for r in rows if len(r) == 6]
    spans = [(int(r[4]), int(r[5])) for r in rows]; now = peak = 0
    for _, step in sorted([(a, 1) for a, _ in spans] + [(b, -1) for _, b in spans]): now += step; peak = max(peak, now)
    if len(spans) < 2:   # with the memory gone the system ends them all
        print(f"{mode} {side} workers={n} none finished, memory_mb={mem / 1e6:.0f} killed={killed} files={len(list(d.glob('o*')))} errors:", next((t for f in d.glob("e*") if (t := f.read_text()[:200])), "-")); sys.exit(1)
    ends = sorted(b for _, b in spans); a, b = ends[0], ends[-1]; cut = (b - a) // 5; mid = [e for e in ends if a + cut <= e <= b - cut]
    errors = sum(1 for f in d.glob("e*") if any(w in f.read_text() for w in ("rror", "anic", "locked")))
    print(f"{mode} {side} workers={n} per_second={len(mid) * 1000 / (b - 2 * cut - a):.0f} at_once={peak} memory_mb={mem / 1e6:.0f} done={len(rows)} twice={len(rows) - len({r[0] for r in rows})} "
          f"not_settled={sum(r[3] != 'true' for r in rows)} killed={killed} errors={errors} workers_that_worked={len({r[1] for r in rows})}", flush=True)
finally: shutil.rmtree(d)
