#!/usr/bin/env bash
set -euo pipefail

repo=${1:?usage: stage-sunshine-plasma-theme.sh REPO_ROOT PACKAGE_DIR}
package_dir=${2:?usage: stage-sunshine-plasma-theme.sh REPO_ROOT PACKAGE_DIR}
source_dir="$repo/BUILDING_MATERIALS/newpkgs/sunshine-plasma-theme"
test -f "$source_dir/tools/patch-menu-launcher.py"
test -f "$source_dir/tools/patch-plasma-defaults.py"
test -f "$source_dir/tests/menu-patch.sh"
test -f "$source_dir/PKGBUILD"

rm -rf "$package_dir/overrides"
mkdir -p "$package_dir/overrides/tests"
cp -a "$source_dir/PKGBUILD" "$package_dir/PKGBUILD"
cp -a "$source_dir/tools/patch-menu-launcher.py" "$package_dir/overrides/"
cp -a "$source_dir/tools/patch-plasma-defaults.py" "$package_dir/overrides/"
cp -a "$source_dir/tests/menu-patch.sh" "$package_dir/overrides/tests/"
