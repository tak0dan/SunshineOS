#!/usr/bin/env bash
# Chaotic-AUR's keyring and mirror list are not in Arch or the AUR. Refresh
# these small bootstrap packages after build-aur.sh, which can otherwise leave
# an obsolete AUR copy in ./repo. Verify each CDN artifact with Chaotic's
# pinned primary key before making it available to the ISO builder.
set -euo pipefail
cd "$(dirname "$0")/.."; mkdir -p repo
primary_fingerprint=EF925EA60F33D0CB85C44AD13056513887B78AEB
keyring_archive=$(find repo -maxdepth 1 -type f -name 'chaotic-keyring-*.pkg.tar.zst' -print -quit)
[ -n "$keyring_archive" ] || { echo "fetch-chaotic: no existing Chaotic keyring to authenticate the refresh" >&2; exit 1; }
tmpdir=$(mktemp -d)
trap 'rm -rf "$tmpdir"' EXIT
bsdtar -xOf "$keyring_archive" usr/share/pacman/keyrings/chaotic.gpg >"$tmpdir/chaotic.gpg"
gpg --batch --show-keys --with-colons "$tmpdir/chaotic.gpg" \
  | awk -F: -v fpr="$primary_fingerprint" '$1 == "fpr" && $10 == fpr { found=1 } END { exit !found }' \
  || { echo "fetch-chaotic: pinned Chaotic primary key is missing" >&2; exit 1; }
mkdir -m 700 "$tmpdir/gnupg"
gpg --batch --homedir "$tmpdir/gnupg" --import "$tmpdir/chaotic.gpg" >/dev/null 2>&1
verify_signature() {
  local sig=$1 pkg=$2 expected=$3 status
  status=$(gpg --batch --homedir "$tmpdir/gnupg" --status-fd 1 --verify "$sig" "$pkg" 2>/dev/null) \
    || return 1
  printf '%s\n' "$status" | awk -v fpr="$expected" '$2 == "VALIDSIG" && ($3 == fpr || $NF == fpr) { valid=1 } END { exit !valid }'
}
fetch_package() {
  local p=$1 signer=$2 pkg sig ver
  pkg="$tmpdir/$p.pkg.tar.zst"
  sig="$pkg.sig"
  curl -fsSL --retry 3 -o "$pkg" "https://cdn-mirror.chaotic.cx/chaotic-aur/$p.pkg.tar.zst"
  curl -fsSL --retry 3 -o "$sig" "https://cdn-mirror.chaotic.cx/chaotic-aur/$p.pkg.tar.zst.sig"
  verify_signature "$sig" "$pkg" "$signer" \
    || { echo "fetch-chaotic: invalid upstream signature for $p" >&2; return 1; }
  ver=$(bsdtar -xOf "$pkg" .PKGINFO | sed -n 's/^pkgver = //p' | head -n 1)
  [[ "$ver" =~ ^[0-9A-Za-z:.+_-]+$ ]] || { echo "fetch-chaotic: invalid package version for $p" >&2; return 1; }
  find repo -maxdepth 1 -type f \( -name "$p-*.pkg.tar.zst" -o -name "$p-*.pkg.tar.zst.sig" \) -delete
  cp "$pkg" "repo/$p-$ver-any.pkg.tar.zst"
  chmod 644 "repo/$p-$ver-any.pkg.tar.zst"
  echo "fetched and verified $p $ver"
}
fetch_package chaotic-keyring "$primary_fingerprint"
bsdtar -xOf "$tmpdir/chaotic-keyring.pkg.tar.zst" usr/share/pacman/keyrings/chaotic.gpg >"$tmpdir/current-chaotic.gpg"
gpg --batch --show-keys --with-colons "$tmpdir/current-chaotic.gpg" \
  | awk -F: -v fpr="$primary_fingerprint" '$1 == "fpr" && $10 == fpr { found=1 } END { exit !found }' \
  || { echo "fetch-chaotic: refreshed keyring lost the pinned Chaotic primary key" >&2; exit 1; }
gpg --batch --homedir "$tmpdir/gnupg" --import "$tmpdir/current-chaotic.gpg" >/dev/null 2>&1
fetch_package chaotic-mirrorlist "$primary_fingerprint"
cd repo && rm -f sunshine.db* sunshine.files* && repo-add -q sunshine.db.tar.gz $(ls ./*.pkg.tar.zst | grep -v -- "-debug-")
