#!/usr/bin/env bash
# Build an unsigned one-time upstream copy in the current recipe directory.
# Usage: build-prepacked.sh [--native] [--nodeps]
# --native: Sunshine-owned payload, keep its normal release version.
# --nodeps: runtime bootstrap cycle; caller installs build dependencies first.
set -euo pipefail
native=0; nodeps=0
for arg in "$@"; do
  case "$arg" in
    --native) native=1 ;;
    --nodeps) nodeps=1 ;;
    *) echo "usage: build-prepacked.sh [--native] [--nodeps]" >&2; exit 2 ;;
  esac
done
flags=(-sCof)
(( nodeps == 0 )) || flags=(-dCof)
# Source URLs and pkgver() must see the real upstream version. A pkgver()
# refresh also resets pkgrel in makepkg, so lower it only after this pass.
makepkg "${flags[@]}" --noconfirm --needed --skippgpcheck --nosign
if (( native == 0 )); then
  makepkg --printsrcinfo > .SUNSHINE-UPSTREAM.SRCINFO
  upstream_version=$(bash -c '. ./PKGBUILD; printf "%s:%s-%s" "${epoch:-0}" "$pkgver" "${_sunshine_upstream_pkgrel:-$pkgrel}"')
  # Append rather than replace: sources and build functions above retain their
  # upstream version; the effective release number is lower than every ordinary
  # upstream pkgrel. No epoch is invented and the package name is unchanged.
  printf '\n# One-time prepacked copy; the upstream package replaces this on update.\npkgrel=0.1\n' >> PKGBUILD
  local_version=$(bash -c '. ./PKGBUILD; printf "%s:%s-%s" "${epoch:-0}" "$pkgver" "$pkgrel"')
  [ "$(vercmp "$local_version" "$upstream_version")" -lt 0 ] || {
    echo "prepacked version is not below upstream: $local_version >= $upstream_version" >&2; exit 1;
  }
fi
# Reuse the prepared source tree and don't refresh VCS checkouts between passes.
flags=(-ef)
(( nodeps == 0 )) || flags=(-def)
makepkg "${flags[@]}" --holdver --noconfirm --needed --skippgpcheck --nosign
makepkg --printsrcinfo > .SRCINFO
if (( native == 0 )); then
  # Fail closed if pkgver()/a split package changed the final metadata again.
  while IFS= read -r archive; do
    # makepkg lists a potential debug archive even for recipes with no ELF files.
    [ -f "$archive" ] || continue
    read -r name version < <(pacman -Qp "$archive")
    [ "$(vercmp "$version" "$upstream_version")" -lt 0 ] || {
      echo "prepacked archive $name has $version, not below $upstream_version" >&2; exit 1;
    }
  done < <(makepkg --packagelist)
fi
