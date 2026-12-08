#!/usr/bin/env bash
# Screen auto-rotation: switch the daemon on for the account (it is opt-in; see sunshine-autorotate).
# args: id user home   (runs as root)
ID=$1; U=$2; H=$3
[ -n "$H" ] && [ -d "$H" ] || exit 0
install -d -o "$U" -g "$U" "$H/.config/autorotate" && : > "$H/.config/autorotate/enabled" && chown "$U:$U" "$H/.config/autorotate/enabled"
