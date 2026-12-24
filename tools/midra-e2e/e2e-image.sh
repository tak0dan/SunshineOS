#!/bin/sh
# Build an ext4 disk image from the finished container tree (no host root needed: mke2fs -d runs as root inside a container).
# usage: MIDRA_WORK=/var/tmp/midra150 e2e-image.sh [container]   (container defaults to midra150-e2e, image midra150-stage3:test)
set -e
W=${MIDRA_WORK:?}; C=${1:-midra150-e2e}; IMG=${MIDRA_BASE_IMAGE:-midra150-stage3:test}
mkdir -p "$W"; rm -f "$W/disk.img"
docker cp "$C":/boot/kernel-* "$W/kernel" 2>/dev/null || docker cp "$C":/boot/vmlinuz-* "$W/kernel"
docker cp "$C":/boot/initramfs-*.img "$W/initramfs.img"; chmod 644 "$W/kernel" "$W/initramfs.img"
truncate -s 16G "$W/disk.img"
docker export "$C" | docker run -i --rm --memory 2g -v "$W":/w "$IMG" sh -c 'mkdir /t && tar x -C /t --exclude="./proc/*" --exclude="./sys/*" --exclude="./dev/*" --exclude="./run/*"; mkdir -p /t/proc /t/sys /t/dev /t/run; : > /t/etc/resolv.conf; mke2fs -q -F -t ext4 -L midra -d /t /w/disk.img && echo IMAGE-OK'
