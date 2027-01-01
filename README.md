# Stem Cell in Blood

Early alpha, 0.1.0. [Stem Cell](https://stemcell.sereda.lv/blood/) written again, piece by piece, in
[Blood](https://github.com/anomalyco/blood). The release people install for daily work is the one on Node:
[xamresor/stemcell](https://github.com/xamresor/stemcell). The parts here work with its files.

| Part | What it is |
|---|---|
| `panel/` | a program you can run: what waits, what gave up, failed steps, money, keys, a journal of who pressed what |
| `stem/` | the message queue, the same file and the same rules as `medium/src/spool.ts` |
| `race/` | Blood and Node on one queue file at the same time; `peak.py` measures how many tasks a second and how many at once each carries |

Not here yet: the doorbell that wakes a worker at once, and the cells themselves.

## Run the panel

How to download it, its settings and limits: [public/README.md](public/README.md).

## Build

Blood 0.0.30 and clang 21 on Linux.

```
(cd stem && blood test && blood build stem.main -o ../out-stem)
sh panel/build.sh
```

`race/run.sh` and `panel/tests/test_panel.py` need a checkout of `xamresor/stemcell` with its `node_modules` in `STEM_CELL`.
`panel/office` is a copy from [knowledge-index-blood](https://github.com/xamresor/knowledge-index-blood), `panel/stem` a copy of `stem/`.
`public/build.sh` packs the archive.

## License

AGPL-3.0-or-later, see [LICENSE](LICENSE). Parts by others: [public/NOTICES.md](public/NOTICES.md).
