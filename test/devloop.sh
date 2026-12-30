#!/usr/bin/env bash
# Test the CURRENT tree in the live ISO without rebuilding it (docs/DEVLOOP.md).
#   test/devloop.sh tree TREE [PKG.pkg.tar.zst...]   (re)make the shared writable layer: the packages given (unpacked, newer than the ISO's), then profile/airootfs/usr, overlay/system, overlay/skel
#   test/devloop.sh sync TREE            push TREE into the running VM (SUNSHINE_QVM selects it); no reboot needed
#   test/devloop.sh matrix ISO CASES [run_install_matrix.py options]   the install matrix on ISO + TREE ($QVM_COW_TREE)
# Anything else dropped into TREE (a flavor JSON, a script) lands in the guest at the same path.
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
case "${1:-}" in
  tree)
    T=${2:?tree dir}; mkdir -p "$T"; shift 2
    for p in "$@"; do bsdtar -xf "$p" -C "$T" --exclude='.*'; done
    mkdir -p "$T/usr"; cp -a "$ROOT/profile/airootfs/usr/." "$T/usr/"   # not its etc: the ISO build rewrites pacman.conf, passwd... after copying
    cp -a "$ROOT/overlay/system/." "$T/"
    # the installer's own tools live in the sunshine-starmap package, not in the profile: take the same three paths its PKGBUILD installs
    S=$ROOT/pkgs/sunshine-starmap
    install -Dm755 "$S/bin/sunshine-flavor" "$T/usr/bin/sunshine-flavor"
    install -dm755 "$T/usr/share/sunshine"; rm -rf "$T/usr/share/sunshine/flavors"; cp -a "$S/flavors" "$T/usr/share/sunshine/flavors"
    install -Dm644 "$S/install-methods.json" "$T/usr/share/sunshine/install-methods.json"
    mkdir -p "$T/etc/skel"; cp -a "$ROOT/overlay/skel/." "$T/etc/skel/"
    chmod -R u+rwX,go+rX,go-w "$T"   # a default ACL on the work folder leaves 640 files, which the guest's users cannot read
    ;;
  sync) tar -C "${2:?tree dir}" -cf - . | python3 "$ROOT/test/qvm.py" ssh 'tar -C / -xf - --no-same-owner --no-overwrite-dir' ;;
  matrix) shift; QVM_COW_TREE=${QVM_COW_TREE:?set QVM_COW_TREE to the tree} exec python3 -u "$ROOT/test/run_install_matrix.py" "$@" ;;
  *) sed -n 2,7p "$0"; exit 2 ;;
esac
