#!/usr/bin/env bash
# Installs the kernel the app stands for (kernel-zen -> linux-zen, kernel-cachyos -> linux-cachyos) through sunshine-kernel, which also
# adds the matching NVIDIA/ZFS driver modules and rebuilds the boot menu. sunshine-kernel decides whether the name exists in the enabled
# repositories. Needs the internet: waits (exit 75) until it is there.
# args: id user home   (runs as root)
ID=$1
curl -fsI --max-time 8 https://archlinux.org >/dev/null 2>&1 || { echo "kernel-install: offline, waiting for the internet"; exit 75; }
exec /usr/local/bin/sunshine-kernel install "linux-${ID#kernel-}"
