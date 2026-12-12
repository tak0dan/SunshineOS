#!/usr/bin/env bash
# Source-first rule: a package may not go into an ISO or the repo channel with a version newer than its official source.
# For every pkgs/*/PKGBUILD: (1) if its url is a tak0dan GitHub repo, the newest tag there must be >= pkgver;
# (2) if the package name exists on the AUR, the AUR version must be >= pkgver-pkgrel; (3) if it is in the SAUR (Sunshine repo), the SAUR version must be >= pkgver-pkgrel.
# Read-only (git ls-remote, AUR RPC). Exit 1 if anything is newer than its source. Usage: tools/check-sources.sh [pkg...]
set -u
cd "$(dirname "$0")/.."
bad=0
declare -A SRCREPO=([calamares]=calamares-sunshine)   # Sunshine-repo-only package: its source is this tak0dan repo, tag v<pkgver>-<pkgrel>; not on the AUR
# SAUR = the Sunshine package repository (channel repo-2026c on tak0dan/sunshineos-repo): the official source of Sunshine-only packages.
# A package in the ISO may never be newer than its SAUR version; it need not be on the AUR (calamares, suspcheck ... are SAUR-only).
SAUR_DB=${SAUR_DB:-https://github.com/tak0dan/sunshineos-repo/releases/download/repo-2026c/sunshine.db}
declare -A SAUR=()
saur_tmp=$(mktemp); if curl -fsSL "$SAUR_DB" -o "$saur_tmp" 2>/dev/null; then
  while read -r entry; do n=${entry%/}; SAUR[${n%-*-*}]=${n#${n%-*-*}-}; done < <(bsdtar -tf "$saur_tmp" 2>/dev/null | grep '/$')
fi; rm -f "$saur_tmp"
pkgs=("$@"); [ ${#pkgs[@]} -gt 0 ] || mapfile -t pkgs < <(ls pkgs)
for p in "${pkgs[@]}"; do
  f=pkgs/$p/PKGBUILD; [ -f "$f" ] || continue
  read -r name ver rel url < <(bash -c 'source "$1" 2>/dev/null; echo "${pkgbase:-$pkgname} $pkgver ${pkgrel:-1} ${url:-none}"' _ "$f" | head -1)
  [ -n "${ver:-}" ] || continue
  msg=""
  if [[ $url =~ github.com/tak0dan/([^/.]+) ]]; then
    repo=${BASH_REMATCH[1]}
    if [ "$repo" = SunshineOS ]; then   # built from this tree: the source is the commit, so it must be pushed
      [ -z "$(git log --oneline '@{u}..HEAD' -- "pkgs/$p" 2>/dev/null)" ] && [ -z "$(git status --porcelain -- "pkgs/$p")" ] || msg="changes in pkgs/$p are not pushed to tak0dan/SunshineOS"
      repo=""
    fi
    [ -n "$repo" ] && tag=$(git ls-remote --tags "https://github.com/tak0dan/$repo.git" 2>/dev/null | sed 's#.*refs/tags/##; s#\^{}##' | sed 's/^v//' | sort -uV | tail -1)
    if [ -z "$repo" ]; then :
    elif [ -z "$tag" ]; then msg="no tag in tak0dan/$repo (push and tag it first)"
    elif [ "$(vercmp "$ver" "$tag")" -gt 0 ]; then msg="NEWER than its repository: pkgver $ver, latest tag $tag in tak0dan/$repo"; fi
  fi
  if [ -n "${SRCREPO[$p]:-}" ]; then
    git ls-remote --tags "https://github.com/tak0dan/${SRCREPO[$p]}.git" "refs/tags/v$ver-$rel" 2>/dev/null | grep -q . \
      || msg="tag v$ver-$rel is missing in tak0dan/${SRCREPO[$p]} (push and tag it first)"
    aur=""
  else
  aur=$(curl -fsS "https://aur.archlinux.org/rpc/v5/info?arg[]=$name" 2>/dev/null | python3 -c 'import sys,json;r=json.load(sys.stdin)["results"];print(r[0]["Version"] if r else "")' 2>/dev/null)
  fi
  saur=${SAUR[$name]:-}
  if [ -n "$saur" ] && [ "$(vercmp "$ver-$rel" "$saur")" -gt 0 ]; then msg="${msg:+$msg; }NEWER than the SAUR: $ver-$rel here, $saur in the Sunshine repository (publish to the SAUR first)"; fi
  if [ -n "$aur" ] && [ "$(vercmp "$ver-$rel" "$aur")" -gt 0 ]; then msg="${msg:+$msg; }NEWER than the AUR: $ver-$rel here, $aur on the AUR (push to the AUR first)"; fi
  if [ -n "$msg" ]; then
    if grep -qE "^$p([[:space:]]|\$)" tools/source-exceptions.txt 2>/dev/null; then echo "EXCEPTION  $p: $msg (listed in tools/source-exceptions.txt)"
    else echo "NEWER  $p: $msg"; bad=1; fi
  fi
done
[ $bad = 0 ] && echo "check-sources: no package is newer than its official source"
exit $bad
