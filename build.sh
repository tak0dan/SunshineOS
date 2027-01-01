#!/usr/bin/env bash
# Build the Sunshine OS ISO inside a container; host is not modified.
#   ./build.sh          release build (xz compression, slow) -> out/
#   PROFILES=standard,compact,performance,alpha ./build.sh   all four release images from ONE pacstrap -> out/profiles/ (tools/mkiso-profiles.sh)
#   FAST=1 ./build.sh   test build (light compression, much faster, larger) -> out/fast/ ; check it with test/smoke.sh
#
# Two things keep the result independent of the host it is built on:
#  - the profile is copied inside the container and its file modes are normalised (dirs 755, files 644/755 by owner exec bit).
#    Without this a restrictive host umask or default ACL (770/660 checkouts) ends up in the image: services such as dbus-broker
#    then cannot read or run their own files and the live system does not boot properly.
#  - the work directory is a Docker volume, not a host directory, so host ACLs cannot strip the permissions of the files that
#    pacman installs into the image.
set -euo pipefail
cd "$(dirname "$0")"
CACHE=${SUNSHINE_CACHE:-$PWD/cache}   # packages and downloads are kept here between builds
mkdir -p "$CACHE/pacman" out repo
chmod -R a+rwX "$CACHE/pacman" 2>/dev/null || true
# The AUR build may leave newly built packages beside an older database (for example after a package is added manually).
# Rebuild the local database before pacstrap so the ISO always installs the package archives currently in repo/.
if compgen -G 'repo/*.pkg.tar.zst' >/dev/null; then
  docker run --rm -e HOST_UID="$(id -u)" -e HOST_GID="$(id -g)" -v "$PWD/repo:/repo" sunshineos-builder bash -c \
    'cd /repo && rm -f sunshine.db* sunshine.files* && repo-add -q sunshine.db.tar.gz $(ls *.pkg.tar.zst | grep -v -- "-debug-") && chown "$HOST_UID:$HOST_GID" sunshine.db.tar.gz sunshine.db'
fi
# The preinstalled (one-time) packages: everything the build made itself. sunshine-sources moves each to its real source after installing.
python3 tools/gen-preinstalled.py repo profile/airootfs/usr/share/sunshine/preinstalled.toml
# Keep direct build.sh invocations as complete as make-iso.sh: Calamares' native Apps page needs its generated catalogue.
cp "$(tools/apply-components.sh path app-catalogue)" profile/airootfs/usr/share/sunshine/catalogue.toml
install -Dm644 catalogue/apps.toml profile/airootfs/usr/share/sunshine/catalogue.toml
python3 tools/catalogue.py app-data profile/airootfs/usr/share/sunshine/apps.json

# Tools version of this image: sunshine-toolsync never replaces them with an older published release on the first update.
mkdir -p profile/airootfs/var/lib/sunshine
printf '%s.%s\n' "$(date +%Y.%m.%d)" "$(git rev-list --count HEAD 2>/dev/null || echo 0)" > profile/airootfs/var/lib/sunshine/tools-version

