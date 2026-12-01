# Maintainer: tak0dan
pkgname=sunshine-plasma-theme
pkgver=4.0.0
pkgrel=1
pkgdesc="Sunshine Plasma 6 Global Theme, widgets, decoration, menu icon and wallpaper"
arch=('any')
url="https://github.com/tak0dan/sunshine-plasma-theme"
license=('GPL-3.0-or-later' 'CC-BY-SA-4.0')
depends=('plasma-desktop' 'kdeplasma-addons' 'aurorae' 'breeze' 'hicolor-icon-theme')
makedepends=('git' 'python-pillow')
source=("$pkgname::git+$url.git#tag=v$pkgver")
sha256sums=('SKIP')
check() { "$srcdir/$pkgname/tests/run.sh"; }
package() { cp -a --no-preserve=ownership "$srcdir/$pkgname/usr" "$pkgdir/usr"; }
