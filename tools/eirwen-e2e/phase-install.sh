#!/usr/bin/env bash
# Phase A (hold the VM slot): NixOS live ISO -> real Eirwen installer hook on a fresh disk.  Usage: phase-install.sh [gpt|msdos] [ext4|btrfs]
# Needs ISO_DIR with nixos-minimal.iso, bzImage, initrd and INIT (the live system's init path from its grub.cfg).
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd); e2e="$here/e2e.py"
ISO_DIR=${ISO_DIR:-/var/tmp/eirwen-nixiso}; layout=${1:-gpt}; fs=${2:-ext4}
: "${INIT:?set INIT to the live system init path from the ISO grub.cfg}"
export INIT EIRWEN_E2E_INIT=$INIT
log=${EIRWEN_E2E:-/var/tmp/eirwen-e2e}/logs; mkdir -p "$log"
"$e2e" live "$ISO_DIR/nixos-minimal.iso" "$ISO_DIR/bzImage" "$ISO_DIR/initrd" --fresh
# disk-backed upper layer for the live nix store (before anything is built), then restart the daemon on it
"$e2e" ssh 'mkfs.ext4 -q -F /dev/disk/by-id/virtio-EIRWENSCR && mkdir -p /scratch && mount /dev/disk/by-id/virtio-EIRWENSCR /scratch && mkdir -p /scratch/store /scratch/work &&
  systemctl stop nix-daemon.socket nix-daemon.service &&
  mount -t overlay overlay -o lowerdir=/nix/.ro-store,upperdir=/scratch/store,workdir=/scratch/work /nix/store &&
  systemctl start nix-daemon.socket; df -h /nix/store | tail -1'
rev=$(tr -d '\n' < "$here/../../nixos/eirwen/nixpkgs-revision")
# python3 and git are in the Arch live image; the NixOS live image needs them from the same pinned nixpkgs.
"$e2e" ssh "NIX_CONFIG='experimental-features = nix-command' nix-env -f https://github.com/NixOS/nixpkgs/archive/$rev.tar.gz -iA python3 git openssl" 2>&1 | tail -3
"$here/push.sh"
"$e2e" ssh "export SUNSHINE_EIRWEN_NIX_SANDBOX=true; cd /root && nohup ./stage-target.sh $layout $fs > /root/install.log 2>&1 &"
start=$(date +%s)
while "$e2e" ssh "pgrep -f '[s]unshine-eirwen-install' >/dev/null || pgrep -f '[s]tage-target.sh' >/dev/null"; do
  sleep 30; "$e2e" ssh 'tail -n1 /root/install.log' | cut -c1-160 || true
  (( $(date +%s) - start < 7200 )) || { echo "install exceeded 2 h" >&2; break; }
done
"$e2e" ssh 'cat /root/install.log' > "$log/install-$layout-$fs.log" || true
tail -5 "$log/install-$layout-$fs.log"
"$e2e" ssh 'sync; umount -R /mnt' || true
"$e2e" ssh 'systemctl poweroff' || true
sleep 8; "$e2e" stop
