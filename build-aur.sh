#!/usr/bin/env bash
# Build AUR packages inside the builder container into ./repo (local pacman repo "sunshine").
# Usage: ./build-aur.sh [pkg ...]     with no arguments: every AUR-only package the ISO needs (tools/aur-list.sh)
#        FORCE=1 ./build-aur.sh       rebuild even if a package is already in ./repo
# Runs ONLY in Docker; nothing is installed on or modified on the host. Needs the sunshineos-builder image (see ./make-iso.sh).
set -euo pipefail
cd "$(dirname "$0")"
SUNSHINE_BUILD_ROOT=$PWD
CACHE=${SUNSHINE_CACHE:-$PWD/cache}   # downloads are kept here between builds
BUILD_JOBS=${SUNSHINE_BUILD_JOBS:-1}   # limit compiler CPU and memory use on shared workstations
mkdir -p repo aur pkgs "$CACHE/pacman" "$CACHE/aur-src"
chmod -R a+rwX "$CACHE/pacman" 2>/dev/null || true   # the container's unprivileged download user must be able to write here
# sunshine-handoff is maintained in BUILDING_MATERIALS; stage that canonical source for its local PKGBUILD.
if [ -d BUILDING_MATERIALS/newpkgs/sunshine-handoff ]; then
  rm -rf pkgs/sunshine-handoff/source
  mkdir -p pkgs/sunshine-handoff/source
  cp -a BUILDING_MATERIALS/newpkgs/sunshine-handoff/. pkgs/sunshine-handoff/source/
fi
# Sunshine4 is maintained as source under BUILDING_MATERIALS; stage the same
# canonical tree for its local Arch package recipe.
if [ -d BUILDING_MATERIALS/newpkgs/sunshine4 ]; then
  rm -rf pkgs/sunshine4/source
  mkdir -p pkgs/sunshine4/source
  cp -a BUILDING_MATERIALS/newpkgs/sunshine4/. pkgs/sunshine4/source/
fi
if [ -d BUILDING_MATERIALS/newpkgs/sunshine-plasma-theme ]; then
  tools/stage-sunshine-plasma-theme.sh "$PWD" "$PWD/pkgs/sunshine-plasma-theme"
