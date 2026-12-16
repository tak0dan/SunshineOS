#!/usr/bin/env bash
# Build an unsigned one-time upstream copy in the current recipe directory.
# Usage: build-prepacked.sh [--native] [--nodeps]
# --native: Sunshine-owned payload, keep its normal release version.
# --nodeps: runtime bootstrap cycle; caller installs build dependencies first.
# The recipe is built exactly as it is. Only the version label of the finished package is lowered (release 0.1),
# so the first update sees a newer version upstream and rebuilds it from its own source.
set -euo pipefail
native=0; nodeps=0
for arg in "$@"; do
  case "$arg" in
    --native) native=1 ;;
    --nodeps) nodeps=1 ;;
    *) echo "usage: build-prepacked.sh [--native] [--nodeps]" >&2; exit 2 ;;
  esac
done
flags=(-sCf)
(( nodeps == 0 )) || flags=(-dCf)
makepkg "${flags[@]}" --noconfirm --needed --skippgpcheck --nosign
makepkg --printsrcinfo > .SRCINFO
(( native == 0 )) || exit 0

# makepkg lists a potential debug archive even for recipes with no ELF files.
archives=(); while IFS= read -r a; do [ ! -f "$a" ] || archives+=("$a"); done < <(makepkg --packagelist)
[ ${#archives[@]} -gt 0 ] || { echo "no package was built" >&2; exit 1; }
read -r _ old < <(pacman -Qp "${archives[0]}")
# Release 0 (wlogout) has no lower release: only "<pkgver>pre" sorts below it.
rel=${old##*-}; base=${old%-*}
[ "$rel" != 0 ] || base=${base}pre
new=$base-0.1
[ "$rel" = 0.1 ] && exit 0
[ "$(vercmp "$new" "$old")" -lt 0 ] || { echo "prepacked version is not below upstream: $new >= $old" >&2; exit 1; }
for archive in "${archives[@]}"; do
  x=$(mktemp -d); out=$PWD/${archive##*/}; out=${out/"-$old-"/"-$new-"}
  # fakeroot keeps owners and modes; .MTREE is rewritten because it records .PKGINFO
  OLD=$old NEW=$new fakeroot bash -euc '
    bsdtar -xpf "$1" -C "$2"; cd "$2"
    o=${OLD//./\\.}
    sed -i -E "s/^(pkgver = )$o\$/\1$NEW/; s/^((opt)?depend = [^=<>]+=)$o\$/\1$NEW/" .PKGINFO
    sed -i -E "s/^(pkgver = )$o\$/\1$NEW/" .BUILDINFO
    shopt -s dotglob nullglob
    rm -f .MTREE; files=(*)
    bsdtar -czf .MTREE --format=mtree --options="!all,use-set,type,uid,gid,mode,time,size,md5,sha256,link" -- "${files[@]}"
    bsdtar -cf - -- .MTREE "${files[@]}" | zstd -q -T0 > "$3"
  ' _ "$PWD/${archive##*/}" "$x" "$out"
  rm -rf "$x" "$archive"
done
