#!/usr/bin/env bash
# Build AUR packages inside the builder container into ./repo (local pacman repo "sunshine").
# Usage: ./build-aur.sh [pkg ...]     with no arguments: every AUR-only package the ISO needs (tools/aur-list.sh)
#        FORCE=1 ./build-aur.sh       rebuild even if a package is already in ./repo
# Runs ONLY in Docker; nothing is installed on or modified on the host. Needs the sunshineos-builder image (see ./make-iso.sh).
set -euo pipefail
cd "$(dirname "$0")"
CACHE=${SUNSHINE_CACHE:-$PWD/cache}   # downloads are kept here between builds
mkdir -p build/pkgs-override repo aur pkgs "$CACHE/pacman" "$CACHE/aur-src"
chmod -R a+rwX "$CACHE/pacman" 2>/dev/null || true   # the container's unprivileged download user must be able to write here
if [ $# -eq 0 ]; then mapfile -t pk < <(tools/aur-list.sh); set -- "${pk[@]}"; fi
# is the package in ./repo still what its recipe builds? (file name: <name>-<ver>-<rel>-<arch>.pkg.tar.zst)
current() {
  local built recipe=pkgs/$1/PKGBUILD url head expected_rel ambiguous=0
  [ -d "build/pkgs-override/$1" ] && return 1        # a local component override is always rebuilt
  grep -qx "$1" tools/ambiguous-aur.txt 2>/dev/null && ambiguous=1  # in AUR and SAUR: build the AUR recipe
  if [ "$ambiguous" = 1 ] || [ ! -f "$recipe" ]; then recipe=aur/$1/PKGBUILD; fi
  built=$(ls repo | sed -nE "s/^$1-([^-]+-[0-9]+([.][0-9]+)?)-(any|x86_64)\.pkg\.tar\.zst$/\1/p" | sed 's/^[0-9]*://')   # without the epoch
  [ -n "$built" ] || return 1
  [ -f "$recipe" ] || return 1                       # missing source metadata means rebuild and refresh it
  if ! grep -q '^pkgver()' "$recipe"; then           # fixed version: the recipe's own
    expected_rel=0.1
    case "$1" in sunshine-*|repo-keys|spkg|uni-pkg-git|calamares|sunshine4|suspcheck|illogical-impulse-bibata-modern-classic-bin) expected_rel= ;; esac
    grep -qxF "$1" tools/native-packages.txt 2>/dev/null && expected_rel=
    grep -qxF "$(bash -c '. "$1"; echo "$pkgver-${2:-$pkgrel}"' _ "$recipe" "$expected_rel")" <<<"$built"; return
  fi
  # version computed from git: an unpinned source must be built from upstream's newest commit (unreachable: keep what is there)
  for url in $(bash -c '. "$1"; printf "%s\n" "${source[@]}"' _ "$recipe" | sed -n 's/.*git+//p' | grep -v '#'); do
    head=$(git ls-remote "$url" HEAD 2>/dev/null | cut -c1-7)
    [ -z "$head" ] || grep -qF "$head" <<<"$built" || return 1
  done
}
if [ -z "${FORCE:-}" ]; then   # skip what is already built
  todo=(); for p in "$@"; do current "$p" || todo+=("$p"); done
  set -- ${todo[@]+"${todo[@]}"}
