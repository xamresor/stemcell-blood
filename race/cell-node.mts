// The Node half of race/ask.py: the cell pipeline-tracker, its own steps as they are in the release.
//   cell-node.mts steps  DB BOOK WHO         a bare loop around the steps, the same loop as `stem track`
//   cell-node.mts engine DB BOOK WHO ROOT    the whole engine of Stem Cell around them: journal, record of every run, trust
const at = process.env.STEM_CELL!;
const [how, db, book, who, root] = process.argv.slice(2) as [string, string, string, string, string];
const { Spool, SqliteJournal, Ledger, realClock } = await import(`${at}/medium/src/index.ts`);
const bus = new Spool(db); const name = "pipeline-tracker"; let last = Date.now();
const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));
if (how === "steps") {
  const collect = (await import(`${at}/genome/${name}/steps/collect-step.ts`)).default;
  const notify = (await import(`${at}/genome/${name}/steps/notify-step.ts`)).default;
  last = Date.now();
  while (Date.now() - last < 2000) {
    const c = bus.claimNext(name);
    if (!c) { await sleep(5); continue; }
    const taken = Date.now(); const input = JSON.parse(c.body).metadata["stemcell.payload"];
    const ctx: any = { runId: input.source, type: "task.crm.query_requested", input, state: {}, config: { dataDir: book }, paths: { cellRoot: "/" } };
    ctx.state.collect = (await collect(ctx)).output;
    for (const e of (await notify(ctx)).output.emit) bus.enqueue("telegram-gateway", { idemKey: e.idempotency_key, type: e.type, body: JSON.stringify(e.payload) });
    const settled = bus.complete(c.seq, c.attempts); last = Date.now();
    console.log(c.seq, who, c.attempts, settled, taken, last);
  }
} else {
  const { Cell, StaticRegistry } = await import(`${at}/cell/src/index.ts`);
  const journal = new SqliteJournal(`${root}/out/events.sqlite`); const budget = new Ledger(`${root}/out/budget.sqlite`);
  const one = (name: string, consumes: string[], produces: string[]) => ({ name, domain: "crm", workflow: name, consumes, produces, cell_contract_version: 1 });
  const registry = new StaticRegistry([one(name, ["task.crm.query_requested"], ["task.comms.telegram_reply_requested"]), one("telegram-gateway", ["task.comms.telegram_reply_requested"], [])]);
  const cell = await Cell.open({ cellRoot: `${root}/genome/${name}`, orgRoot: at, instanceRoot: root, registry, medium: { delivery: bus, journal, budget, clock: realClock } });
  last = Date.now();
  while (Date.now() - last < 2000) {
    const taken = Date.now(); const [r] = await cell.pump(1);
    if (!r) { await sleep(5); continue; }
    last = Date.now(); console.log(r.runId, who, 0, r.status === "ok", taken, last);
    if (r.status !== "ok") console.error(r.error);
  }
  journal.close(); budget.close();
}
bus.close();
