# The workers of Stem Cell in Blood

One program, `out-cells`, takes messages from the queue of Stem Cell and runs the workers ("cells") without Node. It uses
the same files as the release: the queue, the journal, the budget, the progress of a message, the settings and the records
of the runs. So both engines can work on one installation at the same time.

Ported: the workers marked so in the table of the 42 below. A worker whose steps are Python programs runs as it
is. Every other worker is refused with the reason, and never run half.

## Build and run

Blood 0.0.30. The tests look for the release in `../../stem-cell`; `STEM_CELL` names another place.

```
./build.sh            # checks and builds ../out-cells; one to two minutes on a laptop that does other things too
./build.sh check      # only checks
blood test            # the unit tests, engine_tests.blood

../out-cells list --root RELEASE                    # every worker, and what is missing for it
../out-cells pump [WORKER] --max 10 --root RELEASE --instance HOME
../out-cells stay [WORKER] --root RELEASE --instance HOME     # goes on; --idle MS ends it after a quiet time
../out-cells send TYPE JSON KEY …                   # puts a message on the wire
../out-cells tick TYPE …                            # announces an occasion now
../out-cells due                                    # announces what has come round in out/config/schedule.json; 3 = nothing
../out-cells look WORKER                            # one look of a watcher, for example into the chat of Telegram
```

`RELEASE` holds `config/`, `genome/` and `registry/`. `HOME` holds `out/`, `runs/` and the owner's `genome/`. The pages and
the settings stay with the release: its console shows what a worker in Blood has written, because the files are the same.

Which model is asked is decided as in the release: the owner's word for this worker (`model` in its settings, or in
`out/config/organism.json`) when it names an entry of `out/config/models.json`; then `STEM_CELL_MODEL_CMD` (`claude`, `codex`,
`ollama`, or a program that answers like `claude -p`); then the default of that list; else nobody. The budget is the one of the
release (`STEM_CELL_BUDGET`, `budget_usd_per_day`).

## What is where

| File | What it does | In the release |
|---|---|---|
| `main.blood` | the commands, and which service sees which file | `scripts/cli/` |
| `engine/cell.blood` | one message from claim to settle | `cell/src/runtime.ts` |
| `engine/engine.blood` | the steps of one run, and their lines in the journal | `steps.ts` |
| `engine/table.blood` | **which code stands behind which step** | the field `module` |
| `engine/step.blood` | what a step gets and gives: `Ctx`, `Done`, `letter` | `StepContext`, `StepResult` |
| `engine/model.blood`, `answers.blood` | the executor `ai`, the call, files in the answer, cases | `executors.ts`, `model-cli.ts`, `files.ts`, `cases.ts`, `wait.ts` |
| `engine/models.blood` | which model; Codex in its jail, Ollama, a service with the API of OpenAI, prices | `scripts/cli/context.ts`, `model-codex.ts`, `model-ollama.ts`, `model-openai.ts`, `model-price.ts`, `model-list.ts` |
| `engine/purse.blood`, `spend.blood` | the budget | `ledger.ts`, `spend.ts` |
| `engine/kept.blood` | how far a message has got, so that an answer is paid for once | `progress.ts` |
| `engine/worker.blood` | a step in another language: one line of JSON in, one out | `worker.ts` |
| `engine/views.blood` | the executor `observe`, and which view is which | `observe.ts` |
| `engine/runs_view.blood`, `inbox.blood`, `organism.blood`, `anatomy.blood`, `report.blood` | the views `runs`, `inbox`, `organism` and `codes`, `cell`, `report` | `view-runs.ts`, `projections.ts`, `observe.ts`, `view-anatomy.ts`, `view-report.ts`, `diagnostics.ts` |
| `engine/standing.blood`, `price.blood` | where a step stands on its way to code, and what an answer costs | `lesson.ts`, `learned.ts`, `spend.ts` |
| `engine/shadow.blood`, `compare.blood` | two answers to one question: `shadow`, `canary`, `compare`, and code that asks for the model | `steps.ts`, `canary.ts`, `compare.ts` |
| `engine/page.blood`, `question.blood`, `gaps.blood` | what the pages share: signs, ages, days in a time zone; a question to a person; `trim` as JavaScript does it | the same functions in the steps that draw; the language itself |
| `engine/jail.blood`, `surroundings.blood` | the walls around a step and a model (`bwrap`), and which secrets a worker sees | `sandbox.ts`, `own-process.ts`, `secrets.ts` |
| `engine/web.blood`, `keys.blood` | HTTP and HTTPS, each certificate checked; signatures with the key of this machine | `fetch` and `node:crypto` |
| `engine/mcp.blood`, `connections.blood` | outside services: the executor `tool` and the services of a model | `mcp-client.ts`, `connections.ts` |
| `engine/receipts.blood` | one file for each thing that was done outside | `receipt.ts` |
| `engine/watch.blood`, `schedule.blood` | a worker that looks at a place all the time; what has come round | `watch.ts`, `schedule.ts` |
| `engine/in_words.blood`, `pages.blood` | a table as a person reads it; the text of a web page | copies in the workers |
| `engine/lease.blood` | a thread that renews the lease while a step works | `runtime.ts` |
| `engine/js.blood` | numbers, lengths and objects as JavaScript writes them | the language itself |
| `engine/words.blood` | expressions, white space and dates as in JavaScript (`cells.rx`), `cells.ask_person`, `cells.embedded` for a page, `cells.ask_program` | the language itself, `execFile` |
| `engine/letters.blood` | names made comparable, and file names out of them | `norm` and `slug` of the workers |
| `engine/cards.blood` | the contact book on the disk, used by five workers | `store.ts`, `cards.ts` of these workers |
| `genome/NAME/` | `cell.toml` and `config.json` as in the release, and the steps in `steps.blood` | `genome/NAME/` |
| `stem/` | a copy of `../stem`, made by `build.sh`: the queue and the journal. Change it at home | `medium/src/` |