fi
[ $# -gt 0 ] || { echo "build-aur: nothing to build"; exit 0; }
echo "build-aur: $*"
docker run --rm ${SUNSHINE_DOCKER_ARGS:-} --network host -e HOST_UID="$(id -u)" -e HOST_GID="$(id -g)" \
  -v "$CACHE/pacman:/var/cache/pacman/pkg" -v "$CACHE/aur-src:/srcdest" -v "$PWD/repo:/repo" -v "$PWD/aur:/aur" -v "$PWD/pkgs:/pkgs:ro" -v "$PWD/build/pkgs-override:/pkgs-override:ro" -v "$PWD/tools:/tools:ro" \
  "${SUNSHINE_BUILDER:-sunshineos-builder}" bash -c '
  # packages built earlier in ./repo can be dependencies of later ones (sunshine-store needs the UNI engine)
  chmod -R a+rX /repo; [ -f /repo/sunshine.db.tar.gz ] && ! grep -q "^\[sunshine\]" /etc/pacman.conf && printf "[sunshine]\\nSigLevel = Optional TrustAll\\nServer = file:///repo\\n" >> /etc/pacman.conf
  # A local repository package such as uni-pkg-git may already be signed by
  # Sunshine release key. Bootstrap only the pinned public signer before
  # resolving dependencies; pacman still verifies the package signature.
  sunshine_key_fpr=D529E172B85954614BE625CDA74372511A583EBA
  sunshine_key_pkg=(/repo/sunshine-keyring-*.pkg.tar.zst)
  if [ -f "${sunshine_key_pkg[0]}" ]; then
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
  fi
  pacman -Sy --noconfirm >/dev/null 2>&1
  id builder &>/dev/null || useradd -m builder
  echo "builder ALL=(ALL) NOPASSWD: ALL" > /etc/sudoers.d/builder
  chown -R builder /aur /repo /srcdest
  failed=()
  for p in "$@"; do
    sudo -u builder bash -c "
      set -e; umask 022; mkdir -p /tmp/makepkg-build; cd /aur; rm -rf $p
      if [ -d /pkgs-override/$p ]; then cp -r /pkgs-override/$p $p; elif [ -d /pkgs/$p ] && ! grep -qx $p /tools/ambiguous-aur.txt 2>/dev/null; then cp -r /pkgs/$p $p; else for i in 1 2 3; do rm -rf $p; git clone -q https://aur.archlinux.org/$p.git && [ -f $p/PKGBUILD ] && break; sleep 5; done; fi
      cd $p
      # Rebuilds can leave archives from an older PKGBUILD version beside the
      # new output. The loop below publishes every archive, and a lexical glob
      # can therefore replace the freshly built package with the stale one.
      # Clear only package outputs; keep downloaded source and build caches.
      rm -f -- *.pkg.tar.zst *.pkg.tar.zst.sig
      # Some local packages depend on sunshine-base, whose runtime dependency set is assembled in this same repository. Check build dependencies, but avoid installing that runtime tree while building the local package.
      flags=()
      local_nodeps=0
      [ -f .nodeps ] && local_nodeps=1
      if [ -d /pkgs/$p ] && grep -q sunshine-base PKGBUILD; then local_nodeps=1; fi
      if [ \${local_nodeps} = 1 ]; then ( . ./PKGBUILD; [ \${#makedepends[@]} -eq 0 ] || sudo pacman -S --needed --noconfirm \"\${makedepends[@]}\" ) >/dev/null; flags+=(--nodeps); fi
      # Only local Sunshine-owned recipes retain normal release versions. Every
      # third-party prepacked copy keeps its name with a lower package release.
      if { [ -d /pkgs/$p ] && ! grep -qx $p /tools/ambiguous-aur.txt 2>/dev/null; } || [ -d /pkgs-override/$p ]; then
        case $p in illogical-impulse-*|sunshine-*|repo-keys|spkg|uni-pkg-git|calamares|sunshine4|suspcheck) flags+=(--native) ;; esac
        grep -qxF "$p" /tools/native-packages.txt 2>/dev/null && flags+=(--native)
      fi
      BUILDDIR=/tmp/makepkg-build SRCDEST=/srcdest MAKEFLAGS=-j\$(nproc) bash /tools/build-prepacked.sh \"\${flags[@]}\"
      for f in *.pkg.tar.zst; do
        n=\$(echo \$f | sed -E \"s/-[^-]+-[^-]+-[^-]+[.]pkg[.]tar[.]zst//\")
        [ \$n != $p ] && [ -d /pkgs/\$n-git ] && continue   # a split recipe also builds what a local -git recipe provides: the two conflict
        ls /repo | grep -E \"^\$n-[^-]+-[0-9]+([.][0-9]+)?-(any|x86_64)[.]pkg[.]tar[.]zst\" | sed s,^,/repo/, | xargs -r rm -f   # one version per package, or the database may keep the old one
        cp -f \$f /repo/ && chmod a+r /repo/\$f   # a default ACL would leave it unreadable for pacman download user
      done" || { echo "### FAILED: $p"; failed+=("$p"); }
    # the database must follow every build: a later package installs earlier ones from here (a rebuilt file with a stale entry is a download error)
    (cd /repo && rm -f sunshine.db* sunshine.files* && repo-add -q sunshine.db.tar.gz $(ls *.pkg.tar.zst | grep -v -- "-debug-")) >/dev/null 2>&1
    pacman -Sy --noconfirm >/dev/null 2>&1 || true
  done
  cd /repo && rm -f sunshine.db* sunshine.files* && repo-add sunshine.db.tar.gz $(ls *.pkg.tar.zst | grep -v -- "-debug-")
  chown -R "$HOST_UID:$HOST_GID" /repo /aur /srcdest
  [ ${#failed[@]} -eq 0 ] || { echo "build-aur: failed: ${failed[*]}"; exit 1; }' _ "$@"
