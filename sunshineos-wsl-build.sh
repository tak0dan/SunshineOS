#!/usr/bin/env bash
# Build a WSL 2 root filesystem of Sunshine OS with KDE Plasma in a WSLg window.
#
#   ./sunshineos-wsl-build.sh                       build -> out/sunshineos.rootfs.tar.zst
#   ./sunshineos-wsl-build.sh --dry-run             print the plan and the package list, build nothing
#   ./sunshineos-wsl-build.sh --output DIR          write the tarball (and its .sha256) to DIR
#   ./sunshineos-wsl-build.sh --packages-from DIR   read package lists from DIR instead of profile/
#   SUNSHINE_EDITION=Sirius ./sunshineos-wsl-build.sh
#   SUNSHINE_KEYRING_SRC=DIR (sunshine-keyring checkout) is needed when there is no local repo/
#
# The package list is never copied into this script: it is assembled from profile/packages.x86_64
# (or --packages-from), with the packages that make no sense inside WSL filtered out. Files come
# from the same sources make-iso.sh uses: profile/airootfs, overlay/system, overlay/skel and, for
# Sirius, overlay/sirius. The root filesystem is built with pacstrap, either in an Arch container
# (Docker, works on any Linux host) or directly on an Arch host when run as root and Docker is
# absent. Packages and downloads are cached in cache/pacman.
#
# First start: WSL has no user in the image and no password anywhere. /usr/local/bin/sunshine-wsl-first-run
# asks for a user name and a password, creates uid 1000, and writes the default user to /etc/wsl.conf.
# After "wsl --import" run it once as root, or let the first interactive root shell start it.
#
# Desktop: /usr/local/bin/sunshine-wsl-plasma starts KWin as a nested Wayland client of WSLg
# (or Weston/pixman when there is no /dev/dri). See README.md ("Sunshine OS in WSL") for the exact
# commands and caveats.
set -euo pipefail

SELF=$(readlink -f "${BASH_SOURCE[0]}")
ROOT=$(cd "$(dirname "$SELF")" && pwd)
NAME=sunshineos.rootfs.tar.zst

die()  { printf 'sunshineos-wsl-build: %s\n' "$*" >&2; exit 1; }
log()  { printf '\n==> %s\n' "$*"; }
note() { printf '    %s\n' "$*"; }

# Packages that make no sense inside WSL 2: it uses the Windows kernel, networking and hardware
# passthrough. The regular expressions are matched against the whole package name. Everything else
# in the profile is installed, so a package added to the ISO reaches WSL without editing this file.
WSL_SKIP=(
  'nvidia-(open|utils)'   # Windows provides the NVIDIA driver in WSL
  'linux' 'linux-headers' 'linux-lts' 'linux-zen' 'linux-hardened' 'linux-firmware.*' 'sof-firmware'
  '(amd|intel)-ucode' 'wireless-regdb' 'mkinitcpio.*' 'memtest86\+.*'
  'grub' 'grub-btrfs' 'syslinux' 'refind' 'efibootmgr' 'edk2-shell' 'os-prober' 'livecd-sounds'
  'calamares' 'archinstall' 'arch-install-scripts' 'sunshine-(upgrade|starmap|handoff)'
  'bcachefs-tools' 'btrfs-progs' 'btrfs-assistant' 'snapper' 'snap-pac' 'timeshift' 'sunshine-snapshot' 'cryptsetup'
  'ddrescue' 'dmraid' 'dosfstools' 'e2fsprogs' 'exfatprogs' 'f2fs-tools' 'fatresize' 'fsarchiver' 'gpart' 'gptfdisk'
  'hdparm' 'jfsutils' 'lvm2' 'mdadm' 'mmc-utils' 'mtools' 'nilfs-utils' 'ntfsprogs' 'ntfs-3g' 'nvme-cli' 'partclone'
  'parted' 'sdparm' 'sg3_utils' 'smartmontools' 'testdisk' 'udftools' 'xfsprogs' 'dmidecode' 'usb_modeswitch' 'usbmuxd'
  'b43-fwcutter' 'bolt' 'dhcpcd' 'iw' 'iwd' 'modemmanager' 'ppp' 'wireless_tools' 'wpa_supplicant' 'systemd-resolvconf'
  'networkmanager' 'network-manager-applet' 'plasma-nm' 'plasma-firewall' 'ufw' 'reflector'
  'bluez' 'bluez-utils' 'bluedevil' 'librepods' 'fwupd' 'thermald' 'power-profiles-daemon' 'powerdevil' 'brightnessctl'
  'ddcutil' 'kscreen' 'lm_sensors' 'zram-generator' 'earlyoom' 'sddm' 'sddm-kcm' 'sunshine-sddm-sunrise' 'gpm'
  'open-vm-tools' 'qemu-guest-agent' 'virtualbox-guest-utils-nox'
  'vulkan-(radeon|intel)' 'intel-media-driver' 'xf86-input-libinput' 'xorg-server'
  'cosmic-.*'   # a second desktop makes no sense in a Plasma-only image; cosmic-settings requires networkmanager
  'cups' 'cups-pdf' 'print-manager' 'system-config-printer' 'gutenprint' 'ghostscript' 'hplip' 'ipp-usb' 'sane' 'sane-airscan' 'skanpage'
)
# Needed by WSL or by the session on top of the profile. dbus-run-session, kwin and plasmashell are
# named explicitly so the self-check cannot pass on a profile that stopped pulling them in.
# The Sunshine base packages own the files the overlays copy in; without them the first sunshine-doctor --fix or
# sunshine-update cannot register them (281 conflicting files). sunshine-base brings sddm: the service stays off.
WSL_EXTRA=(sudo dbus plasma-workspace plasma-desktop kwin vulkan-dzn weston sunshine-base sunshine-update sunshine-snapshot sunshine-handoff)

# Live system, installer and bare-metal files that must not reach WSL. Paths are relative to the
# staged root and are shell globs; the NOPASSWD live sudoers file in particular must not ship.
WSL_DROP_FILES=(
  'usr/local/bin/choose-mirror' 'usr/local/bin/livecd-sound' 'usr/local/share/livecd-sound'
  'usr/local/bin/sunshine-install' 'usr/local/bin/sunshine-installer' 'usr/local/bin/sunshine-live-setup'
  'usr/local/bin/sunshine-post-install' 'usr/local/bin/sunshine-hyprland-install' 'usr/local/bin/sunshine-crypt-setup' 'usr/local/bin/sunshine-swap' 'usr/local/bin/sunshine-live-nvidia'
  'usr/share/applications/sunshine-install.desktop' 'usr/share/applications/sunshine-rescue.desktop'
  'usr/share/applications/sunshine-pods.desktop' 'usr/share/grub' 'usr/share/sddm' 'usr/share/sunshine/hyprland'
  'usr/share/sunshine/pkgs' 'usr/share/libalpm/hooks/01-sunshine-timeshift-pre.hook'
  'usr/share/libalpm/hooks/90-sunshine-nixos-grub.hook' 'usr/lib/systemd/system/sunshine-timeshift.*'
  'etc/skel/.config/autostart/sunshine-pods.desktop' 'etc/skel/.config/autostart/sunshine-session-notice.desktop'
  'etc/sudoers.d/20-sunshine' 'etc/sudoers.d/10-live' 'home/sunshine' 'root/.gnupg'
)
# Configuration taken from the live system's /etc. Everything else in airootfs/etc describes the
# live medium (autologin, live user, installer, network bring-up) and would be wrong in WSL.
WSL_ETC=(sunshine environment gitconfig nanorc locale.conf pacman.conf xdg/mimeapps.list xdg/fastfetch os-release)
# Version files and defaults.
EDITION=${SUNSHINE_EDITION:-Sol}
OUT_DIR="$ROOT/out"
PACKAGES_FROM=
DRY_RUN=0
INSIDE=0

