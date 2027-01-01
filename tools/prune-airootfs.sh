#!/usr/bin/env bash
# Single source of truth per file: a file that a package of the live image ships comes ONLY from that package.
# archiso lays profile/airootfs down BEFORE pacstrap installs the packages, so a file in both places stops pacstrap
# ("exists in filesystem"). This removes from AIROOTFS every file or link that one of the given package archives ships;
# what no package ships stays. Directories are never removed. Run on the build copy of the profile (build.sh, in the container),
# never on the checkout: the checkout's airootfs is what the packages (sunshine-base ...) are staged from.
#   tools/prune-airootfs.sh AIROOTFS PACKAGE.pkg.tar.* ...     remove the owned files, say how many
#   tools/prune-airootfs.sh --check AIROOTFS PACKAGE...        remove nothing; list owned files still there, exit 1 if any
set -euo pipefail
check=0; [ "${1:-}" != --check ] || { check=1; shift; }
root=${1:?usage: prune-airootfs.sh [--check] AIROOTFS PACKAGE...}; shift
[ -d "$root" ] || { echo "prune-airootfs: $root is not a directory" >&2; exit 2; }
n=0
for pkg in "$@"; do
  [ -f "$pkg" ] || { echo "prune-airootfs: $pkg is missing" >&2; exit 2; }
  # .PKGINFO, .MTREE, .INSTALL, .BUILDINFO are package metadata; entries ending in / are directories
  while IFS= read -r path; do
    path=${path#./}
    case $path in ''|.*|*/) continue ;; esac
    if [ -e "$root/$path" ] || [ -L "$root/$path" ]; then
      n=$((n + 1))
      if [ $check = 1 ]; then echo "$path ($(basename "$pkg"))"; else rm -f -- "$root/$path"; fi
    fi
  done < <(bsdtar -tf "$pkg")
done
if [ $check = 1 ]; then [ "$n" = 0 ]; else echo "prune-airootfs: $n file(s) of the packages removed from the profile (the packages install them)"; fi
