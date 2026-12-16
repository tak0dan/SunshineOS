#!/usr/bin/env bash
# The illogical-impulse packages ship end-4's newest recipes (not the copies in pkgs/): put them where build-aur.sh prefers them.
set -euo pipefail
cd "$(dirname "$0")/.."
up=cache/end4-recipes
rm -rf "$up"; git clone -q --depth 1 https://github.com/end-4/dots-hyprland "$up"
for n in illogical-impulse-{quickshell-git,microtex-git,bibata-modern-classic-bin}; do
  [ -f "$up/sdata/dist-arch/$n/PKGBUILD" ] || { echo "end4-recipes: end-4 has no recipe for $n" >&2; exit 1; }
  rm -rf "build/pkgs-override/$n"; mkdir -p build/pkgs-override; cp -r "$up/sdata/dist-arch/$n" build/pkgs-override/
done
# qt6-avif-image-plugin is not in the official repositories (same replacement as make-iso.sh's DEAD_DEP)
sed -i -E 's/^(\s*)qt6-avif-image-plugin\s*$/\1kimageformats\n\1libavif/' build/pkgs-override/illogical-impulse-quickshell-git/PKGBUILD
echo "end4-recipes: end-4 $(git -C "$up" rev-parse --short HEAD)"
