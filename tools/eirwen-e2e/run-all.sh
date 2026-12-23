#!/usr/bin/env bash
# Whole Eirwen end-to-end run under ONE hold of the VM slot:  flock /var/tmp/sunshine-vm-slot.lock tools/eirwen-e2e/run-all.sh [gpt|msdos] [ext4|btrfs]
# Needs INIT (live init path from the NixOS ISO grub.cfg) and ISO_DIR (nixos-minimal.iso, bzImage, initrd).  Result: $EIRWEN_E2E/logs.
set -uo pipefail
here=$(cd "$(dirname "$0")" && pwd)
"$here/phase-install.sh" "$@" && "$here/phase-boot.sh"
