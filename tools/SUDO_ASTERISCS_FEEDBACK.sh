#!/usr/bin/env bash
set -euo pipefail

target=/etc/sudoers.d/10-pwfeedback
tmp=$(mktemp)
trap 'rm -f "$tmp"' EXIT

printf '%s\n' 'Defaults pwfeedback' > "$tmp"
sudo visudo -cf "$tmp"

if sudo test -s "$target"; then
    echo "Refusing to overwrite non-empty $target" >&2
    exit 1
fi

sudo install -o root -g root -m 0440 "$tmp" "$target"
sudo visudo -c
echo "Enabled sudo password feedback."
