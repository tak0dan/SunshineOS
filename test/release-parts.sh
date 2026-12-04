#!/usr/bin/env bash
# Regression check: the release naming scheme must support an ISO split into 20 parts.
set -euo pipefail
repo=$(cd "$(dirname "$0")/.." && pwd)
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

grep -Eq 'split -b .* -d -a 2 --numeric-suffixes=1 ' "$repo/tools/release-github.sh"
truncate -s 20M "$tmp/fixture.iso"
split -b 1M -d -a 2 --numeric-suffixes=1 "$tmp/fixture.iso" "$tmp/SunshineOS_1.0_Release_2026-12-04.iso.part"

python3 - "$tmp" <<'PY'
import pathlib, re, sys

root = pathlib.Path(sys.argv[1])
assets = [p.name for p in root.glob("*.iso.part*")]
parts = sorted(assets, key=lambda n: int(re.search(r"\.iso\.part(\d+)$", n).group(1)))
numbers = [int(re.search(r"\.iso\.part(\d+)$", n).group(1)) for n in parts]
assert len(parts) == 20, f"expected 20 parts, found {len(parts)}"
assert numbers == list(range(1, 21)), f"unexpected numeric part order: {numbers}"
assert parts[0].endswith(".part01") and parts[-1].endswith(".part20")
print("20-part split and numeric ordering passed")
PY
