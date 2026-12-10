#!/usr/bin/env bash
# Run only in a disposable container: real session files, no display required.
set -euo pipefail
[ -e /.dockerenv ] || [ -e /run/.containerenv ] || { echo 'disposable container required' >&2; exit 2; }
chooser=${1:?path to sunshine-desktops}
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"; rm -f /usr/share/xsessions/xfce-policy-fixture.desktop /usr/share/wayland-sessions/sway-policy-fixture.desktop' EXIT
mkdir -p "$tmp/bin" /usr/share/xsessions /usr/share/wayland-sessions
printf '#!/bin/sh\nexit 1\n' > "$tmp/bin/pacman"
chmod +x "$tmp/bin/pacman"
printf '[Desktop Entry]\nName=Xfce fixture\n' > /usr/share/xsessions/xfce-policy-fixture.desktop
printf '[Desktop Entry]\nName=Sway fixture\n' > /usr/share/wayland-sessions/sway-policy-fixture.desktop
out=$(PATH="$tmp/bin:$PATH" "$chooser" list)
for name in xfce sway; do
  line=$(awk -v n="$name" '$1 == n {print; exit}' <<< "$out")
  [[ "$line" == *installed* ]] || { echo "FAIL: $name session not recognized: $line" >&2; exit 1; }
done
echo 'desktop sessions: X11-only and Wayland-only recognized'
