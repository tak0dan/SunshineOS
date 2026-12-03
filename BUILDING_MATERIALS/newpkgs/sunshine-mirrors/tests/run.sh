#!/usr/bin/env bash
cd "$(dirname "$0")/.."; M=$PWD/bin/sunshine-mirrors; pass=0; fail=0
check() { local n=$1; shift; if "$@" >/dev/null 2>&1; then pass=$((pass+1)); else fail=$((fail+1)); echo "FAIL: $n"; fi; }
new() { W=$(mktemp -d); mkdir -p "$W/bin" "$W/r/etc/pacman.d"; printf 'Server = https://old.example/$repo/os/$arch\n' > "$W/r/etc/pacman.d/mirrorlist"
  printf '#!/bin/sh\nfor a in "$@"; do case $a in --save=*) cp %s "${a#*=}";; esac; done\n[ -s %s ]\n' "$W/ranked" "$W/ranked" > "$W/bin/rate-mirrors"
  printf '#!/bin/sh\nexit 1\n' > "$W/bin/reflector"; printf '#!/bin/sh\n[ ! -f %s ]\n' "$W/dead" > "$W/bin/curl"; chmod +x "$W/bin/"*; : > "$W/ranked"; }
good() { for i in 1 2 3 4 5 6; do echo "Server = https://m$i.example/\$repo/os/\$arch"; done > "$W/ranked"; }
run() { SUNSHINE_ROOT=$W/r PATH=$W/bin:$PATH "$M" "$@" >"$W/out" 2>&1; }
cur() { cat "$W/r/etc/pacman.d/mirrorlist"; }
new; good; run refresh arch; check "good list installed" grep -q m1.example "$W/r/etc/pacman.d/mirrorlist"; check "old list backed up" grep -q old.example "$W/r/etc/pacman.d/mirrorlist.sunshine-1"
run restore arch; check "restore" grep -q old.example "$W/r/etc/pacman.d/mirrorlist"
new; run refresh arch; check "empty ranking keeps list" bash -c "grep -q old.example $W/r/etc/pacman.d/mirrorlist"; check "empty ranking fails" bash -c "SUNSHINE_ROOT=$W/r PATH=$W/bin:\$PATH $M refresh arch; [ \$? = 1 ]"
new; good; sed -i '2s/https/http/' "$W/ranked"; run refresh arch; check "plain http rejected" bash -c "grep -q 'not HTTPS' $W/out && grep -q old.example $W/r/etc/pacman.d/mirrorlist"
new; good; sed -i '3,$d' "$W/ranked"; run refresh arch; check "too few rejected" bash -c "grep -q 'only 2 mirrors' $W/out && grep -q old.example $W/r/etc/pacman.d/mirrorlist"
new; good; : > "$W/dead"; run refresh arch; check "unreachable rejected" bash -c "grep -q 'none of the first three' $W/out && grep -q old.example $W/r/etc/pacman.d/mirrorlist"
new; run refresh chaotic; check "no chaotic list: fine" [ $? = 0 ]
echo "passed $pass, failed $fail"; [ $fail = 0 ]
