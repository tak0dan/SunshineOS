#!/usr/bin/env bash
# Real makepkg metadata test; run as an unprivileged user in the Arch builder.
set -euo pipefail
src=$(cd "$(dirname "$0")/.." && pwd)
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
make_recipe() {
  mkdir -p "$work/$1"
  cat > "$work/$1/PKGBUILD" <<'PKG'
pkgname=prepack-fixture
pkgver=2.3
pkgrel=7
arch=(any)
license=(MIT)
# The source version must be unchanged in prepare/build/package.
prepare() { printf '%s' "$pkgver" > prepared; }
build() { test "$(cat prepared)" = 2.3; }
package() {
  test "$(cat prepared)" = 2.3
  install -Dm644 prepared "$pkgdir/usr/share/prepack-fixture/version"
}
PKG
}
make_recipe fixed
(cd "$work/fixed" && bash "$src/tools/build-prepacked.sh")
pkg=$(find "$work/fixed" -maxdepth 1 -name '*.pkg.tar.zst' -print)
[ "$(pacman -Qp "$pkg")" = 'prepack-fixture 2.3-0.1' ]
[ "$(vercmp 2.3-0.1 2.3-7)" -lt 0 ]
bsdtar -xOf "$pkg" .BUILDINFO | grep -qx 'pkgver = 2.3-0.1'
bsdtar -xOf "$pkg" usr/share/prepack-fixture/version | grep -qx '2.3'
# A VCS-style pkgver() refresh normally resets pkgrel=1 in makepkg.
make_recipe vcs
cat >> "$work/vcs/PKGBUILD" <<'PKG'
pkgver() { echo 2.3.r42.gabcdef; }
PKG
(cd "$work/vcs" && bash "$src/tools/build-prepacked.sh")
pkg=$(find "$work/vcs" -maxdepth 1 -name '*.pkg.tar.zst' -print)
[ "$(pacman -Qp "$pkg")" = 'prepack-fixture 2.3.r42.gabcdef-0.1' ]
[ "$(vercmp 2.3.r42.gabcdef-0.1 2.3.r42.gabcdef-1)" -lt 0 ]
# A checked-in prepacked recipe carries its upstream release separately.
make_recipe prelowered
cat >> "$work/prelowered/PKGBUILD" <<'PKG'
_sunshine_upstream_pkgrel=7
pkgrel=0.1
PKG
(cd "$work/prelowered" && bash "$src/tools/build-prepacked.sh")
pkg=$(find "$work/prelowered" -maxdepth 1 -name '*.pkg.tar.zst' -print)
[ "$(pacman -Qp "$pkg")" = 'prepack-fixture 2.3-0.1' ]
# A recipe that uses $pkgrel in its own paths still builds: the recipe is not edited.
make_recipe uses-rel
sed -i 's/^prepare() .*/prepare() { printf %s "$pkgver" > prepared; mkdir -p "rel-$pkgrel"; }\npkgver_check() { :; }/; s/^build() .*/build() { test -d "rel-$pkgrel"; }/' "$work/uses-rel/PKGBUILD"
(cd "$work/uses-rel" && bash "$src/tools/build-prepacked.sh")
grep -qx 'pkgrel=7' "$work/uses-rel/PKGBUILD"
[ "$(pacman -Qp "$work"/uses-rel/*.pkg.tar.zst)" = 'prepack-fixture 2.3-0.1' ]
# Upstream release 0 (wlogout): only a lower pkgver can sort below it.
make_recipe zero; sed -i 's/^pkgrel=7$/pkgrel=0/' "$work/zero/PKGBUILD"
(cd "$work/zero" && bash "$src/tools/build-prepacked.sh")
pkg=$(find "$work/zero" -maxdepth 1 -name '*.pkg.tar.zst' -print)
[ "$(pacman -Qp "$pkg")" = 'prepack-fixture 2.3pre-0.1' ]
[ "$(vercmp 2.3pre-0.1 2.3-0)" -lt 0 ]
# Sunshine-owned payloads retain the release version, with no first-update handoff.
make_recipe native
(cd "$work/native" && bash "$src/tools/build-prepacked.sh" --native)
pkg=$(find "$work/native" -maxdepth 1 -name '*.pkg.tar.zst' -print)
[ "$(pacman -Qp "$pkg")" = 'prepack-fixture 2.3-7' ]
printf '%s\n' 'prepacked metadata: fixed, VCS and native builds pass'
