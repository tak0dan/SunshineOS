#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
M=overlay/system/usr/share/sunshine/migrations/0013-selfrepair-fallback-initramfs.sh
T=$(mktemp -d)
trap 'rm -rf "$T"' EXIT
R=$T/root
mkdir -p "$R/etc/mkinitcpio.d" "$R/etc/default" "$R/boot/grub" "$T/bin"
cat > "$R/etc/mkinitcpio.d/linux.preset" <<'PRESET'
ALL_config="/etc/mkinitcpio.conf"
ALL_kver="/boot/vmlinuz-linux"
PRESETS=('default')
default_image="/boot/initramfs-linux.img"
PRESET
cat > "$R/etc/default/grub" <<'GRUB'
GRUB_DISABLE_RECOVERY=true
GRUB_CMDLINE_LINUX_DEFAULT="panic=30"
GRUB
cat > "$T/bin/mkinitcpio" <<'SH'
#!/bin/sh
printf '%s\n' "$*" >> "$TEST_ROOT/mkinitcpio.calls"
test "$*" = -P || exit 8
: > "$TEST_ROOT/boot/initramfs-linux-fallback.img"
SH
cat > "$T/bin/grub-mkconfig" <<'SH'
#!/bin/sh
printf '%s\n' "$*" >> "$TEST_ROOT/grub.calls"
SH
chmod +x "$T/bin/"*
TEST_ROOT=$R SUNSHINE_ROOT=$R PATH="$T/bin:$PATH" bash "$M"
grep -q "'default' 'fallback'" "$R/etc/mkinitcpio.d/linux.preset"
grep -q 'fallback_image="/boot/initramfs-linux-fallback.img"' "$R/etc/mkinitcpio.d/linux.preset"
grep -q "fallback_options='-S autodetect'" "$R/etc/mkinitcpio.d/linux.preset"
grep -qx -- '-P' "$R/mkinitcpio.calls"
test -e "$R/boot/initramfs-linux-fallback.img"
grep -q -- '-o ' "$R/grub.calls"
grep -q "PRESETS=('default' 'fallback')" profile/airootfs/usr/local/bin/sunshine-install
grep -q "PRESETS=('default' 'fallback')" profile/airootfs/usr/local/bin/sunshine-post-install
printf 'selfrepair stage 3: fallback preset and generation passed\n'
