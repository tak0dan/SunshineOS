#!/usr/bin/env bash
# Installs the built sunshine-base (tools/stage-base.sh + makepkg) into a clean Arch container: without /var/lib/sunshine/flavor nothing may change
# (pacman.conf, os-release, SDDM, watchdog, GRUB), with it the full behaviour must happen, and an old Sunshine system (os-release only) is adopted.
# usage: test/docker-adopt-gate.sh      needs docker and network (makepkg tools come from the Arch mirrors); run tools/sync-overlay.sh && tools/stage-base.sh first
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
[ -f "$ROOT/pkgs/sunshine-base/sunshine-base-src.tar.zst" ] || { echo "run tools/sync-overlay.sh && tools/stage-base.sh first" >&2; exit 2; }
exec docker run --rm --memory 2g --name "${ADOPT_NAME:-base-hooks-adopt}-$$" -v "$ROOT/pkgs/sunshine-base:/src:ro" archlinux:latest bash -euc '
pass=0; fail=0
ok() { echo "ok   $*"; pass=$((pass+1)); }
no() { echo "FAIL $*"; fail=$((fail+1)); }
chk() { if eval "$2"; then ok "$1"; else no "$1"; fi; }
pacman -Sy --noconfirm --needed fakeroot binutils debugedit >/dev/null
useradd -m b && cp -r /src /home/b/pkg && chown -R b /home/b/pkg
su b -c "cd /home/b/pkg && makepkg -d -f --skipchecksums" >/tmp/makepkg.log 2>&1 || { tail -20 /tmp/makepkg.log; exit 1; }
PKG=$(ls /home/b/pkg/sunshine-base-*.pkg.tar.zst)
# stubs: grub-mkconfig records its calls; a grub.cfg exists so the boot-menu hook would run it
printf "#!/bin/sh\necho \"\$*\" >> /tmp/grub-mkconfig.log\n" > /usr/local/bin/grub-mkconfig; chmod 755 /usr/local/bin/grub-mkconfig
mkdir -p /boot/grub; : > /boot/grub/grub.cfg
sums() { find /etc /usr/lib/os-release -xdev -type f -print0 | sort -z | xargs -0 sha256sum; }
changed_files() { join -j2 <(sort -k2 /tmp/before) <(sort -k2 /tmp/after) | awk "\$2!=\$3{print \$1}"; }
sums > /tmp/before; ls /etc > /tmp/etc-before

echo "== 1. plain Arch system: package installed as a dependency, no marker"
pacman -Udd --noconfirm "$PKG" >/tmp/p1.log 2>&1 || { cat /tmp/p1.log; exit 1; }
sums > /tmp/after
chk "no file that existed before changed" "[ -z \"\$(changed_files)\" ]"
chk "grub-mkconfig did not run" "[ ! -e /tmp/grub-mkconfig.log ]"
chk "no SDDM configuration" "[ ! -e /etc/sddm.conf.d ]"
chk "no systemd watchdog drop-in" "[ ! -e /etc/systemd/system.conf.d/50-sunshine-watchdog.conf ]"
chk "os-release still Arch" "grep -qx ID=arch /usr/lib/os-release"
chk "no marker written" "[ ! -e /var/lib/sunshine/flavor ]"
chk "templates are shipped" "[ -f /usr/share/sunshine/adopt/etc/sddm.conf.d/10-sunshine.conf ]"
chk "grub.d scripts print nothing" "[ -z \"\$(sh /etc/grub.d/11_sunshine_modes; sh /etc/grub.d/90_sunshine_power; sh /etc/grub.d/42_nixos)\" ]"

echo "== 2. the system is adopted: marker present, package updated"
mkdir -p /var/lib/sunshine; echo sirius > /var/lib/sunshine/flavor
pacman -Udd --noconfirm "$PKG" >/tmp/p2.log 2>&1 || { cat /tmp/p2.log; exit 1; }
chk "grub-mkconfig ran" "grep -q grub.cfg /tmp/grub-mkconfig.log"
chk "identity applied (Sirius)" "grep -q VARIANT_ID=sirius /usr/lib/os-release && grep -qx ID=sunshineos /usr/lib/os-release"
chk "SDDM theme drop-in installed" "grep -q Current=sunshine-sunrise /etc/sddm.conf.d/10-sunshine.conf"
chk "SDDM session list installed" "[ -f /etc/sddm.conf.d/20-sunshine-sessions.conf ]"
chk "watchdog drop-in installed" "[ -f /etc/systemd/system.conf.d/50-sunshine-watchdog.conf ]"
chk "boot menu script prints entries" "sh /etc/grub.d/90_sunshine_power | grep -q \"menuentry .Power off\""

echo "== 3. an older Sunshine system: os-release says Sunshine, no flavor file"
rm -f /var/lib/sunshine/flavor /tmp/grub-mkconfig.log; rm -rf /etc/sddm.conf.d
pacman -Udd --noconfirm "$PKG" >/tmp/p3.log 2>&1 || { cat /tmp/p3.log; exit 1; }
chk "adopted by the upgrade scriptlet" "[ -s /var/lib/sunshine/flavor ]"
chk "login drop-ins are back" "[ -f /etc/sddm.conf.d/10-sunshine.conf ]"
chk "boot menu regenerated" "[ -s /tmp/grub-mkconfig.log ]"
echo "$pass passed, $fail failed"; [ "$fail" = 0 ]
'
