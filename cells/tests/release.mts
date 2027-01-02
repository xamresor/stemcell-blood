// The release's own engine for the tests and the race, put together as its command line does it (scripts/cli/context.ts).
//   release.mts pump  ROOT INSTANCE CELL MAX        takes what waits, once
//   release.mts stay  ROOT INSTANCE CELL IDLE_MS    goes on until it has been quiet for so long
//   release.mts send  ROOT INSTANCE TYPE JSON KEY
//   release.mts tick  ROOT INSTANCE TYPE
//   release.mts asks  ROOT INSTANCE CELL STEP       the mark of what the model of a step is asked today
//   release.mts look  ROOT INSTANCE CELL            one look of its watcher
import { join } from "node:path";
const [does, root, instance, name, ...rest] = process.argv.slice(2) as [string, string, string, string, string];
const engine = process.env.ENGINE ?? root;   // the code; ROOT may be a folder with other workers
const { Spool, SqliteJournal, SqliteProgress, Ledger, Connections, readConnections, realClock } = await import(`${engine}/medium/src/index.ts`);
const { Cell, makeEnvelope } = await import(`${engine}/cell/src/index.ts`);
const { OrganismRegistry, cellRootOf } = await import(`${engine}/cell/src/genomes.ts`);
const { Quarantine } = await import(`${engine}/cell/src/canary.ts`);
const { loadDayLimit } = await import(`${engine}/cell/src/config.ts`);
const out = (f: string) => join(instance, "out", f);
const bus = new Spool(out("bus.sqlite")); const journal = new SqliteJournal(out("events.sqlite"));
const budget = new Ledger(out("budget.sqlite"), { ...(process.env.STEM_CELL_BUDGET ? { limitUsd: Number(process.env.STEM_CELL_BUDGET) } : { defaultLimitUsd: 5 }), dayLimitUsd: loadDayLimit(root, instance) });
const progress = new SqliteProgress(out("progress.sqlite"));
const registry = new OrganismRegistry(join(root, "registry", "cells.toml"), root, instance);
if (does === "send") {
  const body = makeEnvelope({ type: name, payload: JSON.parse(rest[0]!), source: "invoke", idempotencyKey: rest[1]! });
  for (const c of registry.consumersOf(name)) bus.enqueue(c.name, { idemKey: rest[1]!, type: name, body: JSON.stringify(body) });
} else if (does === "tick") {
  const { makeTick, fanOut } = await import(`${engine}/cell/src/index.ts`);
  fanOut(bus, registry, "pulse", makeTick({ type: name, period: "day", nowMs: Date.now() }), { recordOutput: "if-new" });
} else if (does === "asks") {
  const { pupilOf } = await import(`${engine}/cell/src/lesson.ts`);
  process.stdout.write(pupilOf({ orgRoot: root, instanceRoot: instance }, name, rest[0]!).question);
} else {
  process.env.STEM_CELL_INSTANCE = instance;
  const { chosenModels } = await import(`${engine}/scripts/cli/context.ts`);
  const model = chosenModels();   // its own choice: the variables, the list of this machine, or nobody
  const tools = new Connections(readConnections(out("config/connections.json")), { env: process.env });
  const cell = await Cell.open({ cellRoot: cellRootOf(root, instance, name), orgRoot: root, instanceRoot: instance, registry, quarantine: new Quarantine(out("quarantine.json")), medium: { delivery: bus, journal, budget, clock: realClock, progress, tools, ...model } });
  const say = (r: any) => console.log(`  ${name}: ${r.status}${r.error ? ` — ${r.error}` : ""}`);
  if (does === "look") { const { Watch } = await import(`${engine}/cell/src/watch.ts`); console.log(`  ${name}: ${(await (await Watch.of(cell, { delivery: bus, journal, budget, clock: realClock, progress } as any))!.turn()).sent.length} new`); }
  else if (does === "pump") for (const r of await cell.pump(Number(rest[0]))) say(r);
  else for (let last = Date.now(); Date.now() - last < Number(rest[0]); ) {
    const got = await cell.pump(1); got.forEach(say);
    if (got.some((r: any) => !r.deferred)) last = Date.now(); else await new Promise((r) => setTimeout(r, 5));
  }
}
if (does !== "send" && does !== "tick") setTimeout(() => process.exit(), 100).unref();   // a service that is still open must not keep it
for (const s of [bus, journal, budget, progress]) s.close();
