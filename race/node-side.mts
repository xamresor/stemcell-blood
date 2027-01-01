// The Node half of the race: the Spool of Stem Cell itself, used as it is.
const { Spool } = await import(process.env.SPOOL ?? `${process.env.STEM_CELL}/medium/src/spool.ts`);
// put DB CELL WHO N | work DB CELL WHO [HOLD] | check DB
const [what, db, cell, who, n] = process.argv.slice(2) as [string, string, string, string, string];
const bus = new Spool(db);
if (what === "put") for (let i = 0; i < Number(n); i++) bus.enqueue(cell, { idemKey: `${who}-${i}`, type: "task.demo", body: JSON.stringify({ n: i }) });
if (what === "work") {
  let last = Date.now();
  while (Date.now() - last < 2000) {
    const c = bus.claimNext(cell);
    if (c) {
      const taken = Date.now();
      if (n) await new Promise((r) => setTimeout(r, Number(n)));
      const settled = bus.complete(c.seq, c.attempts);
      console.log(c.seq, who, c.attempts, settled, taken, (last = Date.now()));
    }
    else await new Promise((r) => setTimeout(r, 5));
  }
}
if (what === "check") {
  const { openDatabase } = await import(`${process.env.STEM_CELL}/medium/src/sqlite.ts`);
  const d = openDatabase(db, { readOnly: true });
  console.log(JSON.stringify([d.prepare("PRAGMA integrity_check").get(), d.prepare("PRAGMA user_version").get(), d.prepare("SELECT status, COUNT(*) n, MAX(attempts) a FROM messages GROUP BY status").all()]));
}
bus.close();
