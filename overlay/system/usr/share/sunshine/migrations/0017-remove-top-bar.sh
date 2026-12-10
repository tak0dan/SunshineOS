#!/usr/bin/env bash
# The Plasma top bar is gone (it overlapped windows). A saved layout keeps its panels, so every user who has our bar gets a one-time
# autostart entry that removes it at the next login. A top panel the user built with other widgets is left alone.
for h in ${SUNSHINE_HOMES:-/home/*}; do
  rc=$h/.config/plasma-org.kde.plasma.desktop-appletsrc
  [ -f "$rc" ] && grep -q 'com\.sunshineos\.graphs' "$rc" || continue
  mkdir -p "$h/.config/autostart"
  rm -f "$h/.config/autostart/sunshine-topbar-fix.desktop"
  cat > "$h/.config/autostart/sunshine-remove-top-bar.desktop" <<'EOT'
[Desktop Entry]
Type=Application
Name=Sunshine: remove the old top bar
Exec=sh -c 'sleep 8; qdbus6 org.kde.plasmashell /PlasmaShell org.kde.PlasmaShell.evaluateScript "var ours=[\\"org.kde.plasma.weather\\",\\"org.kde.plasma.userswitcher\\",\\"org.kde.plasma.panelspacer\\",\\"org.kde.plasma.digitalclock\\",\\"org.kde.plasma.systemmonitor\\",\\"com.sunshineos.graphs\\"]; for (var p of panels()) if (p.location==\\"top\\" && p.widgets().every(function(w){return ours.indexOf(w.type)>=0})) p.remove();" && rm -f "$HOME/.config/autostart/sunshine-remove-top-bar.desktop"'
X-KDE-autostart-phase=2
EOT
  chown --reference="$h" "$h/.config/autostart" "$h/.config/autostart/sunshine-remove-top-bar.desktop" 2>/dev/null
  echo "the top bar of ${h##*/} will be removed at the next login"
done
exit 0
