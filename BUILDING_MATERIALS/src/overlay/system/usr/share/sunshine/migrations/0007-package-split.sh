#!/usr/bin/env bash
# Restore points, the toolbox and the theme moved into their own packages. Old unpackaged copies would shadow them (/usr/local/bin comes first),
# and the old Timeshift hook ran on btrfs systems too. Only files no package owns are removed (a copy is kept).
[ -d /run/archiso ] && exit 0
B=/var/lib/sunshine/migration-backup/0007; changed=
drop() { [ -e "$1" ] || return 0; pacman -Qoq "$1" >/dev/null 2>&1 && return 0; mkdir -p "$B$(dirname "$1")"; mv -f "$1" "$B$1"; changed="$changed $1"; }
if command -v pacman >/dev/null && pacman -Qq sunshine-snapshot >/dev/null 2>&1; then
  drop /usr/local/bin/sunshine-snapshot; drop /usr/local/bin/sunshine-snapshots-setup; drop /usr/share/libalpm/hooks/01-sunshine-timeshift-pre.hook
  # one backend, written down once (design 6.6): systems installed before get theirs detected now
  grep -qE '^BACKEND=' /etc/sunshine/snapshots.conf 2>/dev/null || sunshine-snapshot setup / || true
fi
pacman -Qq sunshine-toolbox >/dev/null 2>&1 && { drop /usr/local/bin/sunshine-toolbox; drop /usr/share/applications/sunshine-toolbox.desktop.local; }
[ -n "$changed" ] && echo "set aside:$changed"
exit 0
