#!/usr/bin/env bash
set -u
T=/home/tak/sunshineos-build/scratch/rt; S=/home/tak/sunshineos-build/src
rm -rf $T/out $T/dl $T/tools; mkdir -p $T/dl $T/out $T/tools; cp $S/tools/release-split.sh $T/tools/
head -c 9000000 /dev/urandom > $T/out/sunshineos-2026.11.12-x86_64.iso
cd $T && PART_MIB=4 tools/release-split.sh | tail -5
cd $T/out/release && python3 -m http.server 8792 >/dev/null 2>&1 & SRV=$!
sleep 2
{ echo '{"assets":['; first=1; for f in $T/out/release/*; do [ $first = 1 ] || echo ,; first=0; echo "{\"name\":\"$(basename $f)\",\"browser_download_url\": \"http://localhost:8792/$(basename $f)\"}"; done; echo ']}'; } > $T/api.json
cd $T/dl
echo "--- get-iso.sh"; time SUNSHINE_API=file://$T/api.json bash $S/get-iso.sh 2>&1 | grep -v "^#\|^$\|^downloading"
cmp sunshineos.iso $T/out/sunshineos-2026.11.12-x86_64.iso && echo IDENTICAL
echo "--- site's manual commands"; mkdir -p $T/man && cd $T/man && cp $T/out/release/* . && cat sunshineos-*.iso.part* > sunshineos.iso && sha256sum -c sunshineos-*.iso.sha256
echo "--- corrupted part"; cd $T/dl; rm -f sunshineos.iso; echo x >> $T/out/release/sunshineos-2026.11.12-x86_64.iso.part2
SUNSHINE_API=file://$T/api.json bash $S/get-iso.sh 2>&1 | grep -v "^#\|^$\|^downloading" | cut -c1-90; ls $T/dl | wc -l
kill $SRV
