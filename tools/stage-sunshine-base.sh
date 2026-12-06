#!/usr/bin/env bash
# Stage the newest locally built sunshine-base for offline installer registration.
# The current profile does not install a standalone sunshine-update package. This
# helper replaces only base artifacts and preserves unrelated staged packages.
set -euo pipefail

if [ "$#" -ne 2 ]; then
  echo "usage: $0 PACKAGE_DIR DEST_DIR" >&2
  exit 2
fi

package_dir=$1
dest_dir=$2
shopt -s nullglob
packages=("$package_dir"/sunshine-base-*.pkg.tar.zst)
if [ "${#packages[@]}" -eq 0 ]; then
  echo "no sunshine-base package found in $package_dir" >&2
  exit 1
fi
mapfile -t packages < <(printf '%s\n' "${packages[@]}" | sort -V)
newest=${packages[-1]}

mkdir -p "$dest_dir"
rm -f "$dest_dir"/sunshine-base-*.pkg.tar.zst "$dest_dir"/sunshine-base-*.pkg.tar.zst.sig
cp "$newest" "$dest_dir/"
if [ -f "$newest.sig" ]; then cp "$newest.sig" "$dest_dir/"; fi
