#!/usr/bin/env bash
# Build tagged upstream releases and exercise the stable CLI adapter boundary.
set -euo pipefail

root=$(cd "$(dirname "$0")" && pwd)
wrapper=$root/sunshine-fastfetch
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
mkdir -p "$tmp/aliases"
printf 'SUNSHINE_COMPATIBILITY_SENTINEL\n' > "$tmp/aliases/sol.txt"

for version in 2.15.0 2.30.0 2.45.0 2.50.0 2.60.0 2.72.0; do
    archive="$tmp/fastfetch-$version.tar.gz"
    source="$tmp/fastfetch-$version"
    build="$tmp/build-$version"
    curl --fail --location --silent --show-error \
        "https://github.com/fastfetch-cli/fastfetch/archive/refs/tags/$version.tar.gz" \
        --output "$archive"
    mkdir "$source"
    tar -xzf "$archive" --strip-components=1 -C "$source"
    cmake -S "$source" -B "$build" \
        -DCMAKE_BUILD_TYPE=Release \
        -DBUILD_TESTS=OFF \
        -DENABLE_SYSTEM_YYJSON=ON \
        -DENABLE_SQLITE3=OFF \
        -DENABLE_IMAGEMAGICK6=OFF \
        -DPACKAGES_DISABLE_APK=ON \
        -DPACKAGES_DISABLE_DPKG=ON \
        -DPACKAGES_DISABLE_EMERGE=ON \
        -DPACKAGES_DISABLE_EOPKG=ON \
        -DPACKAGES_DISABLE_GUIX=ON \
        -DPACKAGES_DISABLE_LINGLONG=ON \
        -DPACKAGES_DISABLE_LPKG=ON \
        -DPACKAGES_DISABLE_LPKGBUILD=ON \
        -DPACKAGES_DISABLE_OPKG=ON \
        -DPACKAGES_DISABLE_PACSTALL=ON \
        -DPACKAGES_DISABLE_PALUDIS=ON \
        -DPACKAGES_DISABLE_PKG=ON \
        -DPACKAGES_DISABLE_PKGTOOL=ON \
        -DPACKAGES_DISABLE_RPM=ON \
        -DPACKAGES_DISABLE_SORCERY=ON \
        -DPACKAGES_DISABLE_XBPS=ON \
        -Wno-dev >/dev/null
    cmake --build "$build" --parallel "${JOBS:-2}" >/dev/null
    output=$(FASTFETCH_LOGO_ALIAS_DIR="$tmp/aliases" SUNSHINE_FASTFETCH_REAL="$build/fastfetch" \
        "$wrapper" --logo SoL --structure Title --pipe)
    [[ $output == *SUNSHINE_COMPATIBILITY_SENTINEL* ]] || {
        printf 'FAIL Fastfetch %s: Sun alias did not resolve\n' "$version" >&2
        exit 1
    }
    output=$(FASTFETCH_LOGO_ALIAS_DIR="$tmp/aliases" SUNSHINE_FASTFETCH_REAL="$build/fastfetch" \
        "$wrapper" --logo-type builtin --logo Sol --structure Title --pipe)
    [[ $output != *SUNSHINE_COMPATIBILITY_SENTINEL* ]] || {
        printf 'FAIL Fastfetch %s: explicit builtin mode was overridden\n' "$version" >&2
        exit 1
    }
    printf 'PASS Fastfetch %s CLI adapter\n' "$version"
done
