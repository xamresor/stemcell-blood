// The other side of the panel's test: the real Stem Cell code makes the files, and answers what it sees in them.
import { writeFileSync } from "node:fs";
const M = process.env.STEM_CELL ?? process.cwd();
const { Spool, Ledger, SqliteJournal } = await import(`${M}/medium/src/index.ts`);
const [cmd, dir] = process.argv.slice(2);
const bus = new Spool(`${dir}/bus.sqlite`);
const wire = (k: string, body: unknown = { k }) => ({ idemKey: k, type: "task.demo", body: JSON.stringify(body) });
if (cmd === "make") {
  for (const w of ["mailer", "writer", "<b>x</b>"]) for (let i = 0; i < 4; i++) bus.enqueue(w, wire(`${w}-${i}`, { text: `SECRET-${w}-${i}`, lat: "Jūrmala" }));
  bus.enqueue("mailer", wire("tomorrow"), 86_400_000);
  for (let i = 0; i < 120; i++) bus.enqueue("many", wire(`many-${i}`));
  const d = bus.claimNext("mailer")!; bus.bury(d.seq); // gave up
  const ok = bus.claimNext("writer")!; bus.complete(ok.seq, ok.attempts);
  bus.claimNext("writer"); // in hand
  const led = new Ledger(`${dir}/budget.sqlite`, { limitUsd: 5 });
  const h = led.authorize("writer", 0.5)!; led.capture(typeof h === "string" ? h : ((h as any).holdId ?? (h as any).id), 0.25);
  const j = new SqliteJournal(`${dir}/events.sqlite`);
  const ts = () => new Date().toISOString();
  for (let i = 0; i < 130; i++) j.append({ ts: ts(), runId: `r_${i}`, cell: "writer", step: "ask", executor: "model", ms: 12, outputHash: "", status: i % 50 ? "ok" : "failed", note: `NOTE-${i}` } as never);
  console.log(JSON.stringify({ dead: d.seq, held: 7 }));
} else if (cmd === "ear") {
  // what a sleeping worker does: waits for the bell, then takes what is there
  const stop = bus.onWork(() => { const c = bus.claimNext("mailer", "mailer-0"); if (c) { writeFileSync(`${dir}/woke`, JSON.stringify(c)); stop(); process.exit(0); } });
  writeFileSync(`${dir}/ready`, ""); setTimeout(() => process.exit(1), 20_000);
} else console.log(JSON.stringify({ paused: bus.paused() ?? null, next: bus.claimNext(process.argv[4]!) ?? null }));
