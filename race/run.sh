#!/bin/bash
# race/run.sh N: both sides make the file, fill it and empty it at the same time
cd "$(dirname "$0")"; N=${1:-500}; D=$(mktemp -d ./db.XXXX); DB=$D/bus.sqlite; B=../out-stem
export STEM_CELL=${STEM_CELL:-$(realpath ../../stem-cell)}   # a checkout of github.com/xamresor/stemcell
T="node --import $STEM_CELL/node_modules/tsx/dist/loader.mjs node-side.mts"
s=$(date +%s%3N)
timeout 55 $B put $DB w blood $N 2>$D/e1 & timeout 55 $T put $DB w node $N 2>$D/e2 &
timeout 55 $B work $DB w B1 >$D/B1 2>$D/e3 & timeout 55 $B work $DB w B2 >$D/B2 2>$D/e4 &
timeout 55 $T work $DB w N1 >$D/N1 2>$D/e5 & timeout 55 $T work $DB w N2 >$D/N2 2>$D/e6 &
wait; e=$(date +%s%3N)
echo "ms: $((e-s)) (2000 of them is the idle wait)"; wc -l $D/B1 $D/B2 $D/N1 $D/N2 | head -4
echo "handled: $(cat $D/[BN]? | wc -l), different: $(cat $D/[BN]? | cut -d' ' -f1 | sort -u | wc -l), expected: $((2*N)), not settled: $(cat $D/[BN]? | grep -c false)"
head -c 600 $D/e?; $T check $DB; echo "dir $D"
