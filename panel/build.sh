#!/bin/sh
# Builds the panel: ../out-panel. office/ and stem/ here are copies (a package path must be a real folder inside the workspace):
# change them at home, in ../stem and in office/ of https://github.com/xamresor/knowledge-index-blood.
set -e
cd "$(dirname "$0")"; [ ! -f ../env.sh ] || . ../env.sh
O=${OFFICE:-../../knowledge-index-blood/office}; [ -d "$O" ] || O=
rsync -a --delete --exclude package.lock --exclude main.blood --exclude '*_tests.blood' --exclude AGENTS.md ${O:+"$O"} ../stem .
python3 -c "import re;p='stem/package.blood';s=open(p).read();open(p,'w').write(re.sub(r'    entry: .*?\\n|    grants: \\[.*?\\n    \\]\\n','',s,flags=re.S))"   # grants live in workspace.blood
blood pkg lock >/dev/null; blood check --all-errors
blood build panel.main --release -o ../out-panel.new; mv ../out-panel.new ../out-panel
