# Maintainer: tak0dan
pkgname=sunshine-starmap
pkgver=1.1.9
pkgrel=1
pkgdesc="Sunshine OS flavors: the installer's star map where you choose your Sun and its moons"
arch=('any')
url="https://github.com/tak0dan/sunshine-starmap"
license=('GPL-3.0-or-later')
depends=('python' 'arch-install-scripts' 'curl')

package() {
  cd "$startdir"
  install -Dm755 bin/sunshine-flavor "$pkgdir/usr/bin/sunshine-flavor"
  install -dm755 "$pkgdir/usr/share/sunshine"
  cp -a flavors "$pkgdir/usr/share/sunshine/flavors"
  chmod -R u=rwX,go=rX "$pkgdir/usr/share/sunshine/flavors"
  find "$pkgdir/usr/share/sunshine/flavors" -path '*/root/usr/local/bin/*' -type f -exec chmod 755 {} +
  install -dm755 "$pkgdir/usr/share/sunshine/fastfetch/logos"
  for sun in sol sirius betelgeuse capella polaris canopus eirwen eliz; do
    ln -s "/usr/share/sunshine/flavors/$sun/logo.png" "$pkgdir/usr/share/sunshine/fastfetch/logos/$sun.png"
  done
  install -Dm644 fastfetch/sunshineos.txt "$pkgdir/usr/share/sunshine/fastfetch/logos/sunshineos.txt"
  install -Dm644 README.md "$pkgdir/usr/share/doc/$pkgname/README.md"
}