## How to port a worker

1. Look at `../out-cells list`. It names what is missing. `this program has no code for it` is your work. Any other word
   (`view …`, `once`, `args`) is work in the engine, and it comes first.
2. Copy `cell.toml` and `config.json` from the release to `genome/NAME/`. Do not change them. `build.sh` takes the version out
   of it, and a folder with another version is not run with your steps.
3. Write `genome/NAME/steps.blood` with `namespace cells.NAME` (`-` becomes `_`). One function for each step:
   ```
   pub fn collect(ctx: cells.Ctx) -> cells.Done needs { std.sys.Fs, stem.Now } fails { cells.Trouble } { … }
   ```
   `needs` says what the step may touch. The queue, the journal and the budget are not offered at all.
4. Add the steps to `engine/table.blood` in three places: the `enum`, `find_code`, `run_code`. The compiler names a forgotten
   arm of the last one. A worker that watches is also named in `has_eyes` and `run_look`.
5. Take what the step returns from the release, name by name and **in the same order**: the mark of the output is made from its
   JSON. Build objects with `cells.Obj`, lists with `cells.list` or `cells.texts`.
6. Read input, settings and earlier steps with `cells.said` (`String(v ?? fallback)`), `cells.num_in`, `cells.list_in`,
   `ctx.gave("step")`. For lengths and cuts use `cells.js_len` and `cells.cut`: JavaScript counts some signs as two.
7. An error: `fail cells.Trouble.Failed { message }` is tried again. `cells.Done { person: .Some(why), … }` hands the run to a
   person. `Trouble.Fault` carries a code of the manifest.
8. Add a case to `tests/diff.py`: a function that puts messages and settings there and runs the worker. It runs twice, and the
   test compares everything that is left. Take odd input too: nothing, a wrong type, a long text, `<b>`, Cyrillic.
9. Done means: `./build.sh`, `blood test` and `python3 tests/diff.py` pass. Then change the row in the table below.

A page is one long text. Copy the fixed head of the page into a `r#"…"#` text, and let the test find the rest. Better: call the
release's own function with marks in the place of the values, and cut its page there. `page.blood` of `crm-view`, `code-graph`,
`code-graph-query` and `doc-search` is made so.

