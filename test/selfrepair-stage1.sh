#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
M=overlay/system/usr/share/sunshine/migrations/0011-selfrepair-watchdog.sh
T=$(mktemp -d)
trap 'rm -rf "$T"' EXIT
R=$T/root
mkdir -p "$R/etc/default" "$R/etc/modprobe.d" "$R/etc/systemd/system.conf.d" "$R/boot/grub" "$T/bin"
cat > "$R/etc/default/grub" <<'GRUB'
GRUB_CMDLINE_LINUX_DEFAULT="loglevel=6"
GRUB_CMDLINE_LINUX=""
GRUB
printf 'blacklist iTCO_wdt\nblacklist sp5100_tco\nblacklist wdat_wdt\n' > "$R/etc/modprobe.d/sunshine-no-watchdog.conf"
cat > "$T/bin/grub-mkconfig" <<'SH'
#!/bin/sh
printf '%s\n' "$*" > "$TEST_ROOT/grub-mkconfig.args"
printf 'generated\n' > "$TEST_ROOT/boot/grub/grub.cfg"
SH
chmod +x "$T/bin/grub-mkconfig"
TEST_ROOT=$R SUNSHINE_ROOT=$R PATH="$T/bin:$PATH" bash "$M"
grep -q 'panic=30' "$R/etc/default/grub"
test ! -e "$R/etc/modprobe.d/sunshine-no-watchdog.conf"
grep -q '^RuntimeWatchdogSec=30s$' "$R/etc/systemd/system.conf.d/50-sunshine-watchdog.conf"
grep -q '^RebootWatchdogSec=5min$' "$R/etc/systemd/system.conf.d/50-sunshine-watchdog.conf"
grep -q 'system.conf.d/50-sunshine-watchdog.conf' tools/stage-base.sh
grep -q -- "-o $R/boot/grub/grub.cfg" "$R/grub-mkconfig.args"
test -s "$R/boot/grub/grub.cfg"
! grep -q 'iTCO_wdt\|sp5100_tco\|wdat_wdt' overlay/system/usr/local/bin/sunshine-performance
grep -q 'panic=30' profile/airootfs/etc/calamares/modules/grubcfg.conf
grep -q 'panic=30' profile/airootfs/usr/local/bin/sunshine-install
printf 'selfrepair stage 1: migration, install defaults, and watchdog cleanup passed\n'
