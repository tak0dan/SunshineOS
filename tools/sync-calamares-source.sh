#!/usr/bin/env bash
# pkgs/calamares is where the Calamares patches and modules are edited; tak0dan/calamares-sunshine (tag v<pkgver>-<pkgrel>) is what the
# PKGBUILD builds from. This copies PKGBUILD, patches/ and modules/ from here into a checkout of that repository, so the two cannot differ.
#   tools/sync-calamares-source.sh CHECKOUT     then commit, tag v<pkgver>-<pkgrel> (a new tag, never a moved one) and push there
#   tools/sync-calamares-source.sh --check CHECKOUT   exit 1 when the checkout differs
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd); S=$ROOT/pkgs/calamares
chk=0; [ "${1:-}" = --check ] && { chk=1; shift; }
D=${1:?usage: sync-calamares-source.sh [--check] CHECKOUT}
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
install -m644 "$S/PKGBUILD" "$T/PKGBUILD"; mkdir "$T/patches" "$T/modules"
cp "$S"/*.patch "$T/patches/"
for m in "$S"/*/; do [ -f "$m/CMakeLists.txt" ] && cp -r "${m%/}" "$T/modules/"; done
if [ "$chk" = 1 ]; then
  diff -r "$T/modules" "$D/modules" && diff -r "$T/patches" "$D/patches" && cmp "$T/PKGBUILD" "$D/PKGBUILD"
else
  rm -rf "$D/modules" "$D/patches"; cp -r "$T/modules" "$T/patches" "$T/PKGBUILD" "$D/"
fi