A step that returns `needsHuman` and no `output` in the release: `fail cells.Trouble.Person { message }`. One with an output,
also with `output: null`: `cells.ask_person(why)`, or `Done { output, person: .Some(why) }`. The mark in the journal is another.

### What costs time in Blood

- `let` can change. A part of something borrowed needs `.clone()`, also after `x ?? ""`.
- There is no `json_extract` in its SQLite, so the body of a row is read and parsed.
- `$$` is a dollar in a text, but `$${x}` prints `${x}`. Write a small function for it.
- `[]` needs a type: `let out: Vec<str> = []`. So does a counter: `let n: i64 = 0`.
- `match f(x) { … }` cannot have a closure in its head.
- A closure that uses a name from outside cannot be put into a `let`. Write a `priv fn`.
- `trim` and `split_whitespace` do not know the no-break space, and JavaScript's do. Use `cells.strip` and
  `cells.words_between_gaps`.
- The patterns of `std.regex` cannot look back. `compile_pcre_with` can, and it knows `\p{L}`.
- A build took over two minutes when little memory was free, because the compiler then does one thing at a time.
  `BLOOD_JOBS=5` brought it to 35 seconds.
- Once the compiler stood still for two minutes and had to be stopped. Put `timeout 110` before the build.

## Tests

`python3 tests/diff.py [CASE …]` runs the release's own engine and this one on the same files and compares the queue, the
outputs, every line of the journal, the budget, the progress, the records of the runs and every drawn file. Only ids and times
are left out. The cases of the pages are in `tests/pages.py`. `AT=/dev/shm` keeps the files in memory, `SHOW=1` prints what happened.

| Case | What it shows |
|---|---|
| `janitor`, `question`, `daily`, `leads` | the three workers without a model, with odd input |
| `answers` | everything a step in another language can answer: an undeclared message, a message to itself, a lost file, no JSON |
| `dead_end`, `killed`, `twice`, `occasion`, `off`, `hourly`, `no_yes` | five tries and the dead end; kill -9 and the next worker; a message and an occasion sent twice; a worker that is off; the limit for an hour; a missing yes |
| `answer`, `files`, `refusals`, `no_money`, `paid_once` | a fake model: good and bad answers, files in an answer, a spent plan, no money, a worker killed after the answer was paid |
| `views` | every view, as the worker in `tests/genome/looker` sees it, on a journal of some weeks |
| `runs`, `no_runs`, `cell_page`, `overview`, `letter`, `office`, `inbox`, `revision` | the drawn pages, with odd questions, other languages and time zones, and nothing to show |
| `beside`, `checked`, `unsure` | a code and a model answer the same question: agreed, differed, lost, withdrawn; the step that checks; code that is not sure |
| `triage`, `letters` | `lead-triage` and `lead-letter` with a fake model |
| `sweeps`, `ripe` | the rounds of `nurse`: who stands still and who got better; every reason to ask for code |
| `broken_manifests` | a key in the wrong place stops the worker |
| `together` | both engines on one queue: every message is done once |
| `long_step` | the lease is renewed while a step works |
| `jail`, `jailed_code`, `jailed_outside`, `model_folders` | a hostile step behind the walls: what it can read, write, call and see, with and without the network; the steps in Blood behind the same walls; folders for a model |
| `once`, `tool`, `tool_web` | a deed that is not done twice, also after kill -9 between the deed and its mark; an outside service as a program and behind HTTP |
| `models`, `codex`, `ollama`, `model_children` | every way to ask a model, against fakes: answers, refusals, prices, a list with mistakes; a call that is too long leaves no process |
| `https` | a certificate that nobody vouches for, one for another name, and one of an authority that the owner has named |
| `no_receipt` | a receipt that cannot be written: the deed is not done again, and the journal names what is missing |
| `schedule`, `telegram`, `eyes` | what has come round; what people write and press, and what goes out; the watcher inside `stay` |
| `courier`, `partner`, `sslv`, `getapro`, `bid` | the workers that talk to the outside, against servers on 127.0.0.1 |
| `python_cells` | `mail-gateway`, `mail-habits` and `day-collect` behind the walls, against a small mail server with TLS |

In `tests/desk_cases.py`:

