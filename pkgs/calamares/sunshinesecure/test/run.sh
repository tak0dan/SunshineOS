#!/bin/sh
# Builds and runs the page logic test (no Calamares needed): sh run.sh  -> QT-OK
set -e
d=$(cd "$(dirname "$0")/.." && pwd); w=$(mktemp -d "${TMPDIR:-/var/tmp}/securepage.XXXXXX"); trap 'rm -rf "$w"' EXIT
moc=$(ls /usr/lib/qt6/moc /usr/lib/qt6/libexec/moc 2>/dev/null | head -1)
"$moc" "$d/SecurePage.h" -o "$w/moc.cpp"
g++ -std=c++17 -fPIC -I"$d" $(pkg-config --cflags --libs Qt6Widgets Qt6Core) -o "$w/t" "$d/test/securepage_test.cpp" "$d/SecurePage.cpp" "$w/moc.cpp"
QT_QPA_PLATFORM=offscreen "$w/t"
