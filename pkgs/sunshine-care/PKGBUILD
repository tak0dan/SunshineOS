# Maintainer: tak0dan <200241398+tak0dan@users.noreply.github.com>
pkgname=sunshine-care
pkgver=0.1.0
pkgrel=1
pkgdesc='Sunshine OS care framework: update, health, repair and self-repair behind one front door'
arch=('any')
url='https://github.com/tak0dan/sunshine-care'
license=('GPL-3.0-or-later')
# deliberately small: the engine must install on a plain Arch system; whatever else a repair needs is detected at run time (spec sec 5.5)
depends=('bash' 'python' 'coreutils' 'pacman' 'util-linux')
optdepends=('sunshine-health: the health checks and their repairs'
            'sunshine-update: the update engine'
            'sunshine-snapshot: restore points'
            'sunshine-base: the Sunshine tools and the terminal look')
source=("git+$url.git#tag=v$pkgver")
sha256sums=('SKIP')   # a git tag

check() {
  cd "$srcdir/$pkgname"
  python3 -I -m unittest discover -s tests
}

package() {
  cd "$srcdir/$pkgname"
  install -Dm755 bin/sunshine-care "$pkgdir/usr/bin/sunshine-care"
  install -d "$pkgdir/usr/lib/sunshine-care"
  cp -r sunshine_care "$pkgdir/usr/lib/sunshine-care/"
  find "$pkgdir/usr/lib/sunshine-care" -name __pycache__ -prune -exec rm -rf {} +
  install -Dm644 -t "$pkgdir/usr/share/sunshine/fixes.d" fixes.d/*.toml
  install -Dm644 LICENSE "$pkgdir/usr/share/licenses/$pkgname/LICENSE"
}