| Case | What it shows |
|---|---|
| `brief`, `documents`, `requirements`, `week` | `day-brief`; `ticket-triage` and `jira-spec-drafter`; `revision-manifest`; `weekly-digest`: good, hollow, broken and missing answers of a model |
| `imported`, `noted` | `contacts-import`: tables of several programs, every kind of date, names with every letter up to U+24FF; `contact-intake`: notes that become cards, questions and refusals |
| `gathered`, `drawn` | `crm-gather`: the book that comes with it, one with holes, none; `crm-view` |
| `desk` | `tg-desk`: offers, buttons, every command, sends that come back |
| `codemap`, `graphquestion`, `docsearch` | `code-graph`, `code-graph-query`, `doc-search`, with made-up programs in place of `graphify` and `qmd`: good, failing, too slow, not there |
| `audit`, `habits` | `revision-audit` with own, broken and switched-off workers; `apprentice`: questions, a yes, letters that go, mistakes that stop it |

A case names a message `now-…` when the answer holds the time. Then the mark of the output is not compared, and everything else is.

`python3 tests/race.py QUESTIONS WORKERS ROUNDS` measures `pipeline-tracker` in both engines. Measured on 2027-01-02 on a laptop
that was doing other things too; the numbers of one line may be off by a third, and one short run (200 questions) ended
even: 158 against 162.

| | Blood | release |
|---|---|---|
| files in memory, 300 questions, 1 worker, middle of 5 | 374 a second, 12 MB, 0.8 s of processor | 222 a second, 150 MB, 2.0 s |
| files in memory, 300 questions, 4 workers | **52 to 115 a second**, 30 MB | **268 to 346 a second**, 375 MB |
| on the disk, 60 questions, 1 worker | 87 a second | 74 a second |
| on the disk, 200 questions, 1 worker, middle of 3 | 30 a second (rounds 2.7 to 19.5 s) | 42 a second (3.7 to 8.1 s) |
| in memory, 2500 questions, 1 worker | 256 a second | 205 a second |
| the same with a limit of runs in an hour | 206 a second | 92 a second |

So: one worker in Blood is faster and much smaller. On the disk both wait for the disk, and there is no winner. Several
processes on one queue were slower than one until the files were opened with `trusted: true` (main.blood): without it the library proves
the whole log again each time another process has written.

## What is different

The same: the files and their schemas, the order of everything that is written, the words of refusals, errors and notes, the
keys, retries, leases, limits, the yes for effects, the label of trust, the budget, the use of a paid answer, the corrections of
the owner. The differential test holds this, and a difference that is not in this table is a mistake.

