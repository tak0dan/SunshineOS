#!/usr/bin/env bash
# New signing keys and release channels (2026). Systems installed from an image have unpackaged copies of the tools in
# /usr/local/bin that come first in PATH and are called by name there; the old copies would put the retired repository
# address back. Each one whose packaged version exists is set aside and replaced by a link to it.
[ -d /run/archiso ] && exit 0
R=${SUNSHINE_MIGRATE_ROOT:-}
B=$R/var/lib/sunshine/migration-backup/0008; changed=
command -v pacman >/dev/null || exit 0
pacman -Qoq "$R/usr/bin/sunshine-repo" >/dev/null 2>&1 || exit 0     # without the packaged tools there is nothing to link to
for name in sunshine-repo sunshine-toolsync sunshine-update-run; do
  old=$R/usr/local/bin/$name; new=$R/usr/bin/$name
  [ -f "$old" ] && [ ! -L "$old" ] && [ -x "$new" ] || continue
  pacman -Qoq "$old" >/dev/null 2>&1 && continue
  mkdir -p "$B" && mv -f "$old" "$B/$name" && ln -s "/usr/bin/$name" "$old" || exit 1
  changed="$changed $name"
done
[ -z "$changed" ] || echo "now the packaged versions:$changed"
exit 0
