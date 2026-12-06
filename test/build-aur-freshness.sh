#!/usr/bin/env bash
# Verify a cached AUR archive is compared with the current AUR RPC version.
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
eval "$(sed -n '/^source_fingerprint() {/,/^}/p; /^current() {/,/^}/p' "$ROOT/build-aur.sh")"
SUNSHINE_BUILD_ROOT=$ROOT
W=$(mktemp -d)
trap 'rm -rf "$W"' EXIT
mkdir -p "$W/repo" "$W/pkgs"
touch "$W/repo/sunshine-store-0.12.3-1-any.pkg.tar.zst"
cd "$W"

printf 'sunshine-store\t0.13.0-1\n' > "$W/aur-versions.tsv"
AUR_VERSIONS_TMP=$W/aur-versions.tsv
if current sunshine-store; then
  echo "FAIL: cached 0.12.3 package accepted over newer AUR 0.13.0"
  exit 1
fi

printf 'sunshine-store\t0.12.3-1\n' > "$W/aur-versions.tsv"
current sunshine-store || { echo "FAIL: matching AUR version marked stale"; exit 1; }

printf 'sunshine-store\t0.11.9-1\n' > "$W/aur-versions.tsv"
current sunshine-store || { echo "FAIL: newer cached package should not be downgraded"; exit 1; }

mkdir -p "$W/bin"
cat > "$W/bin/curl" <<'SH'
#!/usr/bin/env bash
cat "$AUR_FIXTURE"
SH
chmod +x "$W/bin/curl"
cat > "$W/aur-info.json" <<'JSON'
{"version":5,"type":"multiinfo","resultcount":2,"results":[{"Name":"sunshine-store","Version":"0.12.3-1"},{"Name":"uni-pkg-git","Version":"0.8.2-1"}]}
JSON
versions=$(AUR_FIXTURE="$W/aur-info.json" PATH="$W/bin:$PATH" "$ROOT/tools/aur-package-versions.sh" sunshine-store uni-pkg-git)
[ "$versions" = $'sunshine-store\t0.12.3-1\nuni-pkg-git\t0.8.2-1' ] || { echo "FAIL: AUR multi-info versions were parsed incorrectly: $versions"; exit 1; }
printf '{"version":5,"type":"multiinfo","resultcount":0,"results":[]}' > "$W/aur-empty.json"
if AUR_FIXTURE="$W/aur-empty.json" PATH="$W/bin:$PATH" "$ROOT/tools/aur-package-versions.sh" sunshine-store >/dev/null 2>&1; then
  echo "FAIL: missing AUR metadata was accepted"
  exit 1
fi

# A local PKGBUILD can keep the same pkgver/pkgrel while its bundled source changes.
# The cache must therefore require a source fingerprint from a successful build.
mkdir -p "$W/pkgs/calamares/sunshineswap"
cat > "$W/pkgs/calamares/PKGBUILD" <<'PKG'
pkgname=calamares
pkgver=3.4.2
pkgrel=10
PKG
printf 'old installer text\n' > "$W/pkgs/calamares/sunshineswap/SwapPage.cpp"
touch "$W/repo/calamares-3.4.2-10-x86_64.pkg.tar.zst"
if current calamares; then
  echo "FAIL: cached local package without a source stamp was accepted"
  exit 1
fi
source_fingerprint calamares > "$W/repo/.calamares.source.sha256"
current calamares || { echo "FAIL: matching local source fingerprint marked stale"; exit 1; }
printf 'new installer text\n' > "$W/pkgs/calamares/sunshineswap/SwapPage.cpp"
if current calamares; then
  echo "FAIL: changed local source with unchanged pkgver/pkgrel was accepted"
  exit 1
fi

echo "AUR freshness comparison passed"
