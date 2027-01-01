#!/bin/sh
# The archive people download: the panel, its guide and the notices -> STEM_DOWNLOAD (the site of Stem Cell)
set -e
cd "$(dirname "$0")/.."; V=$(sed -n 's/^# The panel.* \([0-9.]*\) alpha$/\1/p' public/README.md); V=${V:?no version}
T=$(mktemp -d); mkdir $T/stemcell-blood; cp public/README.md public/NOTICES.md $T/stemcell-blood/; cp out-panel $T/stemcell-blood/panel; chmod 755 $T/stemcell-blood/panel
O=${STEM_DOWNLOAD:-../stem-cell/site/download}; mkdir -p $O; N=stemcell-blood-$V-linux-x64.tar.gz
tar --owner=0 --group=0 --numeric-owner --sort=name -C $T -czf $O/$N stemcell-blood; (cd $O && sha256sum $N > $N.sha256 && cat $N.sha256); rm -r $T
