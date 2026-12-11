#!/usr/bin/env bash
# The custom Sunshine start menu did not open; the menu is now KDE's application launcher. A saved panel still names the old widget, and the
# running Plasma shell rewrites that file, so each such user gets a one-time autostart entry that swaps it with the shell stopped.
for h in ${SUNSHINE_HOMES:-/home/*}; do
  rc=$h/.config/plasma-org.kde.plasma.desktop-appletsrc
  [ -f "$rc" ] && grep -q '^plugin=com\.sunshineos\.startmenu$' "$rc" || continue
  mkdir -p "$h/.config/autostart"
  cat > "$h/.config/autostart/sunshine-standard-launcher.desktop" <<'EOT'
[Desktop Entry]
Type=Application
Name=Sunshine: use the standard application menu
Exec=sh -c 'sleep 8; systemctl --user stop plasma-plasmashell.service && sed -i "s/^plugin=com\\\\.sunshineos\\\\.startmenu$/plugin=org.kde.plasma.kickoff/" "$HOME/.config/plasma-org.kde.plasma.desktop-appletsrc" && rm -f "$HOME/.config/autostart/sunshine-standard-launcher.desktop"; systemctl --user start plasma-plasmashell.service'
X-KDE-autostart-phase=2
EOT
  chown --reference="$h" "$h/.config/autostart" "$h/.config/autostart/sunshine-standard-launcher.desktop" 2>/dev/null
  echo "the menu of ${h##*/} will be replaced at the next login"
done
exit 0
