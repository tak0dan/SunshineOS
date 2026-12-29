#!/usr/bin/env bash
# Source-first rule: a package may not go into an ISO or the repo channel with a version newer than its official source.
# For every pkgs/*/PKGBUILD: (1) release packages are checked against the newest source tag; -git packages against the pushed source revision;
# (2) if the package name exists on the AUR, the AUR version must be >= pkgver-pkgrel; (3) the Sunshine repo must not carry an older pkgver.
# AUR packages copied into Sunshine use pkgrel 0.1 so normal AUR updates replace them; compare their pkgver while the AUR owns pkgrel.
# Read-only (git ls-remote, AUR RPC, signed SAUR database). Exit 1 if anything is newer than its source or trusted channel metadata is unavailable. Usage: tools/check-sources.sh [pkg...]
set -u
cd "$(dirname "$0")/.."
bad=0
declare -A SRCREPO=([calamares]=calamares-sunshine)   # Sunshine-repo-only package: its source is this tak0dan repo, tag v<pkgver>-<pkgrel>; not on the AUR
# SAUR = the Sunshine package repository (channel repo-2026d on tak0dan/sunshineos-repo): the official source of Sunshine-only packages.
# Trust only a detached database signature made by the pinned repository key. Package contents are separately verified by pacman at install time.
SAUR_DB=${SAUR_DB:-https://github.com/tak0dan/sunshineos-repo/releases/download/repo-2026d/sunshine.db}
SAUR_SIGNER=${SAUR_SIGNER:-D529E172B85954614BE625CDA74372511A583EBA}
declare -A SAUR=()
saur_tmp=$(mktemp); saur_sig=$(mktemp)
trap 'rm -f "$saur_tmp" "$saur_sig"' EXIT
if ! curl -fsSL "$SAUR_DB" -o "$saur_tmp" 2>/dev/null || \
   ! curl -fsSL "$SAUR_DB.sig" -o "$saur_sig" 2>/dev/null || \
   ! python3 tools/verify-gpg-signer.py "$SAUR_SIGNER" "$saur_sig" "$saur_tmp"; then
  echo "check-sources: refused unverified Sunshine repository database ($SAUR_DB)" >&2
  exit 1
fi
if ! db_entries=$(bsdtar -tf "$saur_tmp" 2>/dev/null | grep '/$'); then
  echo "check-sources: signed Sunshine repository database is unreadable or has no package entries" >&2
  exit 1
fi
while read -r entry; do n=${entry%/}; SAUR[${n%-*-*}]=${n#${n%-*-*}-}; done <<< "$db_entries"
pkgs=("$@"); [ ${#pkgs[@]} -gt 0 ] || mapfile -t pkgs < <(ls pkgs)
for p in "${pkgs[@]}"; do
  f=pkgs/$p/PKGBUILD; [ -f "$f" ] || continue
  read -r name ver rel url git_source < <(bash -c '
    source "$1" 2>/dev/null
    git_source=
    for source_entry in "${source[@]}"; do
      case "$source_entry" in
        git+*) git_source=${source_entry#git+}; break ;;
        *::git+*) git_source=${source_entry#*::git+}; break ;;
      esac
    done
    printf "%s\t%s\t%s\t%s\t%s\n" "${pkgbase:-$pkgname}" "$pkgver" "${pkgrel:-1}" "${url:-none}" "$git_source"
  ' _ "$f" | head -1)
  [ -n "${ver:-}" ] || continue
  msg=""
  if [[ $url =~ github.com/tak0dan/([^/.]+) ]]; then
    repo=${BASH_REMATCH[1]}
    tag=
    if [ "$repo" = SunshineOS ]; then   # built from this tree: the source is the commit, so it must be pushed
      [ -z "$(git log --oneline '@{u}..HEAD' -- "pkgs/$p" 2>/dev/null)" ] && [ -z "$(git status --porcelain -- "pkgs/$p")" ] || msg="changes in pkgs/$p are not pushed to tak0dan/SunshineOS"
      repo=""
    fi
    if [[ $p == *-git ]]; then
      source_ref=${git_source#*#}; source_remote=${git_source%%#*}; source_query=HEAD
      if [[ $source_ref == branch=* ]]; then source_query="refs/heads/${source_ref#branch=}"; fi
      source_commit=$( [ -n "$git_source" ] && git ls-remote "$source_remote" "$source_query" 2>/dev/null | awk 'NR==1 {print $1}' )
      if [ -z "$source_remote" ] || [ -z "$source_commit" ]; then
        msg="cannot verify pushed VCS source revision for $name"
      elif [[ ! $ver =~ \.g([[:xdigit:]]{7,40})$ ]]; then
        msg="VCS package version $ver has no recognizable commit suffix"
      elif [[ ${source_commit,,} != "${BASH_REMATCH[1],,}"* ]]; then
        msg="NEWER or stale VCS source: pkgver $ver records ${BASH_REMATCH[1]}, current source is ${source_commit:0:12} in $source_remote"
      fi
    else
      if [ "$p" = sunshine-art-collection ]; then
        # This repository also has historical collection-N tags. For the
        # versioned art package, verify its matching release tag explicitly.
        [ -n "$repo" ] && git ls-remote --tags "https://github.com/tak0dan/$repo.git" "refs/tags/v$ver" 2>/dev/null | grep -q . && tag=$ver
      else
        [ -n "$repo" ] && tag=$(git ls-remote --tags "https://github.com/tak0dan/$repo.git" 2>/dev/null | sed 's#.*refs/tags/##; s#\^{}##' | sed 's/^v//' | sort -uV | tail -1)
      fi
      if [ -z "$repo" ]; then :
      elif [ -z "$tag" ]; then msg="no tag in tak0dan/$repo (push and tag it first)"
      elif [ "$(vercmp "$ver" "$tag")" -gt 0 ]; then msg="NEWER than its repository: pkgver $ver, latest tag $tag in tak0dan/$repo"; fi
    fi
  fi
  if [ -n "${SRCREPO[$p]:-}" ]; then
    git ls-remote --tags "https://github.com/tak0dan/${SRCREPO[$p]}.git" "refs/tags/v$ver-$rel" 2>/dev/null | grep -q . \
      || msg="tag v$ver-$rel is missing in tak0dan/${SRCREPO[$p]} (push and tag it first)"
    aur=""
  else
  aur=$(curl -fsS "https://aur.archlinux.org/rpc/v5/info?arg[]=$name" 2>/dev/null | python3 -c 'import sys,json;r=json.load(sys.stdin)["results"];print(r[0]["Version"] if r else "")' 2>/dev/null)
  fi
  saur=${SAUR[$name]:-}
  # Names in ambiguous-aur.txt intentionally take the AUR recipe for the ISO;
  # the older Sunshine-repository copy must not veto an AUR update.
  if [ -n "$saur" ] && ! grep -Fxq "$name" tools/ambiguous-aur.txt 2>/dev/null; then
    if [ -n "$aur" ]; then
      saur_pkgver=${saur%-*}
      [ "$(vercmp "$ver" "$saur_pkgver")" -le 0 ] || msg="${msg:+$msg; }NEWER than the SAUR: pkgver $ver here, $saur_pkgver in the Sunshine repository (publish to the SAUR first)"
    elif [ "$(vercmp "$ver-$rel" "$saur")" -gt 0 ]; then
      msg="${msg:+$msg; }NEWER than the SAUR: $ver-$rel here, $saur in the Sunshine repository (publish to the SAUR first)"
    fi
  fi
  if [ -n "$aur" ] && [ "$(vercmp "$ver-$rel" "$aur")" -gt 0 ]; then msg="${msg:+$msg; }NEWER than the AUR: $ver-$rel here, $aur on the AUR (push to the AUR first)"; fi
  if [ -n "$msg" ]; then
    if grep -qE "^$p([[:space:]]|\$)" tools/source-exceptions.txt 2>/dev/null; then echo "EXCEPTION  $p: $msg (listed in tools/source-exceptions.txt)"
    else echo "NEWER  $p: $msg"; bad=1; fi
  fi
done
[ $bad = 0 ] && echo "check-sources: no package is newer than its official source"
exit $bad
