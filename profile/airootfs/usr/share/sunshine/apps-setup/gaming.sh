#!/usr/bin/env bash
# Gaming setup: graphics drivers, Steam, Gamemode, MangoHud and the system tuning (sunshine-gaming install base). Needs the internet:
# waits (exit 75) until it is there, so an offline install finishes it at the first online update.
# args: id user home   (runs as root)
U=$2
curl -fsI --max-time 8 https://archlinux.org >/dev/null 2>&1 || { echo "gaming: offline, waiting for the internet"; exit 75; }
SUDO_USER=$U exec /usr/local/bin/sunshine-gaming install base