usage() {
  cat <<'EOF'
sunshineos-wsl-build.sh - build a Sunshine OS root filesystem for WSL 2 with KDE Plasma

Usage:
  ./sunshineos-wsl-build.sh [--output DIR] [--dry-run] [--packages-from DIR]

Options:
  --output DIR         write sunshineos.rootfs.tar.zst (and .sha256) to DIR (default: out/)
  --dry-run            print the build plan and the full package list; build nothing, need no root
  --packages-from DIR  read package lists from DIR instead of the repository's profile/
                       DIR may be a package list file, a directory containing packages.x86_64,
                       or a directory with package-list/*.txt files
  -h, --help           show this help

Environment:
  SUNSHINE_EDITION      Sol (default) or Sirius (adds Nix and overlay/sirius)
  SUNSHINE_WSL_IMAGE    Docker image to build in (default: archlinux:latest)
  SUNSHINE_WSL_CACHE    package cache (default: cache/pacman)
  SUNSHINE_KEYRING_SRC  sunshine-keyring checkout with the [sunshine] keys (default: the package in repo/)
  SUNSHINE_WSL_DOCKER_ARGS  extra "docker run" arguments, e.g. "--memory 2g --name wsl-build"
  SUNSHINE_WSL_ZSTD_LEVEL  zstd level for the rootfs tarball (default: 12)

The build uses Docker when it is installed. On an Arch host without Docker, run as root and it
uses pacstrap directly. The resulting tarball is imported into WSL 2 with "wsl --import".
EOF
}

# First working directory is the repository, wherever the script is called from.
cd "$ROOT"
while [ $# -gt 0 ]; do
  case "$1" in
    --output)          [ $# -ge 2 ] || die "--output needs a directory"; OUT_DIR=$2; shift 2 ;;
    --dry-run)         DRY_RUN=1; shift ;;
    --packages-from)   [ $# -ge 2 ] || die "--packages-from needs a directory or file"; PACKAGES_FROM=$2; shift 2 ;;
    --inside)          INSIDE=1; shift ;;   # internal: the same script runs in the builder container
    -h|--help)         usage; exit 0 ;;
    *)                 die "unknown option '$1' (try --help)" ;;
  esac
done

abspath() {
  if command -v realpath >/dev/null 2>&1; then
    realpath -m -- "$1"
  else
    local d b
    d=$(dirname -- "$1"); b=$(basename -- "$1")
    ( cd "$d" 2>/dev/null && printf '%s/%s\n' "$PWD" "$b" ) || printf '%s\n' "$1"
  fi
}
OUT_DIR=$(abspath "$OUT_DIR")
[ -z "$PACKAGES_FROM" ] || PACKAGES_FROM=$(abspath "$PACKAGES_FROM")

# In the builder container the repository and output are mounted at fixed paths. The host passes
# them through the environment, so no host path leaks into the container's package list.
if [ "$INSIDE" = 1 ] || [ "${SUNSHINE_WSL_INSIDE:-0}" = 1 ]; then
  ROOT=${SUNSHINE_SRC:-/src}
  OUT_DIR=${SUNSHINE_OUT:-/out}
  EDITION=${SUNSHINE_EDITION:-$EDITION}
  if [ -n "${SUNSHINE_PACKAGES_FROM:-}" ]; then PACKAGES_FROM=$SUNSHINE_PACKAGES_FROM; fi
fi

# Locate the package list files. Nothing is copied: the files are read where they are.
resolve_package_files() {
  local d=$1 f found
  if [ -z "$d" ]; then
    # The repository currently keeps its list in profile/packages.x86_64. If a package-list/
    # directory is added later, read that instead without touching this script.
    if [ -d "$ROOT/package-list" ]; then
      found=0
      while IFS= read -r f; do printf '%s\n' "$f"; found=1; done \
        < <(find "$ROOT/package-list" -maxdepth 1 -type f \( -name '*.txt' -o -name '*.list' \) | sort)
      [ "$found" = 1 ] && return 0
    fi
    printf '%s\n' "$ROOT/profile/packages.x86_64"
    return 0
  fi
  if [ -f "$d" ]; then printf '%s\n' "$d"; return 0; fi
  [ -d "$d" ] || return 0
  for f in "$d/profile/packages.x86_64" "$d/packages.x86_64" "$d/packages" "$d/package-list.txt"; do
    if [ -f "$f" ]; then printf '%s\n' "$f"; return 0; fi
  done
  if [ -d "$d/package-list" ]; then
    found=0
    while IFS= read -r f; do printf '%s\n' "$f"; found=1; done \
      < <(find "$d/package-list" -maxdepth 1 -type f \( -name '*.txt' -o -name '*.list' \) | sort)
    [ "$found" = 1 ] && return 0
  fi
  found=0
  while IFS= read -r f; do printf '%s\n' "$f"; found=1; done \
    < <(find "$d" -maxdepth 1 -type f \( -name '*.txt' -o -name '*.list' \) | sort)
  [ "$found" = 1 ]
}

PACKAGE_FILES=()
while IFS= read -r f; do PACKAGE_FILES+=("$f"); done < <(resolve_package_files "$PACKAGES_FROM")
if [ ${#PACKAGE_FILES[@]} -eq 0 ]; then
  if [ -n "$PACKAGES_FROM" ]; then
    die "no package list found in '$PACKAGES_FROM' (looked for packages.x86_64, packages, package-list.txt or package-list/*.txt)"
  fi
  die "no package list at $ROOT/profile/packages.x86_64"
fi

# One package name per line. Comments and blank lines are ignored; only the first field is used,
# so a list may carry package comments after the name.
read_package_list() {
  local f
  for f in "${PACKAGE_FILES[@]}"; do
    sed -e 's/#.*//' -- "$f" | tr -d '\r' | awk 'NF { print $1 }'
  done
}

# profile packages minus WSL_SKIP plus WSL_EXTRA, deduplicated. Sol has no Nix; Sirius keeps it.
build_package_list() {
  local re
  local IFS='|'
  re="^(${WSL_SKIP[*]})$"
  {
    read_package_list | grep -Ev -- "$re" || true
    printf '%s\n' "${WSL_EXTRA[@]}"
  } | {
    if [ "${EDITION,,}" != sirius ]; then grep -vx -- nix || true; else cat; fi
  } | awk 'NF && !seen[$0]++'
}

