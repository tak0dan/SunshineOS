#!/usr/bin/env bash
# From sunshine-base 0.9-51 on, the package owns files that the tools sync had installed earlier as plain copies. Pacman refuses to
# replace such a file ("exists in filesystem"), and an updater from before that version cannot adopt them. Here, before the package
# update runs, those copies are moved out of the way (kept in /var/lib/sunshine/tools-backup); the package brings the same files back.
# Only systems whose sunshine-base is older than 0.9-51 are touched, and only files that no package owns.
R=${SUNSHINE_ROOT:-}
SINCE=0.9-51
command -v pacman >/dev/null && pacman -Qq sunshine-base >/dev/null 2>&1 || exit 0
have=$(pacman -Q sunshine-base | cut -d' ' -f2)
[ "$(vercmp "$have" "$SINCE")" -lt 0 ] || exit 0
BK=$R/var/lib/sunshine/tools-backup/released-to-base-$(date +%Y%m%d%H%M%S); n=0
while IFS= read -r p; do
  f=$R/$p
  [ -f "$f" ] && [ ! -L "$f" ] || continue
  pacman -Qoq "/$p" >/dev/null 2>&1 && continue          # owned by a package: nothing to do
  mkdir -p "$BK/$(dirname "$p")" && mv -f "$f" "$BK/$p" && n=$((n+1))
done <<'LIST'
etc/systemd/system.conf.d/50-sunshine-watchdog.conf
usr/share/applications/sunshine-visuals.desktop
usr/share/libalpm/hooks/00-sunshine-readonly-open.hook
usr/share/libalpm/hooks/60-sunshine-bootguard.hook
usr/share/libalpm/hooks/96-sunshine-visuals.hook
usr/share/libalpm/hooks/99-sunshine-readonly-close.hook
usr/share/sunshine/migrations/0010-pastel-boot-colours.sh
usr/share/sunshine/migrations/0011-zram-marker.sh
usr/share/sunshine/migrations/0012-gaming-file-limit.sh
usr/share/sunshine/migrations/0013-welcome-all-desktops.sh
usr/share/sunshine/migrations/0014-selfrepair-watchdog.sh
usr/share/sunshine/migrations/0015-selfrepair-bootguard.sh
usr/share/sunshine/migrations/0016-selfrepair-fallback-initramfs.sh
usr/share/sunshine/migrations/0017-remove-top-bar.sh
usr/share/sunshine/migrations/0018-standard-launcher.sh
LIST
[ "$n" = 0 ] || echo "$n file(s) left to sunshine-base (copies kept in ${BK#"$R"})"
exit 0
