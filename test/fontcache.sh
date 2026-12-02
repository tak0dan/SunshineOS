#!/usr/bin/env bash
# The image must carry a valid system font cache. Installs fontconfig into an empty root the way mkarchiso does (SOURCE_DATE_EPOCH set, the
# profile's build hooks), packs and unpacks it as a squashfs and asks fontconfig whether the cache is still valid. Needs docker and the
# sunshineos-builder image; about a minute.   test/fontcache.sh [--without-hook]
set -euo pipefail
cd "$(dirname "$0")/.."
hook=$PWD/profile/airootfs/etc/pacman.d/hooks/97-sunshine-fontcache-build.hook
[ "${1:-}" = --without-hook ] && hook=/dev/null
docker run --rm --memory 800m --network host -v "${SUNSHINE_CACHE:-$PWD/cache}/pacman:/pkgcache:ro" -v "$hook:/build.hook:ro" --entrypoint bash sunshineos-builder -c '
  set -e
  mkdir -p /tmp/r/var/lib/pacman /tmp/c /tmp/h; cat /build.hook > /tmp/h/97-sunshine-fontcache-build.hook; [ -s /tmp/h/97-sunshine-fontcache-build.hook ] || rm /tmp/h/*
  export SOURCE_DATE_EPOCH=$(( $(date +%s) - 600 ))
  pacman -r /tmp/r -Sy --noconfirm --hookdir /tmp/h --cachedir /tmp/c --cachedir /pkgcache filesystem bash coreutils findutils fontconfig ttf-liberation >/tmp/l 2>&1 || { tail -20 /tmp/l; exit 1; }
  mksquashfs /tmp/r /tmp/r.sfs -quiet -no-progress >/dev/null; unsquashfs -q -n -d /tmp/u /tmp/r.sfs >/dev/null
  unset SOURCE_DATE_EPOCH
  sums() { (cd /tmp/u/var/cache/fontconfig && ls | grep cache- | xargs -r md5sum); }
  before=$(sums)
  [ -n "$before" ] || { echo "FAIL: the packed image has no system font cache"; exit 1; }
  chroot /tmp/u /usr/bin/fc-cache -s >/dev/null 2>&1      # rewrites the cache of every directory whose cache is stale
  if [ "$before" = "$(sums)" ]; then echo "PASS: the packed image has a valid system font cache ($(wc -l <<<"$before") files)"
  else echo "FAIL: fontconfig found the cache of the packed image stale and rebuilt it"; exit 1; fi'
