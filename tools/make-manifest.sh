#!/usr/bin/env bash
# Integrity manifest of a staged package tree, generated at build (spec section 5.1), never by hand. Run after the file modes are final.
#   tools/make-manifest.sh PACKAGE TREE [VERSION]   writes TREE/usr/share/sunshine/integrity/PACKAGE.manifest (JSON, one file per line)
#   tools/make-manifest.sh --root TREE               writes integrity/ROOT.sha256: the hash of every manifest and of the fallback payload
# Every regular file is listed except the integrity/fallback directories themselves; symlinks are not. kind: code|data|hook|unit|config; repair: restore|ignore
# (config = files under etc/: compared for reports, never overwritten). A path with a quote, backslash or space is refused: the one-line parser relies on it.
set -euo pipefail
if [ "$1" = --root ]; then
  cd "$2/usr/share/sunshine/integrity"
  { sha256sum -- *.manifest; [ -f ../fallback/framework.tar.zst ] && (cd ../fallback && sha256sum framework.tar.zst); } > ROOT.sha256.new; mv ROOT.sha256.new ROOT.sha256; chmod 644 ROOT.sha256; exit 0
fi
pkg=$1; tree=$2; ver=${3:-0}
out=$tree/usr/share/sunshine/integrity/$pkg.manifest
mkdir -p "$(dirname "$out")"; rm -f "$out"
cd "$tree"
mapfile -d '' files < <(find usr etc -type f ! -path 'usr/share/sunshine/integrity/*' ! -path 'usr/share/sunshine/fallback/*' -print0 2>/dev/null | sort -z)
{ printf '{"schema":1,"package":"%s","version":"%s","generated":"%s","files":[\n' "$pkg" "$ver" "$(date -u +%FT%TZ)"
  n=${#files[@]}; i=0
  for f in "${files[@]}"; do
    i=$((i+1))
    case $f in *[\"\\\ ]*) echo "make-manifest: refused path '$f'" >&2; exit 1;; esac
    case $f in etc/*) kind=config rep=ignore;; usr/share/libalpm/hooks/*) kind=hook rep=restore;; usr/lib/systemd/*) kind=unit rep=restore;;
      usr/bin/*|usr/lib/sunshine/*.sh|usr/lib/sunshine/hook-run|usr/lib/sunshine/if-sunshine|*.py) kind=code rep=restore;; *) kind=data rep=restore;; esac
    printf '{"path":"%s","sha256":"%s","size":%s,"mode":"%s","kind":"%s","repair":"%s"}%s\n' "$f" "$(sha256sum "$f" | cut -d' ' -f1)" "$(stat -c %s "$f")" "$(stat -c %a "$f")" "$kind" "$rep" "$([ $i -lt "$n" ] && echo ,)"
  done
  echo ']}'
} > "$out.tmp"
mv "$out.tmp" "$out"; chmod 644 "$out"
