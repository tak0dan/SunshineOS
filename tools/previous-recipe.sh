#!/usr/bin/env bash
# In the git clone of a package recipe: check out the recipe of the upstream version BEFORE the current one, so the prepacked copy
# is one version behind and the very first update replaces it from its own source. Exit 0: switched. Exit 1: left as it is
# (a VCS recipe computes its version from upstream, or the history knows only one version). Recipes are only read, never executed.
set -uo pipefail
[ -f PKGBUILD ] && ! grep -q '^pkgver()' PKGBUILD || exit 1
ver() { git show "$1:./PKGBUILD" 2>/dev/null | sed -n 's/^pkgver=//p' | head -1; }
now=$(ver HEAD); [ -n "$now" ] || exit 1
for c in $(git log --format=%H -- .); do
  old=$(ver "$c")
  [ -n "$old" ] && [ "$old" != "$now" ] || continue
  git checkout -q "$c" -- . && echo "prepacking the previous version: $old (current: $now)" && exit 0
  exit 1
done
exit 1
