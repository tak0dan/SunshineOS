#!/usr/bin/env bash
set -euo pipefail
repo=$(cd "$(dirname "$0")/.." && pwd)
script=$repo/build-aur.sh
tmp=$(mktemp)
trap 'rm -f "$tmp"' EXIT
python3 - "$script" "$tmp" <<'PY'
import pathlib, sys
source, target = map(pathlib.Path, sys.argv[1:])
lines = source.read_text().splitlines()
start = next(i for i, line in enumerate(lines) if "sunshineos-builder bash -c '" in line)
end = next(i for i in range(start + 1, len(lines)) if "' _ \"$@\"" in lines[i])
body = lines[start + 1:end]
body[-1] = body[-1].split("' _ \"$@\"", 1)[0]
target.write_text("\n".join(body) + "\n")
PY
bash -n "$tmp"
grep -Fq 'LTOFLAGS=\"-flto=1\"' "$tmp"
echo 'AUR wrapper parses and uses one GCC LTO worker'
if ! grep -Fq 'SUNSHINE_BUILD_JOBS="${SUNSHINE_BUILD_JOBS:-1}"' "$repo/build.sh"; then
  echo 'host build does not pass its single-job default into the ISO container' >&2
  exit 1
fi
if ! grep -Fq 'BUILD_JOBS=${SUNSHINE_BUILD_JOBS:-1}' "$script"; then
  echo 'AUR build default is not serialized' >&2
  exit 1
fi
if ! grep -Fq "\x27-mem\x27 \x271G\x27" "$repo/build.sh"; then
  echo 'release Zstandard build must keep the 1 GiB memory cap' >&2
  exit 1
fi
echo 'host-to-container AUR cap and release SquashFS memory budget are enforced'
