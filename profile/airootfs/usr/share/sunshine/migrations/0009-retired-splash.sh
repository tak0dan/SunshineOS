#!/usr/bin/env bash
# The retired five-ray splash. "Restore visuals" copied the whole Global Theme into ~/.local/share, where it hides the packaged one for
# good, and old images and tool releases left its sprite in /usr/share without a package. Both are set aside (kept as a backup).
# A user's own theme copy is only touched when it carries the retired sprite.
[ -d /run/archiso ] && exit 0
ROOT=${SUNSHINE_ROOT:-}                       # test hook
T=$ROOT/usr/share/plasma/look-and-feel/com.sunshineos.sunshine
B=$ROOT/var/lib/sunshine/migration-backup/0009
sprite=$T/contents/splash/images/logo-sprite.png
# system copy: only a file no package owns, and only when the installed splash does not use it
if [ -f "$sprite" ] && ! grep -qs logo-sprite "$T/contents/splash/Splash.qml" && ! pacman -Qoq "$sprite" >/dev/null 2>&1; then
  mkdir -p "$B" && mv -f "$sprite" "$B/" && echo "set aside: $sprite"
fi
# user copies, handled with that user's own rights (never as root inside a home directory)
rc=0
while IFS=: read -r user _ uid _ _ home _; do
  [ "$uid" -ge 1000 ] && [ "$uid" -lt 65534 ] || continue
  d=$home/.local/share/plasma/look-and-feel/com.sunshineos.sunshine
  as=(); [ "$(id -u)" -eq 0 ] && as=(runuser -u "$user" --)
  "${as[@]}" test -f "$d/contents/splash/images/logo-sprite.png" 2>/dev/null || "${as[@]}" grep -qs logo-sprite "$d/contents/splash/Splash.qml" || continue
  # without the system theme the copy is the only one there is: keep it and try again after the package is in
  [ -f "$T/contents/splash/Splash.qml" ] || { echo "$user: old theme copy kept, sunshine-plasma-theme is not installed yet"; rc=1; continue; }
  keep=$home/.local/share/sunshine/migration-backup/0009-$(date +%Y%m%d-%H%M%S)
  if "${as[@]}" mkdir -p "$keep" && "${as[@]}" mv "$d" "$keep/"; then echo "$user: old splash copy moved to $keep"; else echo "$user: could not move $d"; rc=1; fi
done < <(getent passwd)
exit $rc
