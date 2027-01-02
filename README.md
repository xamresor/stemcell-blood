# Stem Cell in Blood

Early alpha, 0.1.1. [Stem Cell](https://stemcell.sereda.lv/blood/) written again, piece by piece, in
[Blood](https://github.com/anomalyco/blood). For daily work install the release:
[xamresor/stemcell](https://github.com/xamresor/stemcell). The parts here work with its files.

| Part | What it is |
|---|---|
| `panel/` | a program you can run: what waits, what gave up, failed steps, money, keys, a journal of who pressed what |
| `stem/` | the message queue and the journal: the same files and the same rules as in the release |
| `cells/` | the workers in one program: 36 of the 42 are written in Blood, three are Python programs it runs as they are. Three that write code stay with the release. See [cells/README.md](cells/README.md) |
| `race/` | both versions on one queue file at the same time; `peak.py` measures how many tasks a second and how many at once each carries, `ask.py` how fast a real worker answers many questions |

Not here yet: the doorbell that wakes a worker at once. The workers are tested against the release with stand-ins for the model, Telegram,
mail and web sites; none of them has done real work outside yet.

## Run the panel

How to download it, its settings and limits: [public/README.md](public/README.md).

## Build

Blood 0.0.30 and clang 21 on Linux.

```
(cd stem && blood test && blood build stem.main -o ../out-stem)
sh panel/build.sh
sh cells/build.sh
```

`race/run.sh`, `panel/tests/test_panel.py` and `cells/tests/diff.py` need a checkout of `xamresor/stemcell` with its `node_modules` in `STEM_CELL`.
`panel/office` is a copy from [knowledge-index-blood](https://github.com/xamresor/knowledge-index-blood), `panel/stem` a copy of `stem/`.
`public/build.sh` packs the archive.

## License

AGPL-3.0-or-later, see [LICENSE](LICENSE). Parts by others: [public/NOTICES.md](public/NOTICES.md).
