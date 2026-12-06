#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

grep -qx 'gamescope' profile/packages.x86_64
grep -qx 'steam' profile/packages.x86_64
grep -Eq '^\[multilib\]$' profile/pacman.conf
grep -Fq 'grep -q "^\[multilib\]$" /etc/pacman.conf' tools/aur-list.sh
grep -Fq 'grep -q "^\[multilib\]$" /etc/pacman.conf' build-aur.sh
grep -Fq 'CMAKE_BUILD_PARALLEL_LEVEL=$BUILD_JOBS' build-aur.sh
grep -Fq 'NINJAFLAGS=-j$BUILD_JOBS' build-aur.sh

repo=$(mktemp -d)
trap 'rm -rf "$repo"' EXIT
touch "$repo/calamares-3.4.2-10-x86_64.pkg.tar.zst"
touch "$repo/calamares-debug-3.4.2-10-x86_64.pkg.tar.zst"
touch "$repo/calamares-3.4.1-20-x86_64.pkg.tar.zst"
[[ $(tools/current-repo-version.sh calamares "$repo") == 3.4.2-10 ]]

# The overlay recipe is generated from this canonical package source.
grep -Eq '^pkgrel=6$' BUILDING_MATERIALS/newpkgs/sunshine-plasma-theme/PKGBUILD
grep -Fq 'commit=f6d4668ee7dd136a54f4764c88a49791c5b7dece' BUILDING_MATERIALS/newpkgs/sunshine-plasma-theme/PKGBUILD
remote=$(git ls-remote --tags https://github.com/tak0dan/sunshine-plasma-theme.git refs/tags/v4.1.4)
grep -q '^f6d4668ee7dd136a54f4764c88a49791c5b7dece[[:space:]]' <<<"$remote"

# Exercise the real package-source classifier against the builder's pacman
# configuration; official Steam must never be treated as an AUR recipe.
aur=$(tools/aur-list.sh)
if grep -qx steam <<<"$aur"; then
  echo "official multilib package steam was incorrectly classified as AUR" >&2
  exit 1
fi
echo "builder package sources: Steam is official multilib; theme source pin exists"
