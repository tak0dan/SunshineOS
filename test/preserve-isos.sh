#!/usr/bin/env bash
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
tmp=$(mktemp -d)
cleanup() { python3 -c 'import shutil,sys; shutil.rmtree(sys.argv[1])' "$tmp"; }
trap cleanup EXIT
mkdir -p "$tmp/out"
printf 'known-good ISO bytes' > "$tmp/out/old.iso"
"$ROOT/tools/preserve-existing-isos.sh" "$tmp/out"
test ! -e "$tmp/out/old.iso"
matches=()
while IFS= read -r -d '' f; do matches+=("$f"); done < <(find "$tmp/out/archive" -type f -name old.iso -print0)
test "${#matches[@]}" = 1
test "$(cat "${matches[0]}")" = 'known-good ISO bytes'
printf 'existing ISO preservation passed\n'
