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
rev=$(tr -d '\n' < "$here/../../nixos/eirwen/nixpkgs-revision")
# python3 and git are in the Arch live image; the NixOS live image needs them from the same pinned nixpkgs.
"$e2e" ssh "NIX_CONFIG='experimental-features = nix-command' nix-env -f https://github.com/NixOS/nixpkgs/archive/$rev.tar.gz -iA python3 git" 2>&1 | tail -3
"$here/push.sh"
"$e2e" ssh "cd /root && nohup ./stage-target.sh $layout $fs > /root/install.log 2>&1 &"
start=$(date +%s)
while "$e2e" ssh 'pgrep -f sunshine-eirwen-install >/dev/null || pgrep -f stage-target.sh >/dev/null' ; do
  sleep 30; "$e2e" ssh 'tail -n1 /root/install.log' | cut -c1-160 || true
  (( $(date +%s) - start < 7200 )) || { echo "install exceeded 2 h" >&2; break; }
done
"$e2e" ssh 'cat /root/install.log' > "$log/install-$layout-$fs.log" || true
tail -5 "$log/install-$layout-$fs.log"
"$e2e" ssh 'sync; umount -R /mnt' || true
"$e2e" ssh 'systemctl poweroff' || true
sleep 8; "$e2e" stop