mapfile -t PACKAGES < <(build_package_list)
[ ${#PACKAGES[@]} -gt 0 ] || die "the assembled package list is empty"

builder_kind() {
  if command -v docker >/dev/null 2>&1; then echo docker; return; fi
  if [ "$(id -u)" -eq 0 ] && command -v pacstrap >/dev/null 2>&1 && command -v arch-chroot >/dev/null 2>&1; then
    echo pacstrap; return
  fi
  echo none
}

print_plan() {
  local src
  src=$(printf '%s ' "${PACKAGE_FILES[@]}")
  printf 'Sunshine OS WSL 2 root filesystem\n'
  printf '  repository      : %s\n' "$ROOT"
  printf '  edition         : %s\n' "$EDITION"
  printf '  builder         : %s\n' "$(builder_kind)"
  printf '  package source  : %s\n' "${src% }"
  printf '  packages        : %s\n' "${#PACKAGES[@]}"
  printf '  overlays        : profile/airootfs + overlay/system + overlay/skel'
  [ "${EDITION,,}" = sirius ] && printf ' + overlay/sirius'
  printf '\n'
  printf '  output          : %s/%s\n' "$OUT_DIR" "$NAME"
  printf '  first start     : /usr/local/bin/sunshine-wsl-first-run (asks for user and password)\n'
  printf '  desktop         : sunshine-wsl-plasma (nested KWin in a WSLg window)\n'
  printf '\nPackages:\n'
  printf '%s\n' "${PACKAGES[@]}"
}

if [ "$DRY_RUN" = 1 ]; then
  print_plan
  exit 0
fi

# --- builder helpers ---------------------------------------------------------------------------

# A build-only pacman.conf: the profile's own (signed, online [sunshine]) with a local repository in
# repo/ (from build-aur.sh) inserted before it, so a checkout that already built the packages uses them.
# [sunshine] is always verified: its keys come from the sunshine-keyring package of the local
# repository, or from SUNSHINE_WSL_KEYRING (the keyrings/ directory of a sunshine-keyring checkout).
write_build_pacman_conf() {
  local conf=$1 src repo_dir kr pkg f
  src=$ROOT/profile/airootfs/etc/pacman.conf
  [ -f "$src" ] || die "no pacman.conf in the repository"
  grep -qx '\[sunshine\]' "$src" || die "$src has no [sunshine] section"
  repo_dir=${SUNSHINE_LOCAL_REPO:-/repo}

  kr=$(mktemp -d)
  if [ -n "${SUNSHINE_WSL_KEYRING:-}" ]; then
    cp "$SUNSHINE_WSL_KEYRING"/*.gpg "$SUNSHINE_WSL_KEYRING"/*-trusted "$kr/" || die "no keyring in $SUNSHINE_WSL_KEYRING"
  else
    pkg=$(ls "$repo_dir"/sunshine-keyring-[0-9]*.pkg.tar.zst 2>/dev/null | sort -V | tail -1 || true)
    [ -n "$pkg" ] || die "no sunshine-keyring package in $repo_dir; set SUNSHINE_KEYRING_SRC to a sunshine-keyring checkout"
    bsdtar -xf "$pkg" -C "$kr" usr/share/pacman/keyrings || die "cannot read the keyring from $pkg"
    mv "$kr"/usr/share/pacman/keyrings/* "$kr/"
  fi
  for f in "$kr"/*-trusted; do
    f=${f##*/}; f=${f%-trusted}
    cp "$kr/$f.gpg" "$kr/$f-trusted" /usr/share/pacman/keyrings/ && pacman-key --populate "$f" >/dev/null 2>&1 \
      || die "the repository key '$f' could not be loaded"
  done
  rm -rf "$kr"

  if [ -z "${HAVE_LOCAL:-}" ]; then cp "$src" "$conf"; return; fi
  [ -f "$repo_dir/sunshine.db.tar.gz" ] || die "HAVE_LOCAL is set but $repo_dir/sunshine.db.tar.gz is missing"
  awk '$0=="[sunshine]" { print "[sunshine-local]\nSigLevel = Optional TrustAll\nServer = file:///repo-local\n" } { print }' "$src" > "$conf"
  # A copy: pacman downloads as the user "alpm", which cannot read a repository with 640 modes.
  rm -rf /repo-local
  cp -r "$repo_dir" /repo-local || die "cannot copy the local repository"
  chmod -R a+rX /repo-local
  ln -sf sunshine.db.tar.gz /repo-local/sunshine-local.db
}

# --- root filesystem assembly -----------------------------------------------------------------

# Same layering as make-iso.sh and build-wsl.sh: airootfs first, overlay/system over it, the skel
# tree replaces airootfs' skel, and overlay/sirius is added for the Sirius edition. Only the pieces
# that belong to a regular installed system are copied; live/installer files are dropped.
apply_overlays() {
  local rootfs=$1 stage=$2 etc_items=( "${WSL_ETC[@]}" ) d f
  mkdir -p "$stage"
  # Local component swaps (components.local.toml). The sources are mounted read-only in the container: say so if they fail.
  if [ -f "$ROOT/components.local.toml" ]; then
    ( cd "$ROOT" && tools/apply-components.sh apply ) || note "WARNING: the swaps of components.local.toml were NOT applied"
  fi
  cp -a "$ROOT/profile/airootfs/." "$stage/"
  [ -d "$ROOT/overlay/system" ] && cp -a "$ROOT/overlay/system/." "$stage/"
  rm -rf "$stage/etc/skel"
  mkdir -p "$stage/etc/skel"
  [ -d "$ROOT/overlay/skel" ] && cp -a "$ROOT/overlay/skel/." "$stage/etc/skel/"
  if [ "${EDITION,,}" = sirius ]; then
    [ -d "$ROOT/overlay/sirius" ] && cp -a "$ROOT/overlay/sirius/." "$stage/"
    etc_items+=(profile.d/sunshine-nix.sh)
  fi

  for d in "${WSL_DROP_FILES[@]}"; do ( cd "$stage" && rm -rf -- $d ); done
  find "$stage" -name __pycache__ -prune -exec rm -rf {} + 2>/dev/null || true

  # Independent of the checkout's umask or ACLs, which are often 770/660.
  # A default ACL copied from the checkout would make later files in these directories unreadable.
  if command -v setfacl >/dev/null 2>&1; then setfacl -R -b "$stage"; fi
  chown -R root:root "$stage"
  chmod -R go=u "$stage"
  chmod -R go-w "$stage"

  if [ -d "$stage/usr" ]; then cp -a "$stage/usr/." "$rootfs/usr/"; fi
  mkdir -p "$rootfs/etc/skel"
  if [ -d "$stage/etc/skel" ]; then cp -a "$stage/etc/skel/." "$rootfs/etc/skel/"; fi
  for d in "${etc_items[@]}"; do
    [ -e "$stage/etc/$d" ] || continue
    mkdir -p "$rootfs/etc/$(dirname "$d")"
    rm -rf "$rootfs/etc/$d"
    cp -a "$stage/etc/$d" "$rootfs/etc/$d"
  done

  # Scripts copied from the overlays must stay executable even if the checkout lost the bit.
  while IFS= read -r -d '' f; do
    case "$(head -c 2 -- "$f" 2>/dev/null)" in
      '#!'*) chmod 755 -- "$f" ;;
    esac
  done < <(find "$rootfs/usr/local/bin" "$rootfs/usr/local/lib/sunshine" -type f -print0 2>/dev/null)
}