docker run --rm --network host --privileged -e HOST_UID="$(id -u)" -e HOST_GID="$(id -g)" -e FAST="${FAST:-}" -e EXPORT_ROOTFS="${EXPORT_ROOTFS:-}" -e ZSTD_LEVEL="${ZSTD_LEVEL:-}" -e PROFILES="${PROFILES:-}" -e REUSE_WORK="${REUSE_WORK:-}" -e KEEP_WORK="${KEEP_WORK:-}" -e ISO_VERSION="${ISO_VERSION:-}" -e ISO_STAMP="${ISO_STAMP:-}" -e PARALLEL="${PARALLEL:-2}" -e SQ_PROCS="${SQ_PROCS:-6}" -e KEEP_WORK="${KEEP_WORK:-}" -e SUNSHINE_EDITION="${SUNSHINE_EDITION:-Sol}" \
  -v "$PWD/profile:/profile-src:ro" -v "$PWD/repo:/repo:ro" -v "$PWD/out:/out" -v "${SUNSHINE_WORK_VOLUME:-sunshineos-work}":/work \
  -v "$CACHE/pacman:/var/cache/pacman/pkg" -v "$PWD/tools:/tools:ro" -v "$PWD/overlay/sirius:/sirius:ro" -v "$PWD/temple:/temple-src:ro" \
  sunshineos-builder bash -c '
    set -u
    umask 022
    for i in 1 2 3; do pacman -Syu --noconfirm --needed grub >/tmp/grub-install.log 2>&1 && break; echo "builder update failed (try $i/3)"; sleep 5; done
    command -v grub-install >/dev/null || { cat /tmp/grub-install.log; echo "ERROR: the builder could not be fully synchronized with Arch"; exit 1; }
    rm -rf /profile && cp -r /profile-src /profile && chown -R root:root /profile && chmod -R go=u /profile && chmod -R go-w /profile
    # Chaotic-AUR is a repository of the image (profile/pacman.conf): its keyring and mirror list come from ./repo (tools/fetch-chaotic.sh)
    pacman -U --noconfirm --needed /repo/chaotic-keyring-*.pkg.tar.zst /repo/chaotic-mirrorlist-*.pkg.tar.zst >/tmp/chaotic-install.log 2>&1 \
      && pacman-key --populate chaotic >>/tmp/chaotic-install.log 2>&1 || { cat /tmp/chaotic-install.log; echo "ERROR: Chaotic-AUR keyring could not be installed in the builder"; exit 1; }
    # Bootstrap the project package signer from the published keyring package.
    # This package is signed by the key it installs, so validate the embedded
    # key against the full, release-pinned fingerprint before pacman sees any
    # Sunshine package signatures. Pacman then verifies the keyring package
    # itself and every later package normally.
    sunshine_key_fpr=D529E172B85954614BE625CDA74372511A583EBA
    sunshine_key_pkg=(/repo/sunshine-keyring-*.pkg.tar.zst)
    [ -f "${sunshine_key_pkg[0]}" ] || { echo "ERROR: the signed Sunshine keyring package is missing"; exit 1; }
    sunshine_key_tmp=$(mktemp -d)
    if ! bsdtar -xOf "${sunshine_key_pkg[0]}" usr/share/pacman/keyrings/sunshine-2026.gpg >"$sunshine_key_tmp/sunshine-2026.gpg" \
      || ! gpg --batch --show-keys --with-colons "$sunshine_key_tmp/sunshine-2026.gpg" | grep -Fqx "fpr:::::::::$sunshine_key_fpr:"; then
      rm -rf "$sunshine_key_tmp"
      echo "ERROR: the Sunshine keyring does not contain its pinned signer"; exit 1
    fi
    pacman-key --add "$sunshine_key_tmp/sunshine-2026.gpg" >/dev/null \
      && pacman-key --lsign-key "$sunshine_key_fpr" >/dev/null \
      || { rm -rf "$sunshine_key_tmp"; echo "ERROR: the pinned Sunshine package signer could not be trusted"; exit 1; }
    rm -rf "$sunshine_key_tmp"
    # a hook that aborts on failure cannot be in an empty root: there is no bash yet. Installed systems get it from sunshine-base.
    rm -f /profile/airootfs/usr/share/libalpm/hooks/60-sunshine-bootguard.hook
    # This pre-transaction hook needs /usr/bin/env and bash, which are not
    # installed in the empty pacstrap target yet. /usr is writable during the
    # initial install; sunshine-base installs the hook for later transactions.
    rm -f /profile/airootfs/usr/share/libalpm/hooks/00-sunshine-readonly-open.hook
    # This maintenance hook is provided by sunshine-base and must not run while
    # mkarchiso is populating its temporary root. The installed package restores
    # it for real systems, where the helper and disk are available.
    rm -f /profile/airootfs/usr/share/libalpm/hooks/99-sunshine-dual-grub.hook
    # Temple: the live installer builds its disk image from these sources (sunshine-temple-install)
    mkdir -p /profile/airootfs/usr/share/sunshine/temple/temple && cp -a /temple-src/. /profile/airootfs/usr/share/sunshine/temple/temple/ \
      && find /profile/airootfs/usr/share/sunshine/temple -name __pycache__ -prune -exec rm -rf {} +
    bash /tools/prefetch.sh || { echo "ERROR: profile package prefetch failed; refusing to build an incomplete ISO"; exit 1; }
    # Nix is included in the live environment because the Eirwen Calamares path
    # uses it to install NixOS over the temporary Arch target.
    if [ "${SUNSHINE_EDITION,,}" = sirius ]; then
      cp -a /sirius/. /profile/airootfs/
      sed -i -E "s/(ersion: *)\"[0-9.]+\"/\1\"0.3\"/I; s/Sunshine OS [0-9.]+/Sunshine OS Sirius 0.3/; s/Sunshine [0-9.]+/Sunshine Sirius 0.3/" /profile/airootfs/etc/calamares/branding/sunshine/branding.desc
      echo "edition: Sirius (declarative: Nix and sunshine-declare included)"
    fi
    # One owner per file: whatever a package of the image ships is installed by that package only (archiso lays this airootfs down first,
    # pacstrap then refuses every file that already exists). The checkout is untouched; this is the build copy.
    own=$(bash /tools/profile-package-files.sh /profile) && [ -n "$own" ] \
      || { echo "ERROR: could not list the Sunshine packages of the image; refusing to build an ISO that fails in pacstrap"; exit 1; }
    bash /tools/prune-airootfs.sh /profile/airootfs $own && bash /tools/prune-airootfs.sh --check /profile/airootfs $own \
      || { echo "ERROR: the profile still holds files that packages of the image ship; refusing to build an ISO that fails in pacstrap"; exit 1; }
    [ -n "${REUSE_WORK:-}" ] || rm -rf /work/* /work/.[!.]*   # REUSE_WORK=1: the pacstrap tree of an earlier KEEP_WORK=1 run stays (tools/mkiso-profiles.sh)
    out=/out
    if [ -n "$FAST" ]; then   # test build: light compression (minutes, not an hour), bigger image, written to out/fast/
      sed -i "s|^airootfs_image_tool_options=.*|airootfs_image_tool_options=(\x27-comp\x27 \x27zstd\x27 \x27-Xcompression-level\x27 \x271\x27 \x27-b\x27 \x271M\x27 \x27-processors\x27 \x276\x27)|" /profile/profiledef.sh
      out=/out/fast; mkdir -p $out; rm -f $out/*.iso
    fi
    if [ -z "$FAST" ] && [ -n "${ZSTD_LEVEL:-}" ]; then   # middle road: zstd at this level (15 is close to xz in size and several times faster)
      sed -i "s|^airootfs_image_tool_options=.*|airootfs_image_tool_options=(\x27-comp\x27 \x27zstd\x27 \x27-Xcompression-level\x27 \x27${ZSTD_LEVEL}\x27 \x27-b\x27 \x271M\x27 \x27-processors\x27 \x276\x27)|" /profile/profiledef.sh
    fi
    if [ -n "${PROFILES:-}" ]; then   # one pacstrap, then squashfs + ISO per compression profile (tools/mkiso-profiles.sh)
      bash /tools/mkiso-profiles.sh; rc=$?
    else
      mkarchiso -v -w /work -o $out /profile; rc=$?
    fi
    if [ -n "${EXPORT_ROOTFS:-}" ] && [ "$rc" = 0 ]; then
      rm -rf /out/rootfs && mkdir -p /out/rootfs
      tar -C /work/x86_64/airootfs --numeric-owner --xattrs --acls -cf - . | tar -C /out/rootfs --numeric-owner --xattrs --acls -xpf -
      [ "${PIPESTATUS[0]}" = 0 ] && [ "${PIPESTATUS[1]}" = 0 ] || rc=1
      echo "rootfs exported to out/rootfs"
    fi
    chown -R "$HOST_UID:$HOST_GID" /out
    exit $rc'
