#!/usr/bin/env bash
# The GRUB half of sunshine-bootguard in a real GRUB interpreter (grub-emu on a FAT image file; no VM, no block devices).
#   docker run --rm -v "$PWD":/src:ro debian:trixie bash -c 'apt-get update -qq; apt-get install -y -qq grub-emu grub-common dosfstools mtools >/dev/null; /src/test/bootguard-grub.sh'
G=$(cd "$(dirname "$0")/.." && pwd)/overlay/system/usr/local/bin/sunshine-bootguard
pass=0; fail=0
check() { local n=$1; shift; if "$@"; then pass=$((pass+1)); else fail=$((fail+1)); echo "FAIL: $n"; echo "$out" | sed 's/^/    /'; grub-editenv now list; fi; }
W=$(mktemp -d); cd "$W" || exit 1; mkdir bin /tmp/boot-emu
printf '#!/bin/sh\ncase "$*" in *efi) echo AAAA-BBBB;; *) echo 1111;; esac\n' > bin/findmnt; chmod +x bin/findmnt
truncate -s 20M esp.img; mkfs.vfat esp.img >/dev/null; mmd -i esp.img ::sunshine; echo "(hd0) $W/esp.img" > map
snippet=$(PATH=$W/bin:$PATH SUNSHINE_ROOT=$W "$G" grub-snippet |
  sed -e 's/^search .*sun_esp.*/set sun_esp=hd0/' -e 's/^ *search .*--set=root.*/true/' -e 's/^ *linux \$/show KERNEL $/' -e 's/^ *initrd \$.*/show INITRD $sun_initrd\nhalt/')
cfg() { # default entry
  cat > /tmp/boot-emu/grub.cfg <<C
function load_video { echo ORIGINAL; }
function show { echo "\$1 \$# [\$2] [\$3] [\$4]"; }
set default='$1'
set timeout=0
$snippet
menuentry Linux --id linux { load_video; echo "BOOTED current \$sun_state"; halt; }
submenu Advanced --id adv { menuentry Other --id other { load_video; echo "BOOTED other \$sun_state"; halt; } }
menuentry Windows --id win { echo "BOOTED windows"; halt; }
C
}
boot() { cfg "${1:-linux}"; out=$(TERM=dumb timeout 30 grub-emu -m "$W/map" -d /tmp/boot-emu 2>&1 | tr '\r' '\n' | sed 's/\x1b\[[0-9;?]*[A-Za-z]//g' | tr -s ' \n' ' '); mcopy -n -o -i esp.img ::sunshine/bootstate now; }
st() { grub-editenv now list | grep -qx "sun_state=$1"; }
said() { grep -aq -- "$1" <<<"$out"; }
arm() { rm -f env; grub-editenv env create; grub-editenv env set sun_state=armed sun_kernel=/@sunshine-rollback/boot/vmlinuz-linux \
  "sun_initrd=/@sunshine-rollback/boot/amd-ucode.img /@sunshine-rollback/boot/initramfs-linux.img" "sun_cmdline=root=UUID=1111 rootflags=subvol=@sunshine-rollback sunshine.rollback=1"; mcopy -o -i esp.img env ::sunshine/bootstate; }

arm; boot win; check "Windows boots are not counted" st armed
boot; check "boot 1 starts the current system" said "BOOTED current"; check "boot 1 counted" st try1
boot 'adv>other'; check "submenu entry counted" st try2
boot; check "boot 3 still the current system" said "BOOTED current"; check "boot 3 counted" st try3
boot; check "boot 4 starts the copy" said "KERNEL 5 \[/@sunshine-rollback/boot/vmlinuz-linux\] \[root=UUID=1111\] \[rootflags=subvol=@sunshine-rollback\]"
check "initrd words split" said "INITRD 3 \[/@sunshine-rollback/boot/amd-ucode.img\] \[/@sunshine-rollback/boot/initramfs-linux.img\]"; check "state rollback saved" st rollback
boot; check "stays on the copy until Linux clears it" said "KERNEL"
grub-editenv env set sun_state=good; mcopy -o -i esp.img env ::sunshine/bootstate; boot; check "good: current system" said "BOOTED current good"; check "good is not counted" st good
mdel -i esp.img ::sunshine/bootstate; cfg linux; out=$(TERM=dumb timeout 30 grub-emu -m "$W/map" -d /tmp/boot-emu 2>&1); check "no state file: normal boot" said "BOOTED current"
echo "bootguard-grub: $pass passed, $fail failed"; [ $fail = 0 ]