configure_rootfs() {
  local rootfs=$1
  arch-chroot "$rootfs" /bin/bash -euc '
    passwd -l root >/dev/null 2>&1 || true

    # WSL supplies networking and the resolver. These units either fight it or ask questions no
    # one can answer during an import; mask them instead of leaving failed units at first boot.
    mkdir -p /etc/systemd/system
    for u in systemd-resolved.service systemd-networkd.service systemd-networkd.socket \
             systemd-networkd-wait-online.service NetworkManager.service \
             systemd-firstboot.service tmp.mount; do
      ln -sf /dev/null "/etc/systemd/system/$u"
    done
    systemctl set-default multi-user.target >/dev/null 2>&1 || true

    if [ -f /etc/locale.gen ]; then
      sed -i -E "s/^#(en_US|uk_UA|es_ES)(\.UTF-8 UTF-8)/\1\2/" /etc/locale.gen
      locale-gen >/dev/null 2>&1 || true
    fi
  '

  if ! grep -q '^LANG=' "$rootfs/etc/locale.conf" 2>/dev/null || grep -q '^LANG=C.UTF-8' "$rootfs/etc/locale.conf"; then
    echo 'LANG=en_US.UTF-8' > "$rootfs/etc/locale.conf"
  fi
  chmod 644 "$rootfs/etc/locale.conf" 2>/dev/null || true

  # Sunshine identity and the app catalogue, when the checkout carries them.
  [ -x "$rootfs/usr/local/bin/sunshine-identity" ] && \
    arch-chroot "$rootfs" /usr/local/bin/sunshine-identity apply --quiet >/dev/null 2>&1 || true
  if [ -f "$ROOT/catalogue/apps.toml" ]; then
    local catalogue
    catalogue=$(cd "$ROOT" && tools/apply-components.sh path app-catalogue) && [ -f "$catalogue" ] || die "cannot resolve the app catalogue"
    install -Dm644 "$catalogue" "$rootfs/usr/share/sunshine/catalogue.toml"
  fi

  local verfile=$ROOT/VERSION
  [ "${EDITION,,}" = sirius ] && verfile=$ROOT/VERSION.sirius
  # As build.sh does for the ISO: without it sunshine-toolsync would replace these tools with an older release.
  mkdir -p "$rootfs/var/lib/sunshine"
  printf '%s.%s\n' "$(date -u +%Y.%m.%d)" "${COMMIT_COUNT:-0}" > "$rootfs/var/lib/sunshine/tools-version"

  mkdir -p "$rootfs/etc/sunshine"
  printf 'edition=%s\nversion=%s\nbuilt=%s\ncommit=%s\n' \
    "$EDITION" "$(head -1 "$verfile" 2>/dev/null || echo unknown)" \
    "$(date -u +%F)" "${COMMIT:-unknown}" > "$rootfs/etc/sunshine/wsl-release"
}

self_check() {
  local rootfs=$1 bad=0 f
  fail() { printf '  CHECK FAILED: %s\n' "$*" >&2; bad=1; }

  for f in etc/wsl.conf usr/local/bin/sunshine-wsl-first-run usr/local/bin/sunshine-wsl-plasma \
           usr/local/lib/sunshine/wsl-session etc/sudoers.d/10-wheel; do
    [ -s "$rootfs/$f" ] || fail "missing $f"
  done
  for f in etc/wsl.conf usr/local/bin/sunshine-wsl-first-run usr/local/bin/sunshine-wsl-plasma \
           usr/local/lib/sunshine/wsl-session; do
    [ "$(stat -c %U:%G "$rootfs/$f" 2>/dev/null)" = root:root ] || fail "$f must be owned by root"
    case "$(stat -c %a "$rootfs/$f" 2>/dev/null)" in
      *[2367]) fail "$f must not be world-writable" ;;
    esac
  done
  [ "$(stat -c %U:%G:%a "$rootfs/etc/wsl.conf" 2>/dev/null)" = root:root:644 ] || fail "etc/wsl.conf must be root:root 0644"
  [ "$(stat -c %a "$rootfs/etc/sudoers.d/10-wheel" 2>/dev/null)" = 440 ] || fail "sudoers must be 0440"

  grep -qx 'systemd=true' "$rootfs/etc/wsl.conf" || fail "wsl.conf has no systemd=true"
  grep -q '^\[interop\]' "$rootfs/etc/wsl.conf" || fail "wsl.conf has no [interop]"
  grep -q '^\[user\]' "$rootfs/etc/wsl.conf" || fail "wsl.conf has no [user]"
  grep -q '^default=' "$rootfs/etc/wsl.conf" || fail "wsl.conf has no default user"

  bash -n "$rootfs/usr/local/bin/sunshine-wsl-first-run" || fail "first-run shell syntax"
  bash -n "$rootfs/usr/local/bin/sunshine-wsl-plasma" || fail "plasma shell syntax"
  bash -n "$rootfs/usr/local/lib/sunshine/wsl-session" || fail "session shell syntax"

  if ! awk -F: '$2 !~ /^[!*]/ { exit 1 }' "$rootfs/etc/shadow"; then
    fail "an account has a password hash or an empty password"
  fi
  if ! awk -F: '$3 >= 1000 && $3 < 60000 { exit 1 }' "$rootfs/etc/passwd"; then
    fail "a regular user is baked into the image"
  fi
  if grep -rhs '^[^#]*NOPASSWD' "$rootfs/etc/sudoers" "$rootfs/etc/sudoers.d" 2>/dev/null | grep -q .; then
    fail "a NOPASSWD sudo rule shipped"
  fi

  [ "$(sed -n '/^\[sunshine\]$/,/^$/s/^SigLevel *= *//p' "$rootfs/etc/pacman.conf")" = 'PackageRequired DatabaseOptional' ] \
    || fail "the image's [sunshine] repository does not require signed packages"
  ! grep -q '^[^#]*TrustAll\|^\[sunshine-local\]' "$rootfs/etc/pacman.conf" || fail "the image trusts unsigned repositories"
  [ -s "$rootfs/usr/share/pacman/keyrings/sunshine-2026.gpg" ] || fail "no sunshine-2026 keyring (sunshine-keyring package)"

  [ -z "$(find "$rootfs/etc/sunshine" "$rootfs/etc/skel" "$rootfs/usr/local" "$rootfs/usr/share/sunshine" ! -type l ! -perm -o+r 2>/dev/null)" ] \
    || fail "Sunshine files that users cannot read (restrictive ACL in the checkout?)"
  [ -z "$(ls -A "$rootfs/var/lib/pacman/sync" 2>/dev/null)" ] || fail "build-time repository databases shipped"

  [ ! -e "$rootfs/etc/resolv.conf" ] || fail "etc/resolv.conf shipped"
  [ ! -e "$rootfs/etc/pacman.d/gnupg" ] || fail "a private pacman keyring shipped"
  [ -z "$(ls -A "$rootfs/boot" 2>/dev/null | grep -E 'vmlinuz|initramfs' || true)" ] || fail "a kernel or initramfs shipped"
  [ -z "$(ls "$rootfs"/etc/ssh/ssh_host_* 2>/dev/null || true)" ] || fail "SSH host keys shipped"

  for f in kwin_wayland plasmashell dbus-run-session startplasma-wayland; do
    [ -x "$rootfs/usr/bin/$f" ] || fail "no /usr/bin/$f"
  done
  [ -x "$rootfs/usr/local/bin/sunshine-wsl-plasma" ] || fail "sunshine-wsl-plasma is not executable"
  [ -x "$rootfs/usr/local/bin/sunshine-wsl-first-run" ] || fail "sunshine-wsl-first-run is not executable"

  if command -v arch-chroot >/dev/null 2>&1; then
    arch-chroot "$rootfs" visudo -c >/dev/null 2>&1 || fail "sudoers is invalid"
  fi

  [ "$bad" = 0 ] && log "self-check passed"
  return "$bad"
}

