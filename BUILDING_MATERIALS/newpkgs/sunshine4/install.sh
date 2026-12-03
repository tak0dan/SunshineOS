#!/bin/sh
# Install Sunshine4 for this user only. It copies the program; your shell is touched only by "sunshine4 apply".
set -eu
src=$(cd "$(dirname "$0")" && pwd)
app=${XDG_DATA_HOME:-$HOME/.local/share}/sunshine4/app
link=$HOME/.local/bin/sunshine4
case ${1:-} in
    --uninstall)
        if [ -x "$app/bin/sunshine4" ]; then "$app/bin/sunshine4" remove --all ${2:+--shell "$2"}; fi
        [ "$(readlink "$link" 2>/dev/null || true)" != "$app/bin/sunshine4" ] || rm -f "$link"
        rm -rf "$app"
        echo "Sunshine4 is removed." ;;
    "")
        rm -rf "$app"; mkdir -p "$app" "$(dirname "$link")"
        cp -R "$src/bin" "$src/addons" "$src/LICENSE" "$app/"
        if [ -e "$link" ] && [ ! -L "$link" ]; then echo "$link exists and is not ours; left alone" >&2; exit 1; fi
        ln -sfn "$app/bin/sunshine4" "$link"
        echo "Installed. Next: sunshine4 check && sunshine4 apply desktop && sunshine4 apply taskbar" ;;
    *) echo "usage: install.sh [--uninstall [SHELL-DIR]]" >&2; exit 2 ;;
esac
