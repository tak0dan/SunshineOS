#!/usr/bin/env bash
# The first-login window was started only on Plasma (OnlyShowIn=KDE). Show it on every desktop, unless the file was changed.
F=${SUNSHINE_ROOT:-}/etc/xdg/autostart/sunshine-welcome.desktop
[ -f "$F" ] || exit 0
[ "$(cat "$F")" = "$(printf '[Desktop Entry]\nType=Application\nName=Sunshine Welcome\nExec=/usr/local/bin/sunshine-welcome --autostart\nIcon=sunshineos\nX-KDE-autostart-after=panel\nOnlyShowIn=KDE;')" ] || exit 0
sed -i '/^OnlyShowIn=KDE;$/d' "$F" && echo "Sunshine Welcome now starts on every desktop (turn it off inside the window)"
