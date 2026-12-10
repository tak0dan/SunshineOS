#!/usr/bin/env bash
set -u
R=${SUNSHINE_ROOT:-}
BOOTGUARD=$R/usr/bin/sunshine-bootguard
[ -x "$BOOTGUARD" ] || exit 0
# enable checks UEFI, the btrfs @ root, the in-root /boot and the EFI mount itself.
# Unsupported layouts remain usable and report why protection was skipped.
"$BOOTGUARD" enable || true
