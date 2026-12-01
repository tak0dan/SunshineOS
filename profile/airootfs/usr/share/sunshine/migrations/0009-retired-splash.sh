#!/usr/bin/env bash
# Retired splash versions. "Restore visuals" used to copy the whole Global Theme into ~/.local/share, where it hides the packaged theme for
# good and never updates; the copies made from older releases still show the old splash. Such a copy is set aside (kept as a backup) when its
# Splash.qml is, byte for byte, one of the retired versions (checksums from the release history; tools/retired-splash.sha256 in the sources).
# A modified Splash.qml is the user's own and stays. The current files are never matched, and the old file names are not what is checked:
# the current package still ships those names, with the current art.
[ -d /run/archiso ] && exit 0
ROOT=${SUNSHINE_ROOT:-}                       # test hook
T=$ROOT/usr/share/plasma/look-and-feel/com.sunshineos.sunshine
RETIRED='0305c7e15c86ca7813d038e6ef769b8dc57425cfd41ae6e5f28a91991eba9b23
755897b4563cd5a63a7b88ece4beebac3b5edc32980a4c639e8d7e299ffbd2ce
a9582bffc00ad7edafb830c7b162a158f8a3c838165f6150974232c04e65c1cf'
# the system theme has to be there to take over, and not be a retired one itself
if [ -f "$T/contents/splash/Splash.qml" ]; then sys_ok=1; else sys_ok=0; fi
rc=0
while IFS=: read -r user _ uid _ _ home _; do
  [ "$uid" -ge 1000 ] && [ "$uid" -lt 65534 ] || continue
  d=$home/.local/share/plasma/look-and-feel/com.sunshineos.sunshine
  as=(); [ "$(id -u)" -eq 0 ] && as=(runuser -u "$user" --)       # with that user's rights, never as root inside a home directory
  sum=$("${as[@]}" sha256sum "$d/contents/splash/Splash.qml" 2>/dev/null | cut -d' ' -f1) || true
  [ -n "$sum" ] || continue
  printf '%s\n' "$RETIRED" | grep -qx "$sum" || continue
  [ "$sys_ok" = 1 ] || { echo "$user: old theme copy kept, sunshine-plasma-theme is not installed yet"; rc=1; continue; }
  keep=$home/.local/share/sunshine/migration-backup/0009-$(date +%Y%m%d-%H%M%S)
  if "${as[@]}" mkdir -p "$keep" && "${as[@]}" mv "$d" "$keep/"; then echo "$user: old splash copy moved to $keep"; else echo "$user: could not move $d"; rc=1; fi
done < <(getent passwd)
exit $rc
