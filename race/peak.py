#!/usr/bin/env python3
"""How much the queue carries: the same file format, the same settings, the worker in Node against the worker in Blood.

  python3 race/peak.py rate blood|node WORKERS        short tasks: taken and settled per second, every one a commit on disk
  python3 race/peak.py hold blood|node WORKERS [MS]   tasks that last MS (1000), as when a worker waits for a model: how many
                                                      are in work at the same moment, and the memory of all workers together
One worker does one task at a time, as in Stem Cell. All workers of a run live under one memory limit (LIMIT, 4G).
A rate on a disk is mostly the disk: every step waits until it is written. AT=/dev/shm keeps the file in memory and shows the
programs themselves."""
import os, pathlib, shutil, sqlite3, subprocess, sys, time
here = pathlib.Path(__file__).resolve().parent; stem = os.environ.get("STEM_CELL", str(here / "../../stem-cell")); stem = os.path.realpath(stem)
mode, side, n = sys.argv[1], sys.argv[2], int(sys.argv[3]); ms = int(sys.argv[4]) if len(sys.argv) > 4 else 1000
spool = f"{stem}/dist/medium/src/spool.js"; blood = str(here / "../out-stem")
env = {**os.environ, "STEM_CELL": stem, **({"SPOOL": spool} if os.path.exists(spool) else {})}
d = pathlib.Path(os.environ.get("AT", str(here))) / f"db.peak-{os.getpid()}"; d.mkdir(); db = d / "bus.sqlite"
try:
    subprocess.run([blood, "put", db, "w", "first", "1"], check=True)          # makes the file with its schema
    q = sqlite3.connect(db, timeout=20, isolation_level=None); q.execute("PRAGMA synchronous = FULL"); made = 0; deep = 300 if mode == "rate" else n * 3
    def feed():   # the queue stays as long as it is in life: some hundred messages wait, never thousands
        global made
        q.execute("BEGIN IMMEDIATE"); left = q.execute("SELECT COUNT(*) FROM messages WHERE to_cell = 'w' AND status = 'pending'").fetchone()[0]; t = int(time.time() * 1000)
        q.executemany("INSERT INTO messages (to_cell, idem_key, type, body, created_at) VALUES ('w', ?, 'task.demo', '{\"n\":1}', ?)", ((f"k{made + i}", t) for i in range(deep - left))); made += max(0, deep - left); q.execute("COMMIT")
    feed()
    cmd = f"'{blood}'" if side == "blood" else f"node '{here}/node-side.mts'" if "SPOOL" in env else f"node --import '{stem}/node_modules/tsx/dist/loader.mjs' '{here}/node-side.mts'"
    unit = f"stem-peak-{os.getpid()}"; hold = str(ms) if mode == "hold" else ""
    p = subprocess.Popen(["systemd-run", "--user", "--scope", "--quiet", f"--unit={unit}", "-p", f"MemoryMax={os.environ.get('LIMIT', '4G')}", "-p", "MemorySwapMax=0",
        "sh", "-c", f"for i in $(seq {n}); do {cmd} work '{db}' w w$i {hold} >'{d}/o'$i 2>'{d}/e'$i & done; wait"], env=env)
    time.sleep(.2); cg = next(pathlib.Path("/sys/fs/cgroup/user.slice").rglob(unit + ".scope"), None); mem = killed = 0; start = time.time(); limit = 6 if mode == "rate" else 3 + ms / 1000 * 1.3 + n * (.02 if side == "node" else .004)
    while p.poll() is None and time.time() - start < limit:
        try:
            s = dict(x.split() for x in (cg / "memory.stat").read_text().splitlines()); mem = max(mem, int(s["anon"]) + int(s["kernel"]))
            killed = int(dict(x.split() for x in (cg / "memory.events").read_text().splitlines())["oom_kill"])
        except (OSError, TypeError): break
        for _ in range(5):
            if mode == "rate": feed()
            time.sleep(.02)
    if p.poll() is None: subprocess.run(["systemctl", "--user", "stop", unit + ".scope"], stderr=subprocess.DEVNULL)
    p.wait(); q.close()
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
