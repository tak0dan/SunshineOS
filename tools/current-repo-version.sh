#!/usr/bin/env bash
# Return the newest version of exactly one package name in a local pacman repo.
# Split -debug archives must not masquerade as the main package.
set -euo pipefail
name=${1:?usage: current-repo-version.sh PACKAGE REPO_DIR}
repo=${2:?usage: current-repo-version.sh PACKAGE REPO_DIR}
shopt -s nullglob
versions=()
for path in "$repo/$name"-*.pkg.tar.zst; do
  file=${path##*/}
  case "$file" in
    "$name-"*-any.pkg.tar.zst) rest=${file#"$name-"}; rest=${rest%-any.pkg.tar.zst} ;;
    "$name-"*-x86_64.pkg.tar.zst) rest=${file#"$name-"}; rest=${rest%-x86_64.pkg.tar.zst} ;;
    *) continue ;;
  esac
  # pkgver may contain letters, epochs, dots and source revision markers
  # (for example 0.6.0.r45.gabcdef0); pkgrel remains the final integer field.
  [[ "$rest" =~ ^([^-]+)-([0-9]+)$ ]] || continue
  versions+=("${BASH_REMATCH[1]}-${BASH_REMATCH[2]}")
done
((${#versions[@]})) || exit 1
printf '%s\n' "${versions[@]}" | sort -V | tail -n 1
