#!/usr/bin/env bash
# Runs once inside the container before a scenario: builds the packages (from the staged tree in /stage), a local repo [qa] and installs the base state.
set -euo pipefail
R=/repo; mkdir -p $R /tmp/t
T=/work/test/fault
mk() { bash "$T/mkpkg.sh" "$@"; }
mk sunshine-base 0.9.9 /stage/base $R
mk sunshine-health 1.0.0 /stage/health $R
mk sunshine-boot-rebuild 1.0 /stage/bootrebuild $R
mk sunshine-update 1.0.0 /stage/update $R
# a kernel package: image in /boot and modules, so "reinstall the kernel" has something real to reinstall (no real kernel: the image is a marker file)
k=/tmp/t/k; mkdir -p $k/boot $k/usr/lib/modules/7.0.0-qa-1; echo "kernel-7.0.0-qa" > $k/boot/vmlinuz-linux; echo "kernel-7.0.0-qa" > $k/usr/lib/modules/7.0.0-qa-1/vmlinuz
echo linux > $k/usr/lib/modules/7.0.0-qa-1/pkgbase
mk linux 7.0.0 $k $R
# a pair for the partial-upgrade scenario: v1 and v2 of lib and app
for v in 1 2; do l=/tmp/t/lib$v; mkdir -p $l/usr/lib; echo "lib v$v" > $l/usr/lib/qa-lib.txt; mk qa-lib $v.0 $l $R
  a=/tmp/t/app$v; mkdir -p $a/usr/bin; printf '#!/bin/sh\necho app v%s\n' $v > $a/usr/bin/qa-app; chmod +x $a/usr/bin/qa-app; if [ $v = 1 ]; then dep="qa-lib<2.0"; else dep="qa-lib>=2.0"; fi; mk qa-app $v.0 $a $R "$dep"; done
repo-add -q $R/qa.db.tar.gz $R/*.pkg.tar.zst
cat > /etc/pacman.conf <<C
[options]
HoldPkg = pacman glibc
Architecture = auto
SigLevel = Never
[qa]
Server = file:///repo
C
echo 'Server = file:///repo' > /etc/pacman.d/mirrorlist
# initial system: base packages from the cache, so reinstalling from the cache is possible
mkdir -p /var/cache/pacman/pkg; cp $R/*.pkg.tar.zst /var/cache/pacman/pkg/
pacman -Sy --noconfirm --needed sunshine-base sunshine-health sunshine-boot-rebuild sunshine-update linux >/dev/null && pacman -U --noconfirm $R/qa-lib-1.0-1-any.pkg.tar.zst $R/qa-app-1.0-1-any.pkg.tar.zst >/dev/null
# the stub of mkinitcpio: writes a marker image per kernel; the harness cannot build real images without a real kernel
cat > /usr/bin/mkinitcpio <<'C'
#!/bin/sh
echo "mkinitcpio $*" >> /tmp/mkinitcpio.calls
[ -n "${QA_MKINITCPIO_FAIL:-}" ] && [ -f /tmp/qa-mkinitcpio-fail ] && { echo "mkinitcpio: failed (injected)" >&2; exit 1; }
[ -f /boot/vmlinuz-linux ] || { echo "==> ERROR: no kernel image" >&2; exit 1; }
echo "initramfs-qa" > /boot/initramfs-linux.img; echo "initramfs-qa" > /boot/initramfs-linux-fallback.img; exit 0
C
chmod +x /usr/bin/mkinitcpio
echo "initramfs-qa" > /boot/initramfs-linux.img; echo "initramfs-qa" > /boot/initramfs-linux-fallback.img
mkdir -p /var/lib/sunshine/care/journal

# the tools treat a container as 'no real system' (health: not applicable); the harness plays an installed system
rm -f /.dockerenv /run/.containerenv