pack_rootfs() {
  local rootfs=$1 level=${SUNSHINE_WSL_ZSTD_LEVEL:-12} tmp=$OUT_DIR/$NAME.part
  [[ "$level" =~ ^[0-9]+$ ]] && [ "$level" -ge 1 ] && [ "$level" -le 19 ] || level=12
  command -v zstd >/dev/null 2>&1 || die "zstd is not installed"
  rm -f "$tmp"
  log "packing $NAME (zstd -$level)"
  if ! tar --numeric-owner --xattrs --xattrs-include='security.capability' --sort=name \
        -C "$rootfs" -c . | zstd -f -T0 -"$level" -q -o "$tmp"; then
    rm -f "$tmp"
    die "packing failed"
  fi
  mv -f "$tmp" "$OUT_DIR/$NAME"
  ( cd "$OUT_DIR" && sha256sum "$NAME" > "$NAME.sha256" )
  [ -f "$OUT_DIR/packages.txt" ] && cp -f "$OUT_DIR/packages.txt" "$OUT_DIR/sunshineos.rootfs.packages.txt" || true
  if [ -n "${HOST_UID:-}" ] && [ -n "${HOST_GID:-}" ]; then
    chown "$HOST_UID:$HOST_GID" "$OUT_DIR/$NAME" "$OUT_DIR/$NAME.sha256" 2>/dev/null || true
    [ -f "$OUT_DIR/sunshineos.rootfs.packages.txt" ] && \
      chown "$HOST_UID:$HOST_GID" "$OUT_DIR/sunshineos.rootfs.packages.txt" 2>/dev/null || true
  fi
  log "wrote $OUT_DIR/$NAME"
}

# --- files that make the rootfs a WSL distribution --------------------------------------------

write_wsl_conf() {
  local rootfs=$1
  mkdir -p "$rootfs/etc/sudoers.d" "$rootfs/etc/profile.d"
  cat > "$rootfs/etc/wsl.conf" <<'EOF'
[boot]
systemd=true

[interop]
enabled=true
appendWindowsPath=true

[user]
# sunshine-wsl-first-run replaces this with the account it creates.
default=root
EOF
  chmod 644 "$rootfs/etc/wsl.conf"

  cat > "$rootfs/etc/sudoers.d/10-wheel" <<'EOF'
%wheel ALL=(ALL:ALL) ALL
EOF
  chmod 440 "$rootfs/etc/sudoers.d/10-wheel"

  cat > "$rootfs/etc/profile.d/sunshine-wsl-first-run.sh" <<'EOF'
# "wsl --import" has no out-of-box experience: the first interactive root shell offers setup.
if [ "$(id -u)" = 0 ] && ! getent passwd 1000 >/dev/null 2>&1; then
  if [ -t 0 ] && [ -t 1 ]; then
    /usr/local/bin/sunshine-wsl-first-run || true
  else
    echo "Sunshine OS: no user yet. Run: wsl -d <distro> -u root -- /usr/local/bin/sunshine-wsl-first-run" >&2
  fi
fi
EOF
  chmod 644 "$rootfs/etc/profile.d/sunshine-wsl-first-run.sh"
}

write_first_run() {
  local rootfs=$1
  cat > "$rootfs/usr/local/bin/sunshine-wsl-first-run" <<'EOF'
#!/bin/bash
# First start of a Sunshine OS WSL distribution: create the regular user (uid 1000) and ask for
# its password. The image contains no password and no regular user. Safe to run again after an
# interruption: an existing uid 1000 account is reused and only a missing password is asked for.
set -u
say() { echo "sunshine-wsl-first-run: $*" >&2; }
[ "$(id -u)" = 0 ] || { say "run as root: wsl -d <distro> -u root -- /usr/local/bin/sunshine-wsl-first-run"; exit 1; }

# The image ships no pacman keyring (it would contain a private key generated on the build host).
# Create this installation's own keyring now, once.
if [ ! -s /etc/pacman.d/gnupg/trustdb.gpg ]; then
  echo "Preparing the package keyring (once)..."
  if ! { pacman-key --init && pacman-key --populate; } >/var/log/sunshine-wsl-keyring.log 2>&1; then
    rm -rf /etc/pacman.d/gnupg
    say "the keyring could not be prepared (see /var/log/sunshine-wsl-keyring.log)"
    say "later: sudo pacman-key --init && sudo pacman-key --populate"
  fi
fi

has_password() { [ "$(passwd -S "$1" 2>/dev/null | awk '{print $2}')" = P ]; }
user=$(getent passwd 1000 | cut -d: -f1)
if [ -z "$user" ]; then
  echo
  echo "Create your Sunshine OS user. It does not have to match your Windows user name."
  while :; do
    read -r -p "User name: " user || { say "no input: setup not finished"; exit 1; }
    if ! [[ "$user" =~ ^[a-z_][a-z0-9_-]{0,30}$ ]]; then
      echo "Use small letters, digits, - or _ and start with a letter."; continue
    fi
    if getent passwd "$user" >/dev/null; then echo "That name is taken."; continue; fi
    shell=/bin/bash
    [ -x /usr/bin/fish ] && shell=/usr/bin/fish
    useradd -m -u 1000 -U -G wheel -s "$shell" "$user" || exit 1
    chown -R "$user:$user" "/home/$user" 2>/dev/null || true
    break
  done
fi

until has_password "$user"; do
  echo "Choose a password for $user (used by sudo):"
  passwd "$user" || true
  [ -t 0 ] || { say "no terminal: setup not finished"; exit 1; }
done

# This is what makes the account the default for later "wsl" commands. A terminate is needed for
# WSL to read the new value: wsl --terminate <distro> (the message below repeats it).
tmp=$(mktemp) || exit 1
awk 'BEGIN { skip=0 } /^\[/ { skip=($0=="[user]") } !skip { print }' /etc/wsl.conf > "$tmp"
printf '\n[user]\ndefault=%s\n' "$user" >> "$tmp"
cat "$tmp" > /etc/wsl.conf
rm -f "$tmp"
chmod 644 /etc/wsl.conf
passwd -l root >/dev/null 2>&1 || true

echo
echo "Done. From Windows:  wsl --terminate <distro>   (so $user becomes the default user)"
echo "Then start the desktop with:  sunshine-wsl-plasma"
EOF
  chmod 755 "$rootfs/usr/local/bin/sunshine-wsl-first-run"
}

