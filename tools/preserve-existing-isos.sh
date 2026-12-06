#!/usr/bin/env bash
# Move existing top-level ISO outputs aside so a failed build cannot erase the last candidate.
set -euo pipefail
out=${1:?usage: preserve-existing-isos.sh OUTPUT_DIR}
shopt -s nullglob
images=("$out"/*.iso)
((${#images[@]})) || exit 0
archive="$out/archive"
mkdir -p "$archive"
dest=$(mktemp -d "$archive/$(date -u +%Y%m%dT%H%M%SZ).XXXXXX")
for image in "${images[@]}"; do
  mv -- "$image" "$dest/"
done
printf 'Preserved previous ISO(s) in %s\n' "$dest"
