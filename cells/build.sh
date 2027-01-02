#!/bin/sh
# Builds the workers: ../out-cells. stem/ here is a copy of ../stem (a package path must be a real folder inside the
# workspace): change it at home and build again.
set -e
cd "$(dirname "$0")"; [ ! -f ../env.sh ] || . ../env.sh
rsync -a --delete --exclude package.lock --exclude main.blood --exclude tracker.blood --exclude '*_tests.blood' --exclude AGENTS.md ../stem .
python3 -c "import re;p='stem/package.blood';s=open(p).read();open(p,'w').write(re.sub(r'    entry: .*?\\n|    grants: \\[.*?\\n    \\]\\n','',s,flags=re.S))"   # grants live in workspace.blood
# the version of each worker whose steps are written here, out of its cell.toml: a newer folder on the disk is not run with older steps
python3 - <<'PY'
import glob, tomllib
m = [tomllib.load(open(f, "rb")) for f in sorted(glob.glob("genome/*/cell.toml"))]
open("engine/versions.blood", "w").write("/// Made by build.sh from genome/*/cell.toml.\nnamespace cells\n\npub fn built_for(cell: str) -> Option<str> {\n    match cell {\n" + "".join(f'        "{x["name"]}" => .Some("{x.get("cell_version", "")}")\n' for x in m) + "        _ => .None\n    }\n}\n")
PY
blood pkg lock >/dev/null; blood check --all-errors
[ "$1" = check ] || { blood build cells.main --release -o ../out-cells.new; mv ../out-cells.new ../out-cells; }