| What | Here | Why |
|---|---|---|
| Steps | compiled into the program | Blood has no modules that are loaded while it runs. A step written later can be a program in any language (`worker = …`) |
| The version of a worker | its folder must have the version that the steps were written for | follows from the row above |
| Learned code | a worker that this machine has learned code for (`out/learned/NAME`) is refused. The pages and `nurse` show and count what was learned | learned code is JavaScript, and running it needs Node |
| `shadow`, `canary` | the code answers first and the model after it; the release asks both at once | one step works in one thread. Only the time is different: such a step takes as long as both together |
| `acceptance` | the worker is refused | no worker that is shipped uses it |
| Views for `observe` | not `lesson` and `learned` | only the two workers that write code ask for them |
| A pattern of `lead-letter` that cannot be read | counts as found, so the letter does not pass | a letter must not pass unchecked. No pattern that is shipped is like that |
| The jail around steps in Blood | the program is started once more behind the walls for each step; the engine, the model and the services stay outside | the release puts the whole process of the worker there. The walls are the same: the case `jail` compares them |
| A watcher | each look is a process of its own, behind the walls too. `stay` that is told to end waits for the look that is under way | the release keeps one process for a worker. In Blood a thread may not use the library for TLS |
| An outside service | is opened for a call and closed after it; an answer that comes in pieces (SSE) is read when it is complete | the release keeps it open for a minute. Slower by one start of the service for each call |
| A receipt that cannot be written | the run goes on, and the journal says so | the release stops the run there, after the thing was done |
| A call to a service over HTTP that is too long | "gave no answer in N ms" | the release means to say that too; see below |
| A question (`GET`) on a kept connection that the other side has closed | is asked once more | the HTTP client of Blood does that. Nothing that is posted is sent twice; the case `bid` holds it |
| An answer of Telegram that is no JSON | `the answer is not JSON (HTTP n)`, and not the words of V8 | other words of another system |
| Pages (`serve`), `stem-cell models`, `partner`, `place` | not there; the release does it on the same files | not ported |
| The check of a manifest | an unknown word in a step and a key in the wrong place are refused; the other checks are the release's | the release checks a worker before it is shipped |
| Errors of files | `PATH: NotFound`, and not Node's `ENOENT: no such file …` | other words of another system |
| Errors of broken JSON in a file | names the byte, and not Node's sentence | the same |
| A text cut in the middle of an emoji | the emoji is dropped; Node writes half of it | Blood has only whole signs |
| Dates in the contact book | the ISO forms only (`2026-09-10`, with a time, with a zone). Node also reads `10 Sep 2026` there | written by these workers, a date has always this form. `contacts-import` reads the other forms by its own rules, the same in both |
| A time without a zone, `2026-09-10T10:00` | is taken as UTC; Node takes the zone of the machine | the same when the machine is on UTC |
| Names with signs above U+24FF that are a letter in another form (full width `Ａ`, `㎏`) | stay as they are in a comparison and in a file name; the release takes them apart | the table in `letters.blood` ends there, the ligatures `ﬁ` and their like are in it |
| A list file of the contact book that holds no list | `PATH holds no list`, and nothing is written | the release stops too, with the words of JavaScript |
| An organisation without a `name`, in the facts of `weekly-digest` | `undefined` is written; the release has an empty place there and keeps no case for the model | a missing field and an empty one are the same in `cells.word` |
| 64 and more rows of `crm-gather` with broken dates among them | may stand in another order | dates that are none have no order; up to 63 rows the way of V8 is followed |
| A program of a step that cannot be started | always `spawn NAME ENOENT` | other errors of starting are not told apart |
| More than 16 MB from `graphify` or `qmd` | is taken whole | no such limit here |
| `out/config/schedule.json` that is no JSON | read only by `tick` | the release reads it before every worker, and none runs |
| The purpose of a worker, in `revision-audit` | read from `package.json`, as in the release. The folders here have none, so with `--root` on this folder it is empty | no npm here |
| A line of the journal that is no JSON | is passed over | the release stops there; see below |

## The 42 workers

Lines are those of the steps in the release, without tests. Difficulty: 1 is an afternoon's page, 3 needs care with the outside
world. "Engine" says what the engine has to learn first.

