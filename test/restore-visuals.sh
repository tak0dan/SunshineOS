#!/usr/bin/env bash
set -euo pipefail
repo=$(cd "$(dirname "$0")/.." && pwd)
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
home=$tmp/home; bin=$tmp/bin; skel=$tmp/skel
mkdir -p "$home/.local/share/sunshine/visuals/20261204/src/profiles/xfce/config/xfce4" "$bin" "$skel/.config/gtk-3.0"
printf '<channel name="xfce4-panel"/>' > "$home/.local/share/sunshine/visuals/20261204/src/profiles/xfce/config/xfce4/xfconf.xml"
printf '[Settings]\ngtk-theme-name=Breeze-Dark\n' > "$skel/.config/gtk-3.0/settings.ini"
cat > "$bin/pacman" <<'SH'
#!/usr/bin/env bash
[ "${2:-}" = xfce4-session ]
SH
chmod +x "$bin/pacman"
cat > "$tmp/bash-env" <<'SH'
sec() { :; }
sun_wait() { shift; shift; "$@"; }
ok() { :; }
bad() { printf 'unexpected restore failure: %s\n' "$*" >&2; }
sun_success_anim() { :; }
cozy_done() { :; }
SH
HOME="$home" PATH="$bin:$PATH" BASH_ENV="$tmp/bash-env" SUNSHINE_SKEL="$skel" \
  bash "$repo/overlay/system/usr/local/bin/sunshine-restore-visuals" --offline
test -f "$home/.config/xfce4/xfconf.xml"
grep -q 'xfce4-panel' "$home/.config/xfce4/xfconf.xml"
echo "Xfce profile restored without Plasma"
