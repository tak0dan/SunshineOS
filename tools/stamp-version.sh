#!/usr/bin/env bash
# Writes the version of the VERSION file into the installer's branding, so the installer never shows an old number.
#   tools/stamp-version.sh [BRANDING.DESC]     (run by tools/sync-overlay.sh, so by every build)
set -euo pipefail
cd "$(dirname "$0")/.."
f=${1:-profile/airootfs/etc/calamares/branding/sunshine/branding.desc}
v=$(tr -d '[:space:]' < VERSION)
[[ "$v" =~ ^[0-9]+(\.[0-9]+)+$ ]] || { echo "stamp-version: VERSION is not a version: '$v'" >&2; exit 1; }
sed -i -E "s/^( *(version|shortVersion): ).*/\\1\"$v\"/; s/^( *versionedName: ).*/\\1Sunshine OS $v/; s/^( *shortVersionedName: ).*/\\1Sunshine $v/" "$f"
[ "$(grep -cE "^ *(version|shortVersion|versionedName|shortVersionedName): .*\\b${v//./\\.}\"?$" "$f")" = 4 ] || { echo "stamp-version: $f was not stamped with $v" >&2; exit 1; }
