#!/usr/bin/env bash
# Gets an installed Sunshine OS system (sunshine-base 0.9 or later, any 2026 ISO) updating again when `sunshine-update` stops with
#   - "not a good signature by a trusted key" / "the manifest signature is not valid"  (the system trusts only older signing keys),
#   - "cannot resolve ... a dependency of sunshine-base"                               (a held tool is older than the base wants),
#   - "exists in filesystem" for files of sunshine-base                                (plain copies the tools sync wrote earlier).
# It needs only what such a system already has: bash, curl, gnupg, pacman, repo-keys. Run as root:
#   bash sunshine-recover.sh --check           show what is wrong, change nothing (no root needed)
#   sudo bash sunshine-recover.sh              fix it (asks once), then run sunshine-update
# The one thing it trusts is the full fingerprint written below: the key it downloads must match it exactly. Nothing else is taken on faith.
set -uo pipefail
KEY=D529E172B85954614BE625CDA74372511A583EBA               # Sunshine OS repository signing key 2026-D
URL=https://github.com/tak0dan/sunshineos-repo/releases/download/repo-2026d
PINS=/etc/repo-keys/sunshine.pins; CONF=/etc/pacman.conf
TRUSTED=/usr/share/pacman/keyrings/sunshine-2026-trusted
mode=fix; [ "${1:-}" = --check ] && mode=check; [ "${1:-}" = --yes ] && mode=yes
say() { printf '\n== %s\n' "$*"; }
die() { printf 'sunshine-recover: %s\n' "$*" >&2; exit 1; }
[ "$mode" = check ] || [ "$(id -u)" -eq 0 ] || die "run as root: sudo bash $0 $*"
for c in curl gpg pacman; do command -v "$c" >/dev/null || die "$c is required"; done

pinned=no; grep -qx "$KEY" "$PINS" /usr/share/repo-keys/sunshine.pins 2>/dev/null && pinned=yes
channel=$(awk '/^\[sunshine\]/{f=1;next} /^\[/{f=0} f&&/^Server/{print $3;exit}' "$CONF")
[ "$channel" = "$URL" ] && onnew=yes || onnew=no
base=$(pacman -Q sunshine-base 2>/dev/null | cut -d' ' -f2)
say "State"
echo "  signing key 2026-D pinned on this system: $pinned"
echo "  [sunshine] repository points at the current channel: $onnew ($channel)"
echo "  sunshine-base installed: ${base:-no}"
[ "$mode" = check ] && { echo; echo "  (check only: nothing was changed)"; exit 0; }
if [ "$mode" = fix ]; then
  printf '\nThis pins the Sunshine OS signing key %s,\nmoves [sunshine] to %s and upgrades the system. Go on? [y/N] ' "$KEY" "$URL"
  read -r a || a=; [ "${a,,}" = y ] || die "stopped, nothing was changed"
fi
[ "$(cat /sys/class/power_supply/AC*/online /sys/class/power_supply/ADP*/online 2>/dev/null | head -1)" = 0 ] && echo "warning: running on battery; plug in the charger before a long upgrade"

tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT

say "1/4  The signing key: downloaded over HTTPS, accepted only with the exact fingerprint"
curl --proto '=https' --tlsv1.2 -fsSL --max-filesize 1048576 "$URL/sunshine.gpg" -o "$tmp/k.gpg" || die "could not download the key (offline?)"
fprs=$(gpg --batch --no-options --with-colons --show-keys "$tmp/k.gpg" 2>/dev/null | awk -F: '$1=="pub"{n++} $1=="fpr"&&!s{s=1;print toupper($10)} END{if(n!=1)print "MANY"}')
[ "$fprs" = "$KEY" ] || die "the downloaded key is not $KEY (got: $fprs): nothing was trusted"
install -d -m755 "$(dirname "$PINS")"; cp -p "$PINS" "$tmp/pins.before" 2>/dev/null; had=$([ -f "$tmp/pins.before" ] && echo 1 || echo 0)
grep -qx "$KEY" "$PINS" 2>/dev/null || printf '%s\n' "$KEY" >> "$PINS"
pacman-key --add "$tmp/k.gpg" >/dev/null 2>&1
if command -v repo-keys >/dev/null; then
  repo-keys sync --name sunshine --url "$URL" --populate-trusted "$TRUSTED" || {
    if [ "$had" = 1 ]; then cp -p "$tmp/pins.before" "$PINS"; else rm -f "$PINS"; fi
    die "the key history and database of the repository did not verify: the pin was removed again"; }
else
  pacman-key --lsign-key "$KEY" >/dev/null 2>&1 || die "could not sign the key locally"
fi
echo "  key $KEY is trusted"

say "2/4  The [sunshine] repository: current channel"
if [ "$onnew" = no ]; then
  cp -a "$CONF" "$CONF.pre-recover"
  sed -i "/^\[sunshine\]/,/^\[/ s|^Server[[:space:]]*=.*|Server = $URL|" "$CONF"
  echo "  changed ([sunshine] was $channel; a copy of the old file: $CONF.pre-recover)"
fi
pacman -Sy --noconfirm || die "could not refresh the package databases"

say "3/4  The upgrade (files that only an older tools sync wrote may be taken over by the package, nothing else)"
adopt() {   # stdin: pacman output; prints --overwrite args only if EVERY conflict is such a file of sunshine-base or sunshine-keyring
  local out paths p; out=$(cat)
  paths=$(sed -nE 's#^sunshine-(base|keyring): (/[^ ]+) exists in filesystem$#\2#p' <<< "$out")
  [ -n "$paths" ] && [ "$(grep -c . <<< "$paths")" = "$(grep -c ' exists in filesystem$' <<< "$out")" ] || return 1
  while IFS= read -r p; do
    case $p in *..*|*\**|*\?*|*\[*|*\]*) return 1;; esac
    { [ -e "$p" ] || [ -L "$p" ]; } && ! pacman -Qqo "$p" >/dev/null 2>&1 || return 1
    printf '%s\n%s\n' --overwrite "${p#/}"
  done <<< "$paths"
}
log=$tmp/up.log
pacman -S --noconfirm --needed sunshine-keyring 2>&1 | tee "$log"; rc=${PIPESTATUS[0]}
if [ "$rc" != 0 ]; then mapfile -t ow < <(adopt < "$log") && [ "${#ow[@]}" -gt 0 ] && { echo "  taking over ${#ow[@]} plain copies"; pacman -S --noconfirm --needed "${ow[@]}" sunshine-keyring; rc=$?; }; fi
[ "$rc" = 0 ] || die "the keyring package could not be installed (see above); nothing else was changed"
pacman -Su --noconfirm 2>&1 | tee "$log"; rc=${PIPESTATUS[0]}
if [ "$rc" != 0 ]; then mapfile -t ow < <(adopt < "$log") && [ "${#ow[@]}" -gt 0 ] && { echo "  taking over ${#ow[@]} plain copies"; pacman -Su --noconfirm "${ow[@]}"; rc=$?; }; fi
if [ "$rc" != 0 ]; then
  echo; echo "The upgrade stopped for a reason this script does not repair on its own:"; grep -E '^(error|warning: cannot resolve|:: unable|:: installing)' "$log" | head -12
  die "see above. Nothing was removed. Open an issue with this output, or run: sunshine-update"
fi

say "4/4  sunshine-update"
if command -v sunshine-update >/dev/null; then sunshine-update || die "sunshine-update reported a problem (see above)"; else echo "  sunshine-update is not installed: pacman -S sunshine-base"; fi
echo; echo "Done: this system trusts the current Sunshine OS key and updates normally."
