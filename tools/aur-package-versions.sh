#!/usr/bin/env bash
# Print exact AUR RPC versions as tab-separated package/version pairs.
set -euo pipefail
url=${SUNSHINE_AUR_RPC_URL:-https://aur.archlinux.org/rpc/v5/info}
while [ "$#" -gt 0 ]; do
  batch=("${@:1:40}")
  set -- "${@:41}"
  args=()
  for package in "${batch[@]}"; do args+=(--data-urlencode "arg[]=$package"); done
  response=$(curl -fsS --max-time 20 --get "${args[@]}" "$url")
  printf '%s' "$response" | python3 -c '
import json, sys
requested = sys.argv[1:]
try:
    data = json.load(sys.stdin)
    if data.get("type") not in ("multiinfo", "search"):
        raise ValueError("unexpected AUR RPC response type")
    found = {item.get("Name"): item.get("Version") for item in data.get("results", [])}
    missing = [name for name in requested if not found.get(name)]
    if missing:
        raise ValueError("AUR returned no version for: " + ", ".join(missing))
    for name in requested:
        print(name + "\t" + found[name])
except (ValueError, TypeError, json.JSONDecodeError) as error:
    print("aur-package-versions: " + str(error), file=sys.stderr)
    sys.exit(1)
' "${batch[@]}"
done
