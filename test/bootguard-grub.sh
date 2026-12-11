#!/usr/bin/env bash
# The GRUB half of sunshine-bootguard in a real GRUB interpreter. Two backends, both on a FAT image file
# (no block devices, no root):
#   grub-emu  used when it is installed (the docker run below).
#   qemu      used when grub-emu is missing: a UEFI GRUB (grub-mkstandalone, x86_64-efi) is booted by OVMF in QEMU.
#             The image is a whole-disk FAT volume with the serial number AAAA-BBBB, so the snippet's own
#             "search --fs-uuid" line runs unchanged. The config is copied onto the image for every boot, GRUB
#             prints on the serial console, `halt` powers the VM off, and the state file is read back with mcopy.
#             Needs qemu-system-x86_64, OVMF (BOOTGUARD_OVMF_DIR, default /usr/share/edk2/x64), grub-mkstandalone
#             with /usr/lib/grub/x86_64-efi, grub-editenv, mkfs.vfat and mtools. Skips (exit 0) when one is missing.
#   docker run --rm -v "$PWD":/src:ro debian:trixie bash -c 'apt-get update -qq; apt-get install -y -qq grub-emu grub-common dosfstools mtools >/dev/null; /src/test/bootguard-grub.sh'
G=$(cd "$(dirname "$0")/.." && pwd)/overlay/system/usr/local/bin/sunshine-bootguard
pass=0; fail=0
check() { local n=$1; shift; if "$@"; then pass=$((pass+1)); else fail=$((fail+1)); echo "FAIL: $n"; echo "$out" | sed 's/^/    /'; grub-editenv now list; fi; }
skip() { echo "bootguard-grub: skipped: $*"; exit 0; }
OVMF=${BOOTGUARD_OVMF_DIR:-/usr/share/edk2/x64}
GRUBLIB=${BOOTGUARD_GRUB_EFI_DIR:-/usr/lib/grub/x86_64-efi}
if command -v grub-emu >/dev/null; then backend=emu; else backend=qemu; fi
need="grub-editenv mkfs.vfat mcopy mmd mdel truncate timeout"; [ $backend = qemu ] && need="$need qemu-system-x86_64 grub-mkstandalone"
for c in $need; do command -v "$c" >/dev/null || skip "$c is missing"; done
if [ $backend = qemu ]; then
  [ -r "$OVMF/OVMF_CODE.4m.fd" ] && [ -r "$OVMF/OVMF_VARS.4m.fd" ] || skip "OVMF is missing in $OVMF"
  [ -d "$GRUBLIB" ] || skip "$GRUBLIB is missing"
fi
W=$(mktemp -d); trap 'rm -rf "$W"' EXIT; cd "$W" || exit 1; mkdir bin
[ $backend = emu ] && mkdir -p /tmp/boot-emu
printf '#!/bin/sh\ncase "$*" in *efi) echo AAAA-BBBB;; *) echo 1111;; esac\n' > bin/findmnt; chmod +x bin/findmnt
truncate -s 20M esp.img; mkfs.vfat -i AAAABBBB esp.img >/dev/null; mmd -i esp.img ::sunshine; echo "(hd0) $W/esp.img" > map
snippet=$(PATH=$W/bin:$PATH SUNSHINE_ROOT=$W "$G" grub-snippet)
if [ $backend = emu ]; then # grub-emu has no firmware disks: point the ESP search at hd0
  snippet=$(sed -e 's/^search .*sun_esp.*/set sun_esp=hd0/' <<<"$snippet"); fi
