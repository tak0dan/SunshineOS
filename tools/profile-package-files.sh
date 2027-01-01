#!/usr/bin/env bash
# The package archives of the project repository ([sunshine]) that pacstrap will install for profile/packages.x86_64, dependencies
# included, one path per line (for tools/prune-airootfs.sh). Runs in the builder container after tools/prefetch.sh, which has synced
# the databases. Only the project's own repository is looked at: its packages are the ones built from the same tree as airootfs.
#   tools/profile-package-files.sh [PROFILE_DIR]     default /profile; SUNSHINE_PRUNE_REPOS: repositories to look at (default: sunshine)
set -euo pipefail
profile=${1:-/profile}
mapfile -t pkgs < <(grep -v '^\s*#' "$profile/packages.x86_64" | grep -v '^\s*$')
pacman --config "$profile/pacman.conf" -Sp --noconfirm --print-format '%r %l' "${pkgs[@]}" |
  awk -v repos=" ${SUNSHINE_PRUNE_REPOS:-sunshine} " 'index(repos, " " $1 " ") && $2 ~ /^file:\/\// { sub(/^file:\/\//, "", $2); print $2 }' | sort -u
