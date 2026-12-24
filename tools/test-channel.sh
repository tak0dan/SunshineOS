#!/usr/bin/env bash
# TEST ONLY - never part of a release. Lets the FAST ISO recipe (docs/RELEASING.md) use packages that are not published yet:
# copies a directory of built packages (with their .sig where one exists) into repo/ and the three installer packages into
# profile/airootfs/usr/share/sunshine/pkgs/. Nothing is signed and no channel, key or pin is touched: the image build
# reads repo/ with SigLevel "Optional TrustAll" and the installer registers the shipped packages with LocalFileSigLevel Optional.
# usage: tools/test-channel.sh PKGDIR      (env: SUNSHINE_ROOT for tests)
set -euo pipefail
ROOT=${SUNSHINE_ROOT:-$(cd "$(dirname "$0")/.." && pwd)}
src=${1:?usage: test-channel.sh PKGDIR}
shopt -s nullglob
PK=$ROOT/profile/airootfs/usr/share/sunshine/pkgs
mkdir -p "$ROOT/repo" "$PK"
rm -f "$PK"/sunshine-{base,update,crypto-profile}-[0-9]*
for f in "$src"/*.pkg.tar.zst; do
  n=$(basename "$f" | sed -E 's/-[^-]+-[^-]+-[^-]+\.pkg\.tar\.zst$//')
  rm -f "$ROOT/repo/$n"-[0-9]*.pkg.tar.zst "$ROOT/repo/$n"-[0-9]*.pkg.tar.zst.sig
  cp -f "$f" "$ROOT/repo/"; [ ! -f "$f.sig" ] || cp -f "$f.sig" "$ROOT/repo/"
  case $n in sunshine-base|sunshine-update|sunshine-crypto-profile)
    cp -f "$f" "$PK/"; [ ! -f "$f.sig" ] || cp -f "$f.sig" "$PK/";; esac
done
for n in sunshine-base sunshine-update sunshine-crypto-profile; do   # sunshine-register-base needs exactly one of each
  have=("$PK/$n"-[0-9]*.pkg.tar.zst); [ "${#have[@]}" -gt 0 ] && continue            # (nullglob: an empty match is an empty array)
  c=("$ROOT/repo/$n"-[0-9]*.pkg.tar.zst); [ "${#c[@]}" -gt 0 ] || { echo "test-channel: no $n package in $src or repo/" >&2; exit 1; }
  cp -f "${c[0]}" "$PK/"; [ ! -f "${c[0]}.sig" ] || cp -f "${c[0]}.sig" "$PK/"
done
echo "test-channel: $(ls "$ROOT"/repo/*.pkg.tar.zst | wc -l) packages in repo/ (UNSIGNED TEST CHANNEL, never publish an image built from it)"