| Worker | Lines | Steps | From outside | Engine | Difficulty | State |
|---|---|---|---|---|---|---|
| spool-janitor | 0 | maintain | – | – | 1 | **ported** |
| pipeline-tracker | 225 | code, code | files | – | 1 | **ported** |
| lead-log | 194 | code, observe, code | – | – | 1 | **ported** |
| triage-lite | 184 | ai, code | model | – | 1 | **ported** |
| day-collect | 152 | Python | files | – | – | runs as it is, behind the walls; stays in Python. Tried without an account of Google |
| mail-habits | 425 | Python | IMAP | – | – | runs as it is, behind the walls; stays in Python, IMAP is in its library |
| mail-gateway | 477 | Python | IMAP, SMTP | – | – | runs as it is, behind the walls; stays in Python |
| day-brief | 56 | ai, code | model | – | 1 | **ported** |
| ticket-triage | 91 | ai, code | model that reads files | – | 1 | **ported** |
| jira-spec-drafter | 43 | ai, code | model with an outside service | – | 1 | **ported** |
| revision-manifest | 157 | code, ai, code | model | – | 1 | **ported** |
| revision-page | 155 | code, code | – | – | 1 | **ported** |
| weekly-digest | 222 | code, ai, code | model | – | 1 | **ported** |
| task-intake | 115 | ai, code | model | – | 1 | **ported** |
| contacts-import | 314 | code, code | files | – | 2 | **ported** |
| contact-intake | 523 | code, ai, code | model, files | – | 2 | **ported** |
| crm-gather | 450 | code | files | – | 2 | **ported** |
| crm-view | 361 | code, code | – | – | 2 | **ported** |
| tg-desk | 290 | code | – | – | 2 | **ported** |
| apprentice | 459 | code | files | – | 2 | **ported** |
| lead-letter | 487 | code, ai, code | model | – | 2 | **ported** |
| lead-triage | 309 | code, shadow, code | model | – | 2 | **ported** |
| code-graph | 267 | code, code | – | – | 1 | **ported** |
| code-graph-query | 169 | code, code | a program | – | 1 | **ported** |
| doc-search | 281 | code, code | a program | – | 2 | **ported** |
| runs-page | 83 | observe, code | – | – | 1 | **ported** |
| cell-page | 183 | observe, code | – | – | 2 | **ported** |
| owner-report | 242 | code, observe, code | – | – | 2 | **ported** |
| dashboard | 216 | observe, observe, code | – | – | 2 | **ported** |
| office | 609 | observe, code | – | – | 2 | **ported** |
| human-inbox | 608 | observe, code, code | – | – | 2 | **ported** |
| nurse | 628 | observe, observe, code | – | – | 3 | **ported** |
| sslv-it-collect | 481 | 4 × code | web pages over HTTPS | – | 3 | **ported** |
| getapro-collect | 417 | 4 × code | web pages over HTTPS | – | 3 | **ported** |
| getapro-bid-send | 205 | code | HTTPS with a login | – | 3 | **ported** |
| partner-gateway | 655 | code | HTTPS, signatures | – | 3 | **ported** |
| telegram-gateway | 271 | code | Telegram | – | 3 | **ported** |
| courier | 634 | code, tool, code | an outside service | – | 3 | **ported** |
| step-switch | 149 | observe, maintain, code | – | views `learned`, action `code.switch` | 3 | with the release until learned code is decided |
| step-smith | 0 | observe, ai, maintain … | model | learned code | 3 | the same |
| cell-smith | 273 | code, ai, code | model, a program | `shape_only`; it checks workers with the release's own `checkCell` | 3 | should stay: it writes and checks workers in TypeScript |
| revision-audit | 259 | code, ai, code | model | – | 2 | **ported** |

## What was found beside the release

Two programs that do the same thing show each other's mistakes. What was wrong in version 3.37.0 was corrected on
2 January 2027 in both, each with a test in the release.

| Was wrong | Now |
|---|---|
| one line of the journal that is no JSON stopped every worker that read it | the line is passed over |
| "rate limit exceeded" was filed as a trouble with money (`S0-budget-exceeded`) | only words about a budget are |
| the line of a skipped step had no `name` | it has one |
| one secret in the settings of one worker closed the page with all workers, and the owner's letter | the worker stays in sight, and its own page says why |
| two pages named two numbers for how steady one step is | both take the window from `policy.codability` |
| the view `cell` without a name read the lines of all workers | it says that nobody was found |
| "waits for a person" named a run only as far as its first space | the whole name |
| a worker of the catalogue got a limit of 20 that its manifest does not name | no limit is made up |
| a call over HTTP that took too long was told as a broken line | "gave no answer in … ms" |
| every search of `doc-search` was shown as an error | only one that went wrong |
| a person without `gdpr` stopped `crm-gather`; one without `emails` stopped `contact-intake` and `contacts-import` | the card is read, the gap stays a gap |
| a send without `cost` broke `статус` of `tg-desk` | "цена не названа" |
| `telegram-gateway`, killed after a message went out, sent it again | `once`: it knows. Killed in the middle of sending, it asks a person |
| the whole journal of a worker was read to answer one yes-or-no question | SQLite looks for the name first |

The release counts the lines of the last hour first now, as this program does, and the runs only near the limit.

Left as it is: a message from one worker to another is put into the queue without a look at `queue_limit`
(`cell/src/routing.ts`). To refuse it would lose work that is already done. `health` names such a queue.

Different by design: what a step may touch is in its signature here, and a step cannot reach the queue, the journal or the
budget at all. The steps belong to one version of the worker, and another version is refused.
