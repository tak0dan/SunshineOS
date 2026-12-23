#!/usr/bin/env bash
# Copy the Eirwen installer pieces from this checkout into the running live system at the paths the ISO uses.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd); repo=$(cd "$here/../.." && pwd)
e2e=${E2E:-$here/e2e.py}
stage=$(mktemp -d /var/tmp/eirwen-e2e-stage.XXXXXX); trap 'rm -rf "$stage"' EXIT
mkdir -p "$stage/usr/share/sunshine/nixos" "$stage/usr/local/bin" "$stage/usr/local/lib/sunshine" "$stage/root"
cp -a "$repo/nixos/eirwen" "$stage/usr/share/sunshine/nixos/eirwen"
cp -a "$repo"/profile/airootfs/usr/local/bin/sunshine-{eirwen-install,eirwen-preflight,fetch-eirwen-assets,nix-preflight} "$stage/usr/local/bin/"
cp -a "$repo/profile/airootfs/usr/local/lib/sunshine/eirwen-nix-channel.sh" "$repo/overlay/system/usr/local/lib/sunshine/eirwen_target.py" "$stage/usr/local/lib/sunshine/"
python3 -I "$repo/tools/catalogue.py" app-data "$stage/usr/share/sunshine/apps.json"
cp "$here/stage-target.sh" "$stage/root/"
tar -C "$stage" -c . | "$e2e" ssh 'tar -C / -x --no-same-owner'