write_plasma() {
  local rootfs=$1
  cat > "$rootfs/usr/local/bin/sunshine-wsl-plasma" <<'EOF'
#!/bin/bash
# KDE Plasma in one window on the Windows desktop, through WSLg.
#
#   sunshine-wsl-plasma [--size 1600x900] [--backend auto|kwin|weston|plasmashell] [--check]
#
#   kwin        KWin draws straight into a WSLg window (needs a render device, /dev/dri)
#   weston      a software Weston window holds the session (works without /dev/dri)
#   plasmashell Plasma shell directly on WSLg, without a compositor/window manager (last resort)
#
# WSLg must be available: Windows 11, or Windows 10 21H2+ with WSL 2 and "wsl --update".
# Log out from the Plasma menu, or press Ctrl+C here, to end it. Log:
# ~/.cache/sunshine-wsl-plasma.log
set -u
usage() { sed -n '2,12p' "$0" | sed 's/^# \?//'; }
say() { echo "sunshine-wsl-plasma: $*" >&2; }

size=${SUNSHINE_WSL_SIZE:-1600x900}
backend=${SUNSHINE_WSL_BACKEND:-auto}
check=0
inner=
while [ $# -gt 0 ]; do
  case "$1" in
    --size)    size=${2:-}; shift 2 || { usage; exit 2; } ;;
    --backend) backend=${2:-}; shift 2 || { usage; exit 2; } ;;
    --check)   check=1; shift ;;
    --inner)   inner=${2:-}; shift 2 || { usage; exit 2; } ;;
    -h|--help) usage; exit 0 ;;
    *)         usage >&2; exit 2 ;;
  esac
done

[[ "$size" =~ ^[0-9]{3,5}x[0-9]{3,5}$ ]] || { say "bad --size '$size' (example: 1600x900)"; exit 2; }
w=${size%x*}; h=${size#*x}
case "$backend" in
  auto|kwin|weston|plasmashell) ;;
  nested) backend=kwin ;;
  *) say "unknown backend '$backend'"; exit 2 ;;
esac