fi
if [ $# -eq 0 ]; then mapfile -t pk < <(tools/aur-list.sh); set -- "${pk[@]}"; fi
AUR_VERSIONS_TMP=$(mktemp)
trap 'rm -f "$AUR_VERSIONS_TMP"' EXIT
if [ -z "${FORCE:-}" ]; then
  metadata_pkgs=()
  for p in "$@"; do
    [ -f "pkgs/$p/PKGBUILD" ] && continue
    compgen -G "repo/$p-*.pkg.tar.zst" >/dev/null || continue
    metadata_pkgs+=("$p")
  done
  if [ ${#metadata_pkgs[@]} -gt 0 ]; then
    tools/aur-package-versions.sh "${metadata_pkgs[@]}" > "$AUR_VERSIONS_TMP" || {
      echo "build-aur: cannot verify cached AUR package versions; refusing to reuse potentially stale archives" >&2
      exit 1
    }
  fi
fi
# is the package in ./repo still what its recipe builds? (file name: <name>-<ver>-<rel>-<arch>.pkg.tar.zst)
source_fingerprint() {
  local package=$1 path
  (
    cd "pkgs/$package" || exit 1
    while IFS= read -r -d '' path; do
      printf '%s\t' "$path"
      stat -c '%a' -- "$path"
      if [ -L "$path" ]; then
        readlink -- "$path"
      else
        sha256sum -- "$path" | cut -d' ' -f1
      fi
    done < <(find . \( -type f -o -type l \) -print0 | sort -z)
  ) | sha256sum | cut -d' ' -f1
}
current() {
  local built recipe=pkgs/$1/PKGBUILD url head
  built=$("$SUNSHINE_BUILD_ROOT/tools/current-repo-version.sh" "$1" repo) || return 1
  if [ ! -f "$recipe" ]; then
    local remote
    remote=$(awk -F '\t' -v name="$1" '$1 == name { print $2; exit }' "$AUR_VERSIONS_TMP")
    [ -n "$remote" ] || return 1
    [ "$(vercmp "$remote" "$built")" -le 0 ]
    return
  fi
  if ! grep -q '^pkgver()' "$recipe"; then           # fixed version: the recipe's own
    grep -qxF "$(bash -c '. "$1"; echo "$pkgver-$pkgrel"' _ "$recipe")" <<<"$built" || return 1
  else
    # version computed from git: an unpinned source must match upstream's newest commit when reachable; offline, keep the cache.
    for url in $(bash -c '. "$1"; printf "%s\n" "${source[@]}"' _ "$recipe" | sed -n 's/.*git+//p' | grep -v '#'); do
      head=$(git ls-remote "$url" HEAD 2>/dev/null | cut -c1-7)
      [ -z "$head" ] || grep -qF "$head" <<<"$built" || return 1
    done
  fi
  # A local recipe version alone misses edits to bundled files such as Calamares modules.
  local expected stamped
  expected=$(source_fingerprint "$1") || return 1
  [ -f "repo/.$1.source.sha256" ] || return 1
  read -r stamped < "repo/.$1.source.sha256"
  [ "$stamped" = "$expected" ]
}
if [ -z "${FORCE:-}" ]; then   # skip what is already built
  todo=(); for p in "$@"; do current "$p" || todo+=("$p"); done
  set -- ${todo[@]+"${todo[@]}"}
fi
[ $# -gt 0 ] || { echo "build-aur: nothing to build"; exit 0; }
echo "build-aur: $*"
docker run --rm --network host -e HOST_UID="$(id -u)" -e HOST_GID="$(id -g)" -e BUILD_JOBS="$BUILD_JOBS" \
  -v "$CACHE/pacman:/var/cache/pacman/pkg" -v "$CACHE/aur-src:/srcdest" -v "$PWD/repo:/repo" -v "$PWD/aur:/aur" -v "$PWD/pkgs:/pkgs:ro" \
  sunshineos-builder bash -c '
  # packages built earlier in ./repo can be dependencies of later ones (sunshine-store needs the UNI engine)
  chmod -R a+rX /repo; [ -f /repo/sunshine.db.tar.gz ] && ! grep -q "^\[sunshine\]" /etc/pacman.conf && printf "[sunshine]\\nSigLevel = Optional TrustAll\\nServer = file:///repo\\n" >> /etc/pacman.conf
  # AUR dependencies can include official multilib packages (Steam, 32-bit
  # libraries). Match the package sources enabled by the ISO profile.
  grep -q "^\[multilib\]$" /etc/pacman.conf || printf "\n[multilib]\nInclude = /etc/pacman.d/mirrorlist\n" >> /etc/pacman.conf
  pacman -Sy --noconfirm >/dev/null 2>&1
    # GCC -flto=auto ignores Ninja/MAKEFLAGS job caps when no make jobserver is open.
    # Keep the final LTO link serialized too, especially alongside the visible VM.
    sed -i "s|^LTOFLAGS=.*|LTOFLAGS=\"-flto=1\"|" /etc/makepkg.conf
  id builder &>/dev/null || useradd -m builder
  echo "builder ALL=(ALL) NOPASSWD: ALL" > /etc/sudoers.d/builder
  chown -R builder /aur /repo /srcdest
  failed=()
  for p in "$@"; do
    sudo -u builder bash -c "
      set -e; umask 022; mkdir -p /tmp/makepkg-build; cd /aur; rm -rf $p
      if [ -d /pkgs/$p ]; then cp -r /pkgs/$p $p; else for i in 1 2 3; do rm -rf $p; git clone -q https://aur.archlinux.org/$p.git && [ -f $p/PKGBUILD ] && break; sleep 5; done; fi
      cd $p
      BUILDDIR=/tmp/makepkg-build SRCDEST=/srcdest \
        MAKEFLAGS=-j$BUILD_JOBS CMAKE_BUILD_PARALLEL_LEVEL=$BUILD_JOBS NINJAFLAGS=-j$BUILD_JOBS \
        makepkg -sCf --noconfirm --needed --skippgpcheck
      for f in *.pkg.tar.zst; do
        n=\$(echo \$f | sed -E \"s/-[^-]+-[^-]+-[^-]+[.]pkg[.]tar[.]zst//\")
        [ \$n != $p ] && [ -d /pkgs/\$n-git ] && continue   # a split recipe also builds what a local -git recipe provides: the two conflict
        ls /repo | grep -E \"^\$n-[^-]+-[0-9]+-(any|x86_64)[.]pkg[.]tar[.]zst\" | sed s,^,/repo/, | xargs -r rm -f   # one version per package, or the database may keep the old one
        cp -f \$f /repo/
      done" || { echo "### FAILED: $p"; failed+=("$p"); }
    # the database must follow every build: a later package installs earlier ones from here (a rebuilt file with a stale entry is a download error)
    (cd /repo && rm -f sunshine.db* sunshine.files* && repo-add -q sunshine.db.tar.gz $(ls *.pkg.tar.zst | grep -v -- "-debug-")) >/dev/null 2>&1
    pacman -Sy --noconfirm >/dev/null 2>&1 || true
  done
  cd /repo && rm -f sunshine.db* sunshine.files* && repo-add sunshine.db.tar.gz $(ls *.pkg.tar.zst | grep -v -- "-debug-")
  chown -R "$HOST_UID:$HOST_GID" /repo /aur /srcdest
  [ ${#failed[@]} -eq 0 ] || { echo "build-aur: failed: ${failed[*]}"; exit 1; }' _ "$@"
# Stamp local package inputs only after every requested package built successfully.
# An absent or mismatched stamp makes the corresponding cached archive rebuild.
for p in "$@"; do
  [ -f "pkgs/$p/PKGBUILD" ] || continue
  source_fingerprint "$p" > "repo/.$p.source.sha256"
done
