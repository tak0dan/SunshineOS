#!/usr/bin/env bash
# sunshine-midra-update [--rollback-list]: snapshot first (btrfs root), then a binary-first world update. Interrupted emerge resumes on rerun.
set -uo pipefail
SNAP=${MIDRA_SNAPDIR:-/.snapshots}
[ "${1:-}" = --rollback-list ] && { ls -1 "$SNAP" 2>/dev/null | grep '^midra-pre-' || echo "no midra snapshots"; exit 0; }
[ "$(id -u)" = 0 ] || { echo "run as root (sudo sunshine-midra-update)" >&2; exit 1; }
if [ "$(findmnt -no FSTYPE / 2>/dev/null)" = btrfs ] || [ -n "${MIDRA_FORCE_SNAP:-}" ]; then
  mkdir -p "$SNAP"; id=midra-pre-$(date +%Y%m%d-%H%M%S)
  btrfs subvolume snapshot -r / "$SNAP/$id" >/dev/null || { echo "snapshot failed; update NOT started" >&2; exit 1; }
  echo "snapshot $id taken. Recovery: boot the live ISO, mount the btrfs top level, run: sunshine-midra-rollback TOPLEVEL $id"
else echo "root is not btrfs: no snapshot possible; continuing (the previous kernel stays in /boot)" >&2; fi
emerge --resume >/dev/null 2>&1 && echo "resumed an interrupted update"
emerge --sync >/dev/null 2>&1 || emerge-webrsync || { echo "cannot sync the tree (offline?); nothing changed" >&2; exit 1; }
# Gentoo news can announce a manual step (profile change, config merge): show it before the update, like Redcore's Sisyphus does
if command -v eselect >/dev/null && n=$(eselect news count new 2>/dev/null) && [ "${n:-0}" -gt 0 ]; then
  echo "$n unread Gentoo news item(s) (read them with: eselect news read):" >&2; eselect news list 2>/dev/null | grep -F '[N]' >&2 || true
fi
exec emerge --update --deep --newuse --getbinpkg --usepkg --with-bdeps=n --keep-going @world