# The WSLg display is the host compositor. Keep its path absolute: it stays valid when
# XDG_RUNTIME_DIR points at our private directory below.
host_display() {
  local c
  for c in "${SUNSHINE_WSL_HOST_WAYLAND:-}" "${WAYLAND_DISPLAY:-}" \
           /mnt/wslg/runtime-dir/wayland-0 "${XDG_RUNTIME_DIR:-}/wayland-0"; do
    case "$c" in /*) [ -S "$c" ] && { printf '%s\n' "$c"; return 0; } ;; esac
  done
  for c in /mnt/wslg/runtime-dir/wayland-*; do
    [ -S "$c" ] && { printf '%s\n' "$c"; return 0; }
  done
  return 1
}

# Plasma needs a private, short, writable runtime directory. /run/user/UID is not always created
# for a WSL login, so fall back to /tmp (sockets do not need to be executable).
private_runtime() {
  local rt="/run/user/$(id -u)"
  if ! { [ -d "$rt" ] && [ -O "$rt" ] && [ -w "$rt" ]; }; then
    rt="/tmp/sunshine-runtime-$(id -u)"
    mkdir -p -m 700 "$rt" || return 1
  fi
  if [ ! -O "$rt" ] || [ -L "$rt" ]; then say "$rt is not mine; remove it and try again"; return 1; fi
  chmod 700 "$rt"
  printf '%s\n' "$rt"
}

plasma_env() {
  export XDG_SESSION_TYPE=wayland XDG_CURRENT_DESKTOP=KDE XDG_SESSION_DESKTOP=KDE
  export DESKTOP_SESSION=plasma KDE_FULL_SESSION=true KDE_SESSION_VERSION=6
  mkdir -p "${XDG_CONFIG_HOME:-$HOME/.config}" 2>/dev/null || true
  # Plain processes instead of systemd user units: the session lives and dies with this window.
  if command -v kwriteconfig6 >/dev/null 2>&1; then
    kwriteconfig6 --file startkderc --group General --key systemdBoot false 2>/dev/null || true
    kwriteconfig6 --file kscreenlockerrc --group Daemon --key Autolock false 2>/dev/null || true
    kwriteconfig6 --file kscreenlockerrc --group Daemon --key LockOnResume false 2>/dev/null || true
  fi
}

# Second stage: inside dbus-run-session, with WAYLAND_DISPLAY pointing at WSLg or at Weston.
if [ -n "$inner" ]; then
  plasma_env
  case "$inner" in
    kwin)
      # Let KWin start its own Xwayland; an inherited DISPLAY would name WSLg's X server.
      unset DISPLAY
      exec kwin_wayland --wayland-display "$WAYLAND_DISPLAY" --socket sunshine-plasma-0 \
        --width "$w" --height "$h" --xwayland --no-lockscreen \
        --exit-with-session=/usr/local/lib/sunshine/wsl-session
      ;;
    weston)
      ini=$XDG_RUNTIME_DIR/sunshine-weston.ini
      printf '[core]\nidle-time=0\n[shell]\npanel-position=none\nlocking=false\n' > "$ini"
      weston --backend=wayland --renderer=pixman --shell=kiosk \
        --width="$w" --height="$h" --socket=sunshine-weston-0 -c "$ini" &
      wp=$!
      trap 'kill "$wp" 2>/dev/null' EXIT
      for _ in {1..50}; do
        [ -S "$XDG_RUNTIME_DIR/sunshine-weston-0" ] && break
        kill -0 "$wp" 2>/dev/null || break
        sleep 0.2
      done
      [ -S "$XDG_RUNTIME_DIR/sunshine-weston-0" ] || { say "Weston did not start"; exit 1; }
      export WAYLAND_DISPLAY="$XDG_RUNTIME_DIR/sunshine-weston-0"
      unset DISPLAY
      KWIN_COMPOSE=Q QT_QUICK_BACKEND=software kwin_wayland --wayland-display "$WAYLAND_DISPLAY" \
        --socket sunshine-plasma-0 --width "$w" --height "$h" --xwayland --no-lockscreen \
        --exit-with-session=/usr/local/lib/sunshine/wsl-session
      exit $?
      ;;
    plasmashell)
      export QT_QPA_PLATFORM=wayland
      exec plasmashell --no-respawn
      ;;
    *) say "unknown inner backend '$inner'"; exit 2 ;;
  esac
fi

[ "$(id -u)" != 0 ] || { say "run it as your user, not root (first run: /usr/local/bin/sunshine-wsl-first-run)"; exit 1; }
host=$(host_display || true)
rt=$(private_runtime || true)

if [ "$backend" = auto ]; then
  if compgen -G '/dev/dri/renderD*' >/dev/null; then
    backend=kwin
  elif command -v weston >/dev/null 2>&1; then
    backend=weston
  else
    backend=plasmashell
  fi
fi

if [ "$check" = 1 ]; then
  echo "WSLg display : ${host:-not found}"
  echo "runtime dir  : ${rt:-not available}"
  echo "backend      : $backend"
  echo "size         : $size"
  echo "render device: $(compgen -G '/dev/dri/*' | tr '\n' ' ' || true)"
  echo "GPU /dev/dxg : $([ -e /dev/dxg ] && echo yes || echo no)"
  echo "systemd      : $(systemctl is-system-running 2>/dev/null || echo unknown)"
  [ -n "$host" ] && exit 0 || exit 1
fi

if [ -z "$host" ]; then
  say "no WSLg display found."
  say "In Windows run 'wsl --update' and 'wsl --shutdown'; make sure %UserProfile%\\.wslconfig does not set guiApplications=false."
  say "WSL 1 has no WSLg: 'wsl -l -v' must show version 2."
  exit 1
fi
[ -n "$rt" ] || exit 1
command -v dbus-run-session >/dev/null 2>&1 || { say "dbus-run-session is missing (install dbus)"; exit 1; }

exec 9>"$rt/sunshine-wsl-plasma.lock"
if command -v flock >/dev/null 2>&1; then
  flock -n 9 || { say "Plasma is already running (one window per user)"; exit 1; }
fi
rm -f "$rt/sunshine-plasma-0" "$rt/sunshine-weston-0"

log=${XDG_CACHE_HOME:-$HOME/.cache}/sunshine-wsl-plasma.log
mkdir -p "$(dirname "$log")" 2>/dev/null || true
say "starting Plasma ($backend, $size); log: $log"
XDG_RUNTIME_DIR="$rt" WAYLAND_DISPLAY="$host" \
  dbus-run-session -- "$0" --inner "$backend" --size "$size" --backend "$backend" >>"$log" 2>&1
rc=$?
if [ "$rc" != 0 ]; then
  say "Plasma ended with error $rc; last lines of the log:"
  tail -n 15 "$log" >&2
  [ "$backend" = kwin ] && say "try:  sunshine-wsl-plasma --backend weston"
  [ "$backend" = weston ] && say "try:  sunshine-wsl-plasma --backend plasmashell"
fi
exit "$rc"
EOF
  chmod 755 "$rootfs/usr/local/bin/sunshine-wsl-plasma"
}

write_session() {
  local rootfs=$1
  cat > "$rootfs/usr/local/lib/sunshine/wsl-session" <<'EOF'
#!/bin/bash
# Started by KWin (--exit-with-session): WAYLAND_DISPLAY and DISPLAY now name the nested session.
export QT_QPA_PLATFORM=wayland
dbus-update-activation-environment --all 2>/dev/null || true
/usr/lib/kactivitymanagerd >/dev/null 2>&1 &
command -v kded6 >/dev/null && kded6 >/dev/null 2>&1 &
for p in /usr/lib/polkit-kde-authentication-agent-1 /usr/lib/xdg-desktop-portal-kde; do
  [ -x "$p" ] && "$p" >/dev/null 2>&1 &
done
# First login: the Sunshine look, once per user, waits for plasmashell itself.
[ -x /usr/local/bin/sunshine-plasma-setup ] && /usr/local/bin/sunshine-plasma-setup >/dev/null 2>&1 &
exec plasmashell --no-respawn
EOF
  chmod 755 "$rootfs/usr/local/lib/sunshine/wsl-session"
}

write_wsl_files() {
  local rootfs=$1
  mkdir -p "$rootfs/usr/local/bin" "$rootfs/usr/local/lib/sunshine"
  write_wsl_conf "$rootfs"
  write_first_run "$rootfs"
  write_plasma "$rootfs"
  write_session "$rootfs"
}

# --- the build that runs as root, in the container or on an Arch host --------------------------

inside_build() {
  local work rootfs stage conf plog ok try
  work=${SUNSHINE_WSL_WORK:-/work}
  rootfs=$work/rootfs
  stage=$work/stage
  conf=$work/pacman.conf
  plog=$work/pacstrap.log
  umask 022
  mkdir -p "$work" "$OUT_DIR" || die "cannot create the work or output directory"
  rm -rf "$rootfs" "$stage"
  mkdir -p "$rootfs" "$stage"

  # The build keyring lives in the builder, never in the image. pacstrap -G keeps it out of the
  # target; the first-run script creates the installation's own keyring later.
  log "preparing the package keyring"
  pacman-key --init >/dev/null 2>&1 || die "pacman-key --init failed"
  pacman-key --populate archlinux >/dev/null 2>&1 || true
  write_build_pacman_conf "$conf"

  log "checking the builder tools"
  if ! command -v pacstrap >/dev/null 2>&1; then
    pacman -Sy --noconfirm --needed arch-install-scripts >/dev/null 2>&1 \
      || die "cannot install arch-install-scripts"
  fi
  if ! command -v zstd >/dev/null 2>&1; then
    pacman -Sy --noconfirm --needed zstd >/dev/null 2>&1 || die "cannot install zstd"
  fi
  if ! command -v python3 >/dev/null 2>&1; then   # tools/apply-components.sh
    pacman -Sy --noconfirm --needed python >/dev/null 2>&1 || die "cannot install python"
  fi
  command -v arch-chroot >/dev/null 2>&1 || die "arch-chroot is missing"

  log "installing ${#PACKAGES[@]} packages with pacstrap"
  ok=0
  for try in 1 2 3; do
    if pacstrap -C "$conf" -c -G -M "$rootfs" "${PACKAGES[@]}" >"$plog" 2>&1; then
      ok=1
      break
    fi
    note "pacstrap failed (try $try/3)"
    grep -E '^(error|warning):|target not found' "$plog" | head -10 >&2 || true
    sleep 10
  done
  if [ "$ok" != 1 ]; then
    cp -f "$plog" "$OUT_DIR/pacstrap.log" 2>/dev/null || true
    die "pacstrap failed; the log is in $OUT_DIR/pacstrap.log"
  fi
  cp /etc/pacman.d/mirrorlist "$rootfs/etc/pacman.d/mirrorlist" 2>/dev/null || true

  log "applying the Sunshine OS overlays"
  apply_overlays "$rootfs" "$stage"

  log "writing WSL configuration and the first-run/Plasma commands"
  write_wsl_files "$rootfs"

  log "configuring systemd, locale and users"
  configure_rootfs "$rootfs"

  arch-chroot "$rootfs" pacman -Q > "$work/packages.txt" 2>/dev/null || true

  # Nothing secret or machine-specific may ship. In particular the build keyring contains a
  # private key, and /etc/resolv.conf is generated by WSL at every start.
  rm -rf "$rootfs/etc/pacman.d/gnupg" "$rootfs"/var/cache/pacman/pkg/* \
         "$rootfs"/var/lib/pacman/sync/* "$rootfs"/var/log/*.log
  rm -f "$rootfs"/etc/ssh/ssh_host_* "$rootfs/etc/resolv.conf"
  : > "$rootfs/etc/machine-id"
  rm -f "$rootfs/var/lib/dbus/machine-id"
  chmod 644 "$rootfs/etc/wsl.conf"
  chmod 440 "$rootfs/etc/sudoers.d/10-wheel"

  self_check "$rootfs" || die "self-check failed; no tarball was written"

  cp -f "$work/packages.txt" "$OUT_DIR/packages.txt"
  pack_rootfs "$rootfs"
  rm -f "$OUT_DIR/packages.txt"
}

build_with_docker() {
  local image=${SUNSHINE_WSL_IMAGE:-archlinux:latest}
  local cache=${SUNSHINE_WSL_CACHE:-$ROOT/cache/pacman}
  local pkg_dir= pkg_env= host_uid host_gid
  host_uid=$(id -u)
  host_gid=$(id -g)

  command -v docker >/dev/null 2>&1 || die "docker is not installed"
  docker info >/dev/null 2>&1 || die "cannot reach the docker daemon (start it and add yourself to the docker group)"
  mkdir -p "$OUT_DIR" "$cache" || die "cannot create the output or cache directory"
  chmod -R a+rwX "$cache" 2>/dev/null || true

  local -a extra=()
  read -r -a extra <<<"${SUNSHINE_WSL_DOCKER_ARGS:-}"
  local -a args=(run --rm --privileged --network host "${extra[@]}"
    -e COMMIT="$COMMIT" -e COMMIT_COUNT="$COMMIT_COUNT"
    -e SUNSHINE_SRC=/src -e SUNSHINE_OUT=/out -e SUNSHINE_WSL_INSIDE=1
    -e SUNSHINE_EDITION="$EDITION" -e SUNSHINE_WSL_WORK=/work
    -e HOST_UID="$host_uid" -e HOST_GID="$host_gid"
    -v "$ROOT:/src:ro" -v "$OUT_DIR:/out" -v "$cache:/var/cache/pacman/pkg")

  if [ -n "$PACKAGES_FROM" ]; then
    if [ -d "$PACKAGES_FROM" ]; then
      pkg_dir=$PACKAGES_FROM; pkg_env=/packages-from
    elif [ -f "$PACKAGES_FROM" ]; then
      pkg_dir=$(dirname "$PACKAGES_FROM"); pkg_env=/packages-from/$(basename "$PACKAGES_FROM")
    else
      die "no such package source: $PACKAGES_FROM"
    fi
    args+=(-v "$pkg_dir:/packages-from:ro" -e "SUNSHINE_PACKAGES_FROM=$pkg_env")
  fi
  if [ -f "$ROOT/repo/sunshine.db.tar.gz" ]; then
    note "using the local package repository: $ROOT/repo"
    args+=(-v "$ROOT/repo:/repo:ro" -e HAVE_LOCAL=1 -e SUNSHINE_LOCAL_REPO=/repo)
  fi
  if [ -n "${SUNSHINE_KEYRING_SRC:-}" ]; then
    args+=(-v "$(abspath "$SUNSHINE_KEYRING_SRC/keyrings"):/keyring:ro" -e SUNSHINE_WSL_KEYRING=/keyring)
  fi
  args+=("$image" bash /src/sunshineos-wsl-build.sh --inside)

  log "building in Docker ($image); the first run downloads packages"
  docker "${args[@]}" || die "the container build failed"
  chmod -R a+rwX "$cache" 2>/dev/null || true
  [ -f "$OUT_DIR/$NAME" ] || die "the build finished without producing $OUT_DIR/$NAME"
  ls -lh "$OUT_DIR/$NAME"
  cat "$OUT_DIR/$NAME.sha256"
}

build_with_pacstrap() {
  [ "$(id -u)" -eq 0 ] || die "host pacstrap needs root; install Docker or run this script with sudo"
  command -v pacstrap >/dev/null 2>&1 || die "pacstrap is missing (install arch-install-scripts)"
  command -v arch-chroot >/dev/null 2>&1 || die "arch-chroot is missing (install arch-install-scripts)"

  export SUNSHINE_SRC=$ROOT SUNSHINE_OUT=$OUT_DIR SUNSHINE_WSL_INSIDE=1
  export SUNSHINE_EDITION=$EDITION
  export SUNSHINE_WSL_WORK=${SUNSHINE_WSL_WORK:-${TMPDIR:-/tmp}/sunshineos-wsl-work}
  export HOST_UID=${SUDO_UID:-$(id -u)} HOST_GID=${SUDO_GID:-$(id -g)}
  export COMMIT COMMIT_COUNT
  [ -z "${SUNSHINE_KEYRING_SRC:-}" ] || export SUNSHINE_WSL_KEYRING=$SUNSHINE_KEYRING_SRC/keyrings
  [ -z "$PACKAGES_FROM" ] || export SUNSHINE_PACKAGES_FROM=$PACKAGES_FROM
  if [ -f "$ROOT/repo/sunshine.db.tar.gz" ]; then
    note "using the local package repository: $ROOT/repo"
    export HAVE_LOCAL=1 SUNSHINE_LOCAL_REPO=$ROOT/repo
  fi
  log "building on this Arch host with pacstrap"
  inside_build
  [ -f "$OUT_DIR/$NAME" ] || die "the build finished without producing $OUT_DIR/$NAME"
  ls -lh "$OUT_DIR/$NAME"
  cat "$OUT_DIR/$NAME.sha256"
}

# In the builder container there is no git; the host passes both values in.
COMMIT=${COMMIT:-$(git -C "$ROOT" rev-parse --short HEAD 2>/dev/null || echo unknown)}
COMMIT_COUNT=${COMMIT_COUNT:-$(git -C "$ROOT" rev-list --count HEAD 2>/dev/null || echo 0)}

if [ "$INSIDE" = 1 ] || [ "${SUNSHINE_WSL_INSIDE:-0}" = 1 ]; then
  inside_build
  exit 0
fi

case "$(builder_kind)" in
  docker)   build_with_docker ;;
  pacstrap) build_with_pacstrap ;;
  none)     die "no builder found: install Docker, or run as root on Arch with arch-install-scripts" ;;
esac