snippet=$(sed -e 's/^ *search .*--set=root.*/true/' -e 's/^ *linux \$/show KERNEL $/' -e 's/^ *initrd \$.*/show INITRD $sun_initrd\nhalt/' <<<"$snippet")
cfg() { # default entry
  cat > cfg.out <<C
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
if [ $backend = emu ]; then
  run_grub() { cp cfg.out /tmp/boot-emu/grub.cfg; out=$(TERM=dumb timeout 30 grub-emu -m "$W/map" -d /tmp/boot-emu 2>&1 | tr '\r' '\n' | sed 's/\x1b\[[0-9;?]*[A-Za-z]//g' | tr -s ' \n' ' '); }
else
  # Standalone UEFI GRUB: serial console, then the config from the image. Only this binary is built, once.
  cat > embedded.cfg <<'C'
serial --unit=0 --speed=115200
terminal_input serial
terminal_output serial
search --no-floppy --file --set=sun_test /boot-test.cfg
configfile ($sun_test)/boot-test.cfg
echo "embedded: no test config"
halt
C
  grub-mkstandalone -O x86_64-efi -d "$GRUBLIB" -o BOOTX64.EFI "boot/grub/grub.cfg=embedded.cfg" \
    --modules="normal configfile echo halt reboot test regexp search search_fs_file search_fs_uuid loadenv fat part_gpt part_msdos serial terminal gzio btrfs all_video" >/dev/null 2>&1 \
    || { echo "bootguard-grub: grub-mkstandalone failed"; exit 1; }
  mmd -i esp.img ::EFI ::EFI/BOOT && mcopy -i esp.img BOOTX64.EFI ::EFI/BOOT/BOOTX64.EFI || exit 1
  cp "$OVMF/OVMF_VARS.4m.fd" vars.fd
  accel=tcg; [ -w /dev/kvm ] && accel=kvm
  run_grub() {
    mcopy -o -i esp.img cfg.out ::boot-test.cfg
    # GRUB's serial terminal wraps long lines at a word boundary and drops the space, so a line end counts as a space
    out=$(timeout 90 qemu-system-x86_64 -machine q35,accel=$accel -cpu max -m 512 -display none -monitor none -no-reboot \
      -chardev stdio,id=con,signal=off -serial chardev:con \
      -drive if=pflash,format=raw,unit=0,readonly=on,file="$OVMF/OVMF_CODE.4m.fd" -drive if=pflash,format=raw,unit=1,file=vars.fd \
      -drive file=esp.img,format=raw,if=virtio </dev/null 2>&1 | sed 's/\x1b\[[0-9;?]*[A-Za-z]//g' | tr '\r' '\n' | tr -s ' \n' ' ')
  }
fi
boot() { cfg "${1:-linux}"; run_grub; mcopy -n -o -i esp.img ::sunshine/bootstate now; }
st() { grub-editenv now list | grep -qx "sun_state=$1"; }
said() { grep -aq -- "$1" <<<"$out"; }
arm() { rm -f env; grub-editenv env create; grub-editenv env set sun_state=armed sun_kernel=/@sunshine-rollback/boot/vmlinuz-linux \
  "sun_initrd=/@sunshine-rollback/boot/amd-ucode.img /@sunshine-rollback/boot/initramfs-linux.img" "sun_cmdline=root=UUID=1111 rootflags=subvol=@sunshine-rollback sunshine.rollback=1"; mcopy -o -i esp.img env ::sunshine/bootstate; }
start=$SECONDS
echo "bootguard-grub: backend $backend"

arm; boot win; check "Windows boots are not counted" st armed
boot; check "boot 1 starts the current system" said "BOOTED current"; check "boot 1 counted" st try1
check "boot 1 is already counted when the system would start (nothing ran to clear it)" said "BOOTED current try1"
boot 'adv>other'; check "submenu entry counted" st try2
boot; check "boot 3 still the current system" said "BOOTED current"; check "boot 3 counted" st try3
boot; check "boot 4 starts the copy" said "KERNEL 5 \[/@sunshine-rollback/boot/vmlinuz-linux\] \[root=UUID=1111\] \[rootflags=subvol=@sunshine-rollback\]"
check "initrd words split" said "INITRD 3 \[/@sunshine-rollback/boot/amd-ucode.img\] \[/@sunshine-rollback/boot/initramfs-linux.img\]"; check "state rollback saved" st rollback
boot; check "stays on the copy until Linux clears it" said "KERNEL"
grub-editenv env set sun_state=good; mcopy -o -i esp.img env ::sunshine/bootstate; boot; check "good: current system" said "BOOTED current good"; check "good is not counted" st good
for i in 1 2 3 4 5; do boot; done; check "a good system is never rolled back by repeated boots" st good; check "and still starts the current system" said "BOOTED current good"
mdel -i esp.img ::sunshine/bootstate; cfg linux; run_grub; check "no state file: normal boot" said "BOOTED current"
echo "bootguard-grub: $pass passed, $fail failed ($((SECONDS-start))s, $backend)"; [ $fail = 0 ]
