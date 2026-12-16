#!/bin/sh
# Build, install, upgrade from 0.1.0 and remove the real package in a throwaway container.
set -eu
here=$(cd "$(dirname "$0")/.." && pwd)
old=$(mktemp -d)
trap 'rm -rf "$old"' EXIT
git -C "$here" archive df9420c . | tar -x -C "$old"
docker build -q -t sunshine-crypto-test:arch - <"$here/tests/Dockerfile.arch" >/dev/null
docker run --rm --network none -v "$here:/src:ro" -v "$old:/old:ro" sunshine-crypto-test:arch bash -euc '
  build() { cp -r "$1" /tmp/$2; chown -R nobody /tmp/$2; cd /tmp/$2; setpriv --reuid=65534 --regid=65534 --clear-groups env HOME=/tmp makepkg -d >/tmp/$2.log 2>&1 || { cat /tmp/$2.log; exit 1; }; }
  build /old old; build /src new
  sha256sum /etc/ssl/openssl.cnf /etc/gnutls/config >/tmp/sums
  pacman -U --noconfirm /tmp/old/*.pkg.tar.zst >/dev/null
  sunshine-crypto set require-hybrid >/dev/null
  pacman -U --noconfirm /tmp/new/*.pkg.tar.zst
  sunshine-crypto status
  test ! -e /etc/ssh/ssh_config.d/95-sunshine-pqc.conf
  test -L /etc/ssh/ssh_config.d/10-sunshine-crypto.conf
  pacman -U --noconfirm /tmp/new/*.pkg.tar.zst >/dev/null   # reinstall: revalidate
  sunshine-crypto set strict --yes
  pacman -R --noconfirm sunshine-crypto-profile
  test ! -e /var/lib/sunshine-crypto
  test -z "$(find /etc/ssh /usr/lib/sunshine-crypto /usr/share/sunshine-crypto -name "*sunshine*" 2>/dev/null)"
  sha256sum -c --quiet /tmp/sums
  pacman -U --noconfirm /tmp/new/*.pkg.tar.zst
  sunshine-crypto status
  echo LIFECYCLE OK
'
