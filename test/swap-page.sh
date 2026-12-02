#!/usr/bin/env bash
# Builds the swap page of the installer against the system's Qt 6 and runs its checks offscreen.  test/swap-page.sh [screenshot-dir]
set -euo pipefail
cd "$(dirname "$0")/.."
pkg-config --exists Qt6Widgets || { echo "skipped (Qt 6 development files missing)"; exit 0; }
t=$(mktemp -d); trap 'rm -rf "$t"' EXIT
src=pkgs/calamares/sunshineswap
"$(pkg-config --variable=libexecdir Qt6Core)/moc" $src/SwapPage.h -o "$t/moc_SwapPage.cpp"
g++ -std=c++17 -fPIC -I$src $(pkg-config --cflags Qt6Widgets) test/swap_page_test.cpp $src/SwapPage.cpp "$t/moc_SwapPage.cpp" -o "$t/test" $(pkg-config --libs Qt6Widgets)
QT_QPA_PLATFORM=offscreen "$t/test" "$@"
