#!/usr/bin/env bash
# sunshine-bootguard end to end in a QEMU UEFI VM: real GRUB (standalone EFI image) counting boots, the host kernel, a real
# mkinitcpio initramfs with the guard hook, a real btrfs root with the subvolumes @ (and a nested one), @log and the
# @sunshine-rollback made by the real `arm` inside the VM. The real tool runs there: enable, arm, confirm, deadline, commit and
# finish_swap. Everything is built as plain files (GPT disk image, mkfs.btrfs --rootdir, mkfs.vfat + mcopy): no root, no mounts.
#
# What is real: GRUB, its grub.cfg (header + normal entry + the output of `sunshine-bootguard grub-snippet`, written inside the VM
# by the stub grub-mkconfig that `enable` and finish_swap call), the kernel, mkinitcpio's init and base hook, the hook text taken from
# the tool, bash/coreutils/util-linux/btrfs/grub-editenv/kmod copied from the host, GRUB's save_env on the ESP, btrfs snapshots and
# `mv --exchange`.
# What is not (the same in every scenario): there is no systemd, so /sbin/init is a bash script; systemctl, systemd-detect-virt,
# shutdown, grub-install, grub-mkconfig and grub-script-check are stubs (grub-mkconfig does write the cfg; the others only log;
# shutdown -r +1 restarts at once).
# Shortened for the test only (never in the tool, never in the overlay): in the initramfs hook text `wait` 120 -> 5 and `limit`
# 300 -> 10 (sed on the extracted copy); SUNSHINE_BOOTGUARD_DEADLINE (900 -> 15) and SUNSHINE_BOOTGUARD_STEP (5 -> 1) for the
# deadline command; the 45 s the confirm unit sleeps before `confirm` -> 3 s in the test init.
#
# Needs a prepared dir (BOOTGUARD_QEMU_SRC, as for bootguard-qemu.sh) with mkinitcpio/ and busybox-1.36.1/. Skips (exit 0) when
# something is missing. Temp files go to ${TMPDIR:-/tmp}; about 1.5 GB of sparse images.
set -u
here=$(cd "$(dirname "$0")" && pwd); top=$(dirname "$here")
G=${SUNSHINE_BOOTGUARD:-$top/overlay/system/usr/local/bin/sunshine-bootguard}
SRC=${BOOTGUARD_QEMU_SRC:-/tmp/tmp.NZWleBbLVq}
KERNEL=${BOOTGUARD_QEMU_KERNEL:-/boot/vmlinuz-linux-zen}
OVMF_CODE=${BOOTGUARD_OVMF_CODE:-/usr/share/edk2/x64/OVMF_CODE.4m.fd}
OVMF_VARS=${BOOTGUARD_OVMF_VARS:-/usr/share/edk2/x64/OVMF_VARS.4m.fd}
GRUB_DIR=${BOOTGUARD_GRUB_DIR:-/usr/lib/grub/x86_64-efi}
WAIT=5; LIMIT=10; OK_WAIT=3; DEADLINE=15
VM_LIMIT=${BOOTGUARD_VM_LIMIT:-300}
ESP_UUID=ABCD-1234; ESP_ID=ABCD1234; BTRFS_UUID=4a7b1c2d-0e5f-4a6b-8c7d-0123456789ab
ESP_MIB=100; BTRFS_MIB=512
pass=0; fail=0
check() { local n=$1; shift; if "$@"; then pass=$((pass+1)); echo "ok:   $n"; else fail=$((fail+1)); echo "FAIL: $n"; fi; }
skip() { echo "bootguard-vm: skipped: $*"; exit 0; }

for c in qemu-system-x86_64 mkfs.btrfs btrfs mkfs.vfat mcopy mmd sfdisk grub-mkstandalone grub-editenv bsdtar timeout mkfifo dd ldd depmod file gcc make; do
  command -v "$c" >/dev/null || skip "$c is missing"
done
[ -w /dev/kvm ] || skip "/dev/kvm is not writable"
for f in "$KERNEL" "$OVMF_CODE" "$OVMF_VARS" "$G"; do [ -r "$f" ] || skip "$f is not readable"; done
[ -d "$GRUB_DIR" ] || skip "$GRUB_DIR is missing"
[ -f "$SRC/mkinitcpio/mkinitcpio" ] && [ -f "$SRC/mkinitcpio/init" ] || skip "$SRC/mkinitcpio is missing"
[ -f "$SRC/busybox-1.36.1/Makefile" ] || skip "$SRC/busybox-1.36.1 is missing"
KVER=$(file -b "$KERNEL" | sed -n 's/.*version \([^ ]*\).*/\1/p')
[ -n "$KVER" ] && [ -d "/usr/lib/modules/$KVER/kernel/fs/fat" ] || skip "no modules for the kernel ($KVER): the vfat module is needed for the EFI partition"

T=$(mktemp -d "${TMPDIR:-/tmp}/bootguard-vm.XXXXXX") || exit 1
vmpid=''
cleanup() {
  [ -z "$vmpid" ] || kill "$vmpid" 2>/dev/null
  if [ -n "${BOOTGUARD_VM_KEEP:-}" ]; then echo "kept: $T"; else rm -rf -- "$T"; fi
}
trap cleanup EXIT
umask 022
start_all=$SECONDS

BB=$SRC/busybox-1.36.1/busybox
if ! [ -x "$BB" ] || ldd "$BB" >/dev/null 2>&1; then
  # the Arch config does not build against current kernel headers while the tc applet is on; tc is not needed here
  sed -i 's/^CONFIG_TC=y/# CONFIG_TC is not set/; /^CONFIG_FEATURE_TC_INGRESS=/d' "$SRC/busybox-1.36.1/.config"
  yes '' | make -C "$SRC/busybox-1.36.1" CC=gcc oldconfig >/dev/null 2>&1
  make -C "$SRC/busybox-1.36.1" CC=gcc -j"$(nproc)" >"$T/busybox-build.log" 2>&1 || tail -20 "$T/busybox-build.log"
fi
[ -x "$BB" ] && ! ldd "$BB" >/dev/null 2>&1 || skip "no static busybox"
echo "busybox:    $("$BB" 2>&1 | head -1)"
echo "mkinitcpio: git $(git -C "$SRC/mkinitcpio" log -1 --format='%h %cs' 2>/dev/null)"
echo "kernel:     $KERNEL ($KVER)"
echo "grub:       $(grub-mkstandalone --version)"
echo "btrfs:      $(btrfs --version | head -1), qemu $(qemu-system-x86_64 -version | head -1)"

# ---- initramfs images: mkinitcpio's own init and base hook, the guard hook text from the tool, a stub grub-editenv that reports the state
L=$T/lib; mkdir -p "$L/hooks" "$L/install" "$T/stub" "$T/etc/initcpio/hooks" "$T/etc/initcpio/install" "$T/etc/mkinitcpio.conf.d" "$T/irroot/lib/modules/test-kernel"
M=$SRC/mkinitcpio
cp "$M/mkinitcpio" "$M/functions" "$M/init" "$M/init_functions" "$L/"
cp "$M"/hooks/* "$L/hooks/"; cp "$M"/install/* "$L/install/"
sed -i "s|/usr/lib/initcpio/busybox|$BB|g" "$L/install/base"
for f in "$L/mkinitcpio" "$L"/install/* "$L"/hooks/*; do
  [ -f "$f" ] && sed -i -e "s|@VERSION@|test|g" -e "s|@BINDIR@|$T/stub:/usr/bin|g" -e "s|@SYSCONFDIR@|$T/etc|g" \
    -e "s|@INITCPIO_SYSCONFDIR@|$T/etc/initcpio|g" -e "s|@INITCPIO_LIBDIR@|$L|g" \
    -e "s|@UDEVD_PATH@|/usr/bin/true|g" -e "s|@TMPFILES_PATH@||g" -e "s|@VCONSOLE_CONF@|$T/etc/vconsole.conf|g" "$f"
done
chmod 755 "$L/mkinitcpio" "$L/init" "$L/init_functions"
awk "/^BUILDFILE\$/{f=0} f{print} /<<'BUILDFILE'/{f=1}" "$G" > "$T/hook-install.orig"
awk "/^RUNFILE\$/{f=0} f{print} /<<'RUNFILE'/{f=1}" "$G" > "$T/hook-run.orig"
cp "$T/hook-install.orig" "$T/etc/initcpio/install/sunshine-bootguard"
sed -e "s/local wait=120 /local wait=$WAIT /" -e "s/local limit=300 /local limit=$LIMIT /" "$T/hook-run.orig" > "$T/etc/initcpio/hooks/sunshine-bootguard"
sed -n "s/.*printf '%s\\\\n' '\\(HOOKS+=(sunshine-bootguard)\\)'.*/\\1/p" "$G" > "$T/etc/mkinitcpio.conf.d/zz-sunshine-bootguard.conf"
cat > "$T/stub/grub-editenv" <<'S'
#!/bin/sh
[ "$1" = /boot/efi/sunshine/bootstate ] && [ "$2" = list ] || exit 1
[ -z "$BOOTGUARD_FAKE_STATE" ] || echo "sun_state=$BOOTGUARD_FAKE_STATE"
S
chmod 755 "$T/stub/grub-editenv"
# a hook that never returns: the early watchdog of the guard hook has to end this start
mkdir -p "$T/hd2"
printf '%s\n' '#!/usr/bin/ash' 'run_hook() {' '    echo VM-INITRAMFS-HANG-RUNNING' '    sleep 1000' '}' > "$T/etc/initcpio/hooks/hanghook"
printf '%s\n' 'build() {' '    add_runscript' '}' > "$T/etc/initcpio/install/hanghook"
# mkimg OUT STATE [HOOK ...]: an initramfs made while grub-editenv reports sun_state=STATE (empty: no state)
mkimg() {
  local out=$1 state=$2; shift 2
  local c=$T/etc/$(basename "$out").conf
  mkdir -p "$c.d"; cp "$T/etc/mkinitcpio.conf.d/zz-sunshine-bootguard.conf" "$c.d/"
  printf '%s\n' "HOOKS=(base $*)" 'COMPRESSION=gzip' > "$c"
  BOOTGUARD_FAKE_STATE=$state MKINITCPIO_LIBRARY=$L MKINITCPIO_CONF=$c \
    MKINITCPIO_HOOKS=$T/etc/initcpio/hooks:$L/hooks MKINITCPIO_INSTALL=$T/etc/initcpio/install:$L/install \
    "$L/mkinitcpio" -k test-kernel -r "$T/irroot" -g "$out" >"$out.build" 2>&1
}
inimg() { bsdtar -tf "$1" 2>/dev/null | grep -qx '\(\./\)\?hooks/sunshine-bootguard'; }
mkimg "$T/initramfs-good.img" good
mkimg "$T/initramfs-armed.img" armed
mkimg "$T/initramfs-hang.img" armed hanghook
check "initramfs built while the state is good has no guard hook" bash -c '! bsdtar -tf "$1" 2>/dev/null | grep -qx "\(\./\)\?hooks/sunshine-bootguard"' _ "$T/initramfs-good.img"
check "initramfs built while armed has the guard hook (wait $WAIT, limit $LIMIT)" bash -c 'bsdtar -xOf "$1" hooks/sunshine-bootguard | grep -q "local wait=$2 " && bsdtar -xOf "$1" hooks/sunshine-bootguard | grep -q "local limit=$3 "' _ "$T/initramfs-armed.img" "$WAIT" "$LIMIT"
check "hang initramfs has the guard hook and the hanging hook" bash -c 'bsdtar -tf "$1" | grep -q hooks/hanghook && bsdtar -tf "$1" | grep -qx "\(\./\)\?hooks/sunshine-bootguard"' _ "$T/initramfs-hang.img"
if ! [ -s "$T/initramfs-armed.img" ] || ! inimg "$T/initramfs-armed.img" || ! [ -s "$T/initramfs-good.img" ] || ! [ -s "$T/initramfs-hang.img" ]; then
  sed 's/^/    /' "$T"/initramfs-*.img.build; echo "bootguard-vm: $pass passed, $fail failed"; exit 1
fi

# ---- the root tree of the system (a usr-merged layout; every binary is a host binary with its libraries)
R=$T/tree/@
mkdir -p "$R"/usr/{bin,lib,local/bin,share/vmtest} "$R"/{etc/grub.d,boot/efi,boot/grub,proc,sys,dev,run,tmp,mnt,var/log,var/lib,var/cache,.snapshots/1} "$R/root"
ln -s usr/bin "$R/bin"; ln -s usr/bin "$R/sbin"; ln -s usr/lib "$R/lib"; ln -s usr/lib "$R/lib64"; ln -s lib "$R/usr/lib64"; ln -s bin "$R/usr/sbin"
addbin() {
  local n=$1 p l
  p=$(command -v "$n") || { echo "bootguard-vm: host binary $n is missing"; exit 1; }
  cp -L "$p" "$R/usr/bin/$n"
  for l in $(ldd "$p" 2>/dev/null | grep -o '/[^ ]*'); do [ -e "$R/usr/lib/$(basename "$l")" ] || cp -L "$l" "$R/usr/lib/$(basename "$l")"; done
}
for b in bash env cat chmod cmp cut date dirname basename head tail id ln ls mkdir mv cp rm rmdir sleep sync touch tr uname stat grep sed awk wc sort mktemp tee readlink md5sum \
         mount umount findmnt mountpoint blkid btrfs grub-editenv modprobe lsmod; do addbin "$b"; done
cp "$BB" "$R/usr/bin/busybox"
ln -s bash "$R/usr/bin/sh"
cp "$G" "$R/usr/local/bin/sunshine-bootguard"; chmod 755 "$R/usr/local/bin/sunshine-bootguard"
# kernel, ucode and initramfs the way Arch lays them out; the modules the vfat mount needs, with a real modules.dep
cp "$KERNEL" "$R/boot/$(basename "$KERNEL")"
[ ! -r /boot/amd-ucode.img ] || cp /boot/amd-ucode.img "$R/boot/amd-ucode.img"
cp "$T/initramfs-good.img" "$R/boot/initramfs-linux-zen.img"
cp "$T/initramfs-armed.img" "$R/usr/share/vmtest/initramfs-armed.img"; cp "$T/initramfs-hang.img" "$R/usr/share/vmtest/initramfs-hang.img"
mkdir -p "$R/usr/lib/modules/$KVER/kernel/fs/fat"
cp /usr/lib/modules/"$KVER"/kernel/fs/fat/{fat,vfat}.ko.zst "$R/usr/lib/modules/$KVER/kernel/fs/fat/"
cp /usr/lib/modules/"$KVER"/modules.{builtin,builtin.modinfo,order} "$R/usr/lib/modules/$KVER/" 2>/dev/null
depmod -b "$R" "$KVER" 2>"$T/depmod.log"
check "modules.dep knows vfat -> fat" grep -q 'fat/vfat.ko.zst: .*fat/fat.ko.zst' "$R/usr/lib/modules/$KVER/modules.dep"
echo old-good-system > "$R/etc/version"; echo prep > "$R/etc/scenario"; echo one > "$R/.snapshots/1/info"
printf 'OK_WAIT=%s\nDEADLINE=%s\n' "$OK_WAIT" "$DEADLINE" > "$R/etc/vmtest.conf"
printf '%s\n' "UUID=$BTRFS_UUID / btrfs rw,noatime,subvol=/@ 0 0" "UUID=$BTRFS_UUID /var/log btrfs rw,noatime,subvol=/@log 0 0" \
  "UUID=$ESP_UUID /boot/efi vfat rw,noatime 0 2" > "$R/etc/fstab"
mkdir -p "$T/tree/@log"; : > "$T/tree/@log/.keep"
# stubs (see the header)
cat > "$R/usr/bin/vmstub" <<'S'
#!/usr/bin/bash
# one script for the stubbed tools, called through links named after them
n=${0##*/}
echo "$n $*" >> /var/log/vmtest-stubs.log
case $n in
  systemctl)
    case $1 in
      reboot) sync; /usr/bin/busybox reboot -f ;;
      is-failed|is-enabled|is-active) exit 1 ;;
    esac ;;
  shutdown) sync; /usr/bin/busybox reboot -f ;;
  systemd-detect-virt) exit 1 ;;
  grub-mkconfig)
    [ "$1" = -o ] || exit 1
    { cat /usr/share/vmtest/00_header.cfg /usr/share/vmtest/10_linux.cfg
      for f in /etc/grub.d/[0-9]*; do [ -x "$f" ] && "$f"; done; } > "$2" ;;
esac
exit 0
S
chmod 755 "$R/usr/bin/vmstub"
for n in systemctl systemd-detect-virt shutdown grub-install grub-mkconfig grub-script-check; do ln -s vmstub "$R/usr/bin/$n"; done
cat > "$R/usr/share/vmtest/00_header.cfg" <<'C'
serial --unit=0 --speed=115200
terminal_input serial
terminal_output serial
set default=0
set timeout=0
function load_video {
  insmod all_video
}
C
cat > "$R/usr/share/vmtest/10_linux.cfg" <<C
menuentry 'Sunshine OS' --class arch --id sunshine-os {
	load_video
	insmod gzio
	insmod part_gpt
	insmod btrfs
	search --no-floppy --fs-uuid --set=root $BTRFS_UUID
	echo "VMGRUB: starting @ (sun_state=\$sun_state)"
	linux /@/boot/$(basename "$KERNEL") root=UUID=$BTRFS_UUID rw rootflags=subvol=@ console=ttyS0,115200 panic=30 loglevel=4
	initrd $( [ -f "$R/boot/amd-ucode.img" ] && echo /@/boot/amd-ucode.img ) /@/boot/initramfs-linux-zen.img
}
C
# the menu the system has before the guard is switched on (enable rebuilds it through the stub)
cat "$R/usr/share/vmtest/00_header.cfg" "$R/usr/share/vmtest/10_linux.cfg" > "$R/boot/grub/grub.cfg"

cat > "$R/usr/bin/init" <<'INIT'
#!/usr/bin/bash
# PID 1 of the test system. Prints "VM: ..." lines to the serial console; the host driver reads them.
export PATH=/usr/local/bin:/usr/bin
mountpoint -q /proc || mount -t proc proc /proc
mountpoint -q /sys || mount -t sysfs sysfs /sys
mountpoint -q /dev || mount -t devtmpfs devtmpfs /dev
mountpoint -q /run || mount -t tmpfs tmpfs /run
. /etc/vmtest.conf
ESP=/boot/efi; ST=$ESP/sunshine/bootstate; V=$ESP/vmtest
modprobe vfat || echo "VM: ERROR modprobe vfat failed"
mount -t vfat -o rw,noatime /dev/vda1 $ESP || echo "VM: ERROR cannot mount the EFI partition"
mount -o subvol=@log /dev/vda2 /var/log || echo "VM: ERROR cannot mount @log"
mkdir -p $V
getstate() { grub-editenv $ST list 2>/dev/null | sed -n 's/^sun_state=//p'; }
bye() { sync; /usr/bin/busybox "$1" -f; sleep 30; }
facts() {
  echo "VM: FACTS $1"
  echo "VM: FACT state=$(getstate)"
  echo "VM: FACT env: $(grub-editenv $ST list 2>&1 | cut -c1-90 | tr '\n' '|')"
  echo "VM: FACT running_fsroot=$(findmnt -no FSROOT /)"
  mkdir -p /run/vmtop; mountpoint -q /run/vmtop || mount -o subvolid=5 /dev/vda2 /run/vmtop
  btrfs subvolume list /run/vmtop | sed 's/^/VM: FACT subvol: /'
  local v
  for v in @ @sunshine-failed @sunshine-rollback; do
    if [ -d /run/vmtop/$v ]; then
      echo "VM: FACT $v: exists version=$(cat /run/vmtop/$v/etc/version 2>/dev/null) init=$([ -e /run/vmtop/$v/usr/bin/init ] && echo present || echo missing) nested=$([ -e /run/vmtop/$v/.snapshots/1/info ] && echo present || echo absent)"
    else
      echo "VM: FACT $v: absent"
    fi
  done
  echo "VM: FACT notice=$(cat /var/lib/sunshine/rollback-notice 2>&1)"
  echo "VM: FACT mark=$([ -e /etc/sunshine/bootguard-restored ] && echo present || echo absent)"
  sed 's/^/VM: FACT log: /' /var/log/sunshine-bootguard.log 2>/dev/null
  sed 's/^/VM: FACT stub: /' /var/log/vmtest-stubs.log 2>/dev/null
  umount /run/vmtop
}
prep() {
  echo "VM: PREP tool md5 $(md5sum < /usr/local/bin/sunshine-bootguard | cut -c1-32)"
  echo "VM: PREP enable"; sunshine-bootguard enable; echo "VM: PREP enable rc=$?"
  echo "VM: PREP hook md5 $(md5sum < /etc/initcpio/hooks/sunshine-bootguard | cut -c1-32) $(md5sum < /etc/initcpio/install/sunshine-bootguard | cut -c1-32)"
  echo "VM: PREP grub.cfg has $(grep -c sunshine_count /boot/grub/grub.cfg) lines with sunshine_count"
  echo "VM: PREP arm"; sunshine-bootguard arm; echo "VM: PREP arm rc=$? state=$(getstate)"
  local after ird=armed
  after=$(cat $V/after 2>/dev/null); after=${after:-ok}
  [ "$after" != initramfs-hang ] || { ird=hang; after=ok; }
  # the update: a new initramfs (made while armed, so with the guard hook), new files; the kept copy was made by arm before this
  cp /usr/share/vmtest/initramfs-$ird.img /boot/initramfs-linux-zen.img
  echo updated-system > /etc/version
  echo "$after" > /etc/scenario
  [ "$after" != broken-init ] || rm -f /usr/bin/init
  : > $V/prepped
  echo "VM: PREP update applied: scenario $after, initramfs $ird, state=$(getstate)"
  bye reboot
}
settled() { # a system that comes up: the confirm unit (touch, wait, confirm) and the deadline service
  SUNSHINE_BOOTGUARD_DEADLINE=$DEADLINE SUNSHINE_BOOTGUARD_STEP=1 sunshine-bootguard deadline &
  touch /run/sunshine-bootguard-reached
  sleep "$OK_WAIT"
  sunshine-bootguard confirm; echo "VM: CONFIRM rc=$? state=$(getstate)"
}

n=$(( $(cat $V/count 2>/dev/null || echo 0) + 1 )); echo $n > $V/count
if [ ! -e $V/prepped ]; then mode=prep
elif grep -q 'sunshine\.rollback=1' /proc/cmdline; then mode=copy
else mode=$(cat /etc/scenario); [ "$mode" != prep ] || mode=settled; fi   # the old system after a rollback comes up and settles
echo "VM: BOOT $n mode=$mode fsroot=$(findmnt -no FSROOT /) state=$(getstate) version=$(cat /etc/version) uname=$(uname -r) rootopts=$(findmnt -no OPTIONS /)"
echo "VM: CMDLINE $(cat /proc/cmdline)"
case $mode in
  prep) prep ;;
  userspace-hang)
    SUNSHINE_BOOTGUARD_DEADLINE=$DEADLINE SUNSHINE_BOOTGUARD_STEP=1 sunshine-bootguard deadline &
    echo "VM: HANG the desktop is never reached"
    while :; do sleep 1; done ;;
  copy)
    settled
    facts "after the copy ran confirm"
    [ -e $V/second ] || { : > $V/second; echo "VM: REBOOT into the restored system"; bye reboot; } ;;
  *)
    settled
    left=$(cat $V/reboots-left 2>/dev/null || echo 0)
    if [ "$left" -gt 0 ]; then echo $((left - 1)) > $V/reboots-left; echo "VM: REBOOT ($((left - 1)) more)"; bye reboot; fi
    facts "final" ;;
esac
echo "VM: FINAL"
bye poweroff
INIT
chmod 755 "$R/usr/bin/init"

# ---- loader and disk
CFG=$T/embedded.cfg
cat > "$CFG" <<C
serial --unit=0 --speed=115200
terminal_input serial
terminal_output serial
insmod part_gpt
insmod btrfs
search --no-floppy --fs-uuid --set=root $BTRFS_UUID
configfile /@/boot/grub/grub.cfg
C
grub-mkstandalone -d "$GRUB_DIR" -O x86_64-efi -o "$T/BOOTX64.EFI" --locales= --themes= --fonts= \
  --modules="part_gpt fat btrfs search search_fs_uuid normal configfile loadenv linux gzio all_video efi_gop echo test serial terminal boot" \
  "boot/grub/grub.cfg=$CFG" >"$T/grub-mkstandalone.log" 2>&1
check "standalone GRUB image built" test -s "$T/BOOTX64.EFI"
[ -s "$T/BOOTX64.EFI" ] || { cat "$T/grub-mkstandalone.log"; echo "bootguard-vm: $pass passed, $fail failed"; exit 1; }

truncate -s "${ESP_MIB}M" "$T/esp.img"
mkfs.vfat -F 32 -i "$ESP_ID" -n ESP "$T/esp.img" >/dev/null
mmd -i "$T/esp.img" ::EFI ::EFI/BOOT ::EFI/SunshineOS ::sunshine ::vmtest
mcopy -i "$T/esp.img" "$T/BOOTX64.EFI" ::EFI/BOOT/BOOTX64.EFI
mcopy -i "$T/esp.img" "$T/BOOTX64.EFI" ::EFI/SunshineOS/grubx64.efi

truncate -s "${BTRFS_MIB}M" "$T/btrfs.img"
mkfs.btrfs -q -f -U "$BTRFS_UUID" -L sunshine -r "$T/tree" --subvol @ --subvol @log --subvol @/.snapshots "$T/btrfs.img" >"$T/mkfs.btrfs.log" 2>&1
check "btrfs image with @, @log and the nested @/.snapshots built" bash -c 'test -s "$1" && btrfs inspect-internal dump-tree -t root "$1" | grep -c "root ref key" | grep -qx 3' _ "$T/btrfs.img"

ESP_START=2048; ESP_SECT=$((ESP_MIB * 2048)); B_START=$((ESP_START + ESP_SECT)); B_SECT=$((BTRFS_MIB * 2048))
DISK_BYTES=$(( (B_START + B_SECT + 2048) * 512 ))
truncate -s "$DISK_BYTES" "$T/base.disk"
printf '%s\n' 'label: gpt' "start=$ESP_START, size=$ESP_SECT, type=U" "start=$B_START, size=$B_SECT, type=L" | sfdisk -q "$T/base.disk" >"$T/sfdisk.log" 2>&1
dd if="$T/esp.img" of="$T/base.disk" bs=512 seek=$ESP_START conv=notrunc,sparse status=none
dd if="$T/btrfs.img" of="$T/base.disk" bs=512 seek=$B_START conv=notrunc,sparse status=none
mv "$T/esp.img" "$T/esp.img.done" 2>/dev/null; mv "$T/btrfs.img" "$T/btrfs.img.done" 2>/dev/null
ESP_OFF=$((ESP_START * 512))
check "disk image: GPT with an EFI partition and a btrfs partition" bash -c 'sfdisk -l "$1" | grep -qi "EFI System" && sfdisk -l "$1" | grep -qi "Linux filesystem"' _ "$T/base.disk"
echo "built in $((SECONDS - start_all)) s"

# ---- driver
ESPI() { echo "$1@@$ESP_OFF"; }
newdisk() { # NAME AFTER: fresh copy of the base disk; AFTER = what the "update" does: ok | broken-init | userspace-hang | initramfs-hang
  cp --sparse=always "$T/base.disk" "$T/$1.disk"
  printf '%s\n' "$2" > "$T/$1.after"
  mcopy -i "$(ESPI "$T/$1.disk")" "$T/$1.after" ::vmtest/after
}
runvm() { # NAME [LIMIT]: boots NAME.disk until the guest powers off (it does at its final marker) or LIMIT seconds pass
  local n=$1 fifo=$T/$1.in s=$SECONDS
  cp "$OVMF_VARS" "$T/$n.vars"; mkfifo "$fifo"; : > "$T/$n.log"
  timeout -k 2 "${2:-$VM_LIMIT}" qemu-system-x86_64 -machine q35 -accel kvm -cpu host -smp 2 -m 1024 -display none -serial stdio -monitor none -net none \
    -drive if=pflash,format=raw,readonly=on,file="$OVMF_CODE" -drive if=pflash,format=raw,file="$T/$n.vars" \
    -drive file="$T/$n.disk",if=virtio,format=raw <>"$fifo" >"$T/$n.log" 2>&1 &
  vmpid=$!
  wait "$vmpid"; rc=$?; vmpid=''
  # the serial line ends in CR and OVMF/GRUB add escape sequences
  tr -d '\r' < "$T/$n.log" | sed 's/\x1b\[[0-9;?]*[A-Za-z]//g; s/\x1b[()][A-Z0-9]//g' | tr -d '\000' > "$T/$n.txt"
  vmsecs=$((SECONDS - s))
}
timeline() { grep -a -E 'VMGRUB|^VM: (BOOT|CONFIRM|PREP|HANG|REBOOT|FINAL|ERROR)|boot guard|Restarting|reboot:|emergency shell|Kernel panic|error:|VM-INITRAMFS' "$1" | grep -a -v 'VM: FACT' | cut -c1-200 | sed 's/^/    /'; }
has() { grep -a -q -- "$1" "$LOGT"; }
nhas() { [ "$(grep -a -c -- "$1" "$LOGT")" = "$2" ]; }
not() { ! "$@"; }
fact() { sed -n "s/^VM: FACT $1//p" "$LOGT" | tail -1; }
grubstates() { grep -a -o 'VMGRUB: starting @ (sun_state=[a-z0-9]*)' "$LOGT" | sed 's/.*sun_state=\([a-z0-9]*\))/\1/' | tr '\n' ' '; }
# host side readback, without mounting anything: the ESP through mtools, the btrfs partition through btrfs-progs on a copy
readback() { # DISK
  rm -f "$T/rb.state" "$T/rb.p2"
  mcopy -n -i "$(ESPI "$1")" ::sunshine/bootstate "$T/rb.state" 2>/dev/null && grub-editenv "$T/rb.state" list > "$T/rb.env" 2>&1 || : > "$T/rb.env"
  dd if="$1" of="$T/rb.p2" bs=512 skip=$B_START count=$B_SECT status=none
  btrfs inspect-internal dump-tree -t root "$T/rb.p2" 2>/dev/null | sed -n 's/.*root ref key.* name //p' | sort | tr '\n' ' ' > "$T/rb.names"
}
hfile() { # SUBVOL DIR FILE: file from a top-level subvolume of the partition copy made by readback
  local id d=$T/rs
  id=$(btrfs inspect-internal dump-tree -t root "$T/rb.p2" 2>/dev/null | awk -v n="$1" '/key \(FS_TREE ROOT_REF/{id=$6; sub(/\)/,"",id)} /root ref key/{if($NF==n)print id}')
  [ -n "$id" ] || return 1
  rm -rf "$d"; mkdir -p "$d"
  btrfs restore -r "$id" --path-regex "^/(|$2(|/$3))\$" "$T/rb.p2" "$d" >/dev/null 2>&1
  cat "$d/$2/$3" 2>/dev/null
}
heq() { [ "$(hfile "$1" "$2" "$3")" = "$4" ]; }
henv() { grep -qx "$1" "$T/rb.env"; }
hnames() { [ "$(cat "$T/rb.names")" = "$(printf '%s\n' "$@" | sort | tr '\n' ' ')" ]; }
scn() { LOGT=$T/$1.txt; sf=$fail; echo; echo "=== $2"; }
endscn() { # NAME: the timeline of the run, and the serial log when something failed
  echo "--- $1: timeline (VM $vmsecs s, qemu rc=$rc):"; timeline "$LOGT"
  if [ "$fail" -gt "$sf" ]; then echo "--- $1: FAILED, serial log of the run (facts, then the last 120 lines):"; grep -a '^VM: FACT' "$LOGT" | cut -c1-220 | sed 's/^/    /'; tail -n 120 "$LOGT" | grep -a -v '^VM: FACT' | cut -c1-220 | sed 's/^/    /'; fi
}
onlyrun() { [ -z "${BOOTGUARD_VM_ONLY:-}" ] || [[ " $BOOTGUARD_VM_ONLY " == *" $1 "* ]]; }

prep_checks() { # the common start: enable and arm ran for real in the VM
  check "$1: the tool inside the disk is the overlay file (md5)" has "VM: PREP tool md5 $(md5sum < "$G" | cut -c1-32)"
  check "$1: the real enable succeeded inside the VM (boot guard: on)" bash -c "grep -a -q 'boot guard: on. The next package transaction is protected.' '$LOGT' && grep -a -q 'VM: PREP enable rc=0' '$LOGT'"
  check "$1: the hook files enable wrote are the ones the test extracted (md5)" has "VM: PREP hook md5 $(md5sum < "$T/hook-run.orig" | cut -c1-32) $(md5sum < "$T/hook-install.orig" | cut -c1-32)"
  check "$1: enable's grub.cfg counts boots (sunshine_count in the cfg GRUB reads)" has 'VM: PREP grub.cfg has 2 lines with sunshine_count'
  check "$1: the real arm succeeded and the state is armed" has 'VM: PREP arm rc=0 state=armed'
  check "$1: arm said the working system is kept" has 'boot guard: the working system is kept'
  check "$1: no ERROR line from the test init" not has 'VM: ERROR'
}

# the shared checks of a rollback after three tries that did not start: scenarios 2, 3 and 5
rollback_checks() { # NAME EXPECTED-BOOT-LINES GRUB-STATES-BEFORE
  local n=$1
  check "$n: the VM ran to its final marker and powered off by itself (rc=$rc, $vmsecs s)" test "$rc" = 0
  check "$n: GRUB counted: the preparation boot (state '$3'), try1, try2, try3, then the restored system (rolledback)" test "$(grubstates)" = "$3 try1 try2 try3 rolledback "
  check "$n: exactly three tries before the copy (three starts of the updated @ counted by GRUB)" bash -c "awk '/VM: BOOT [0-9]+ mode=copy/{exit} /VMGRUB: starting @ \\(sun_state=try[123]\\)/{c++} END{exit !(c==3)}' '$LOGT'"
  check "$n: the init of the test system ran in the preparation boot, the copy and the restored system: $2 BOOT lines" nhas '^VM: BOOT' "$2"
  check "$n: the copy boots after the third try: root is @sunshine-rollback, state rollback" has 'VM: BOOT [0-9]* mode=copy fsroot=/@sunshine-rollback state=rollback '
  check "$n: the copy's kernel line has rootflags=subvol=@sunshine-rollback and sunshine.rollback=1" has 'VM: CMDLINE .*rootflags=subvol=@sunshine-rollback .*sunshine.rollback=1'
  check "$n: the copy's confirm committed it" has 'boot guard: the system from before the update is back'
  check "$n: confirm returned 0 and the state is rolledback" has 'VM: CONFIRM rc=0 state=rolledback'
  check "$n: the restored system boots by itself (the old system, root @, state rolledback)" has 'VM: BOOT [0-9]* mode=settled fsroot=/@ state=rolledback version=old-good-system'
  check "$n: final: state=rolledback" test "$(fact 'state=')" = rolledback
  check "$n: final: @ is the old good system (version marker, init present)" has 'VM: FACT @: exists version=old-good-system init=present nested=present'
  check "$n: final: @sunshine-failed has the broken update" has 'VM: FACT @sunshine-failed: exists version=updated-system'
  check "$n: final: @sunshine-rollback is gone" has 'VM: FACT @sunshine-rollback: absent'
  check "$n: final: the nested subvolume (@/.snapshots/1) moved from the replaced system to @" bash -c "grep -a -q 'VM: FACT @sunshine-failed: .*nested=absent' '$LOGT'"
  check "$n: log has the rolledback line" has 'VM: FACT log: .* rolledback: the update did not start three times'
  check "$n: log kept the earlier armed line (it is outside the swapped subvolume)" has 'VM: FACT log: .* armed: the working system is kept'
  check "$n: rollback-notice exists with its text" has 'VM: FACT notice=The last update did not start. Sunshine OS restored the earlier system.'
  check "$n: the unfinished-rollback mark is gone" has 'VM: FACT mark=absent'
  check "$n: finish_swap reinstalled GRUB for its own path and the fallback path (once per rollback), and rebuilt the menu" bash -c "last=\$(awk '/VM: FACTS final/{b=\"\"} {b=b \$0 \"\\n\"} END{printf \"%s\", b}' '$LOGT'); r=\$(printf '%s' \"\$last\" | grep -a -c 'VM: FACT log: .* rolledback: '); [ \$(printf '%s' \"\$last\" | grep -a -c 'VM: FACT stub: grub-install ') = \$((2*r)) ] && [ \$(printf '%s' \"\$last\" | grep -a -c 'VM: FACT stub: grub-install .*--removable') = \$r ] && printf '%s' \"\$last\" | grep -a 'VM: FACT stub: grub-mkconfig' | grep -q -- '-o /boot/grub/grub.cfg\$'"
  readback "$T/$n.disk"
  check "$n: host readback, ESP bootstate: sun_state=rolledback" henv sun_state=rolledback
  check "$n: host readback, ESP bootstate: sun_kernel, sun_initrd, sun_cmdline and sun_bootid are unset" bash -c "! grep -q '^sun_\(kernel\|initrd\|cmdline\|bootid\)=' '$T/rb.env'"
  check "$n: host readback, btrfs: subvolumes @, @log, @sunshine-failed and the nested .snapshots; no @sunshine-rollback" hnames .snapshots @ @log @sunshine-failed
  check "$n: host readback, btrfs: @/etc/version = old-good-system" heq @ etc version old-good-system
  check "$n: host readback, btrfs: @sunshine-failed/etc/version = updated-system" heq @sunshine-failed etc version updated-system
}

echo "qemu accel: kvm; each scenario starts from a fresh copy of the base disk"
echo "boot time of OVMF + GRUB + kernel is a few seconds; every VM run is capped at ${VM_LIMIT} s"

# ---- 1 healthy update, then 4 five more reboots on the same disk
if onlyrun 1 || onlyrun 4; then
  scn s1 "1. healthy update: enable + arm in the VM, update, reboot, confirm"
  newdisk s1 ok; runvm s1
  prep_checks s1
  check "s1: the VM ran to its final marker and powered off by itself (rc=$rc, $vmsecs s)" test "$rc" = 0
  check "s1: GRUB counted the first boot of the update: no state, then try1" test "$(grubstates)" = ' try1 '
  check "s1: the updated system started from @ in try1" has 'VM: BOOT 2 mode=ok fsroot=/@ state=try1 version=updated-system'
  check "s1: the guard hook's cleanup stopped the watchdog (no restart, no guard message)" bash -c "! grep -a -q 'boot guard: restarting\\|made no progress\\|the system did not start' '$LOGT'"
  check "s1: confirm said the update booted and set state good" bash -c "grep -a -q 'boot guard: the update booted' '$LOGT' && grep -a -q 'VM: CONFIRM rc=0 state=good' '$LOGT'"
  check "s1: root is @ with the update on it, no rollback happened" has 'VM: FACT @: exists version=updated-system'
  check "s1: the copy of the working system is kept in @sunshine-rollback" has 'VM: FACT @sunshine-rollback: exists version=old-good-system'
  check "s1: no @sunshine-failed, no rollback notice" bash -c "grep -a -q 'VM: FACT @sunshine-failed: absent' '$LOGT' && grep -a -q 'VM: FACT notice=cat:' '$LOGT'"
  check "s1: log has armed and good, no rolledback" bash -c "grep -a -q 'VM: FACT log: .* armed:' '$LOGT' && grep -a -q 'VM: FACT log: .* good: the update booted' '$LOGT' && ! grep -a -q 'rolledback' '$LOGT'"
  readback "$T/s1.disk"
  check "s1: host readback, ESP bootstate: sun_state=good" henv sun_state=good
  check "s1: host readback, btrfs: subvolumes @, @log, @sunshine-rollback and the nested .snapshots" hnames .snapshots @ @log @sunshine-rollback
  check "s1: host readback, btrfs: @/etc/version = updated-system" heq @ etc version updated-system
  check "s1: host readback, btrfs: @sunshine-rollback/etc/version = old-good-system" heq @sunshine-rollback etc version old-good-system
  endscn s1

  scn s4 "4. confirmed good stays good: five more reboots on the disk of scenario 1"
  cp --sparse=always "$T/s1.disk" "$T/s4.disk"
  printf '5\n' > "$T/s4.left"; mcopy -n -i "$(ESPI "$T/s4.disk")" "$T/s4.left" ::vmtest/reboots-left
  runvm s4
  check "s4: the VM ran to its final marker (rc=$rc, $vmsecs s)" test "$rc" = 0
  check "s4: six boots in all: the five reboots and the last one, all of @ with the update, state good" bash -c "[ \$(grep -a -c '^VM: BOOT [0-9]* mode=ok fsroot=/@ state=good version=updated-system' '$LOGT') = 6 ]"
  check "s4: GRUB saw state good six times and never counted" test "$(grubstates)" = 'good good good good good good '
  check "s4: no boot of the copy, no rollback, no guard message, no restart by the guard" bash -c "! grep -a -q 'mode=copy\\|rolledback\\|boot guard: restarting\\|the system did not start\\|made no progress\\|the desktop was not reached' '$LOGT'"
  check "s4: final state good, @ is still the update" bash -c "grep -a -q 'VM: FACT state=good' '$LOGT' && grep -a -q 'VM: FACT @: exists version=updated-system' '$LOGT'"
  readback "$T/s4.disk"
  check "s4: host readback, ESP bootstate: sun_state=good" henv sun_state=good
  check "s4: host readback, btrfs: subvolumes unchanged (no @sunshine-failed)" hnames .snapshots @ @log @sunshine-rollback
  endscn s4
fi

# ---- 2 broken update: /sbin/init is gone, the initramfs ends in the emergency shell and the guard hook restarts
if onlyrun 2; then
  scn s2 "2. broken update, emergency shell: the update deleted /sbin/init"
  newdisk s2 broken-init; runvm s2
  prep_checks s2
  rollback_checks s2 3 ""
  check "s2: three guard messages from the initramfs hook before the copy boots" bash -c "[ \$(awk '/VM: BOOT [0-9]+ mode=copy/{exit} /Sunshine OS boot guard: the system did not start. Restarting in $WAIT seconds/{c++} END{print c+0}' '$LOGT') = 3 ]"
  check "s2: three restarts by the hook before the copy boots" bash -c "[ \$(awk '/VM: BOOT [0-9]+ mode=copy/{exit} /Sunshine OS boot guard: restarting/{c++} END{print c+0}' '$LOGT') = 3 ]"
  check "s2: the emergency hook path was taken three times (/sysroot mounted, no init)" bash -c "[ \$(awk '/VM: BOOT [0-9]+ mode=copy/{exit} /running emergency hook \\[sunshine-bootguard\\]/{c++} END{print c+0}' '$LOGT') = 3 ] && ! grep -a -q 'Failed to mount the real root' '$LOGT'"
  check "s2: the broken @ never ran the test init (no BOOT line in mode updated-system)" bash -c "! grep -a -q 'VM: BOOT .*version=updated-system' '$LOGT'"
  check "s2: @sunshine-failed is the one without /sbin/init" has 'VM: FACT @sunshine-failed: exists version=updated-system init=missing'
  endscn s2
fi

# ---- 6 a second broken update on the disk of scenario 2, after its rollback: the guard protects again
if onlyrun 2; then
  scn s6 "6. a second broken update after the rollback of scenario 2 (the replaced system of the first one is dropped)"
  cp --sparse=always "$T/s2.disk" "$T/s6.disk"
  mdel -i "$(ESPI "$T/s6.disk")" ::vmtest/prepped ::vmtest/second
  printf 'broken-init\n' > "$T/s6.after"; mcopy -n -o -i "$(ESPI "$T/s6.disk")" "$T/s6.after" ::vmtest/after
  runvm s6
  prep_checks s6
  check "s6: arm noted that the last update was rolled back" has 'boot guard: note: the last update did not boot and was rolled back'
  rollback_checks s6 3 rolledback
  check "s6: the log has two rolledback lines" bash -c "[ \$(awk '/VM: FACTS final/{c=0} /VM: FACT log: .* rolledback: /{c++} END{print c}' '$LOGT') = 2 ]"
  check "s6: the failed system of the first rollback was replaced by the second one (init missing)" has 'VM: FACT @sunshine-failed: exists version=updated-system init=missing'
  endscn s6
fi

# ---- 3 userspace hang: the system starts but never reaches the desktop; the deadline restarts it
if onlyrun 3; then
  scn s3 "3. userspace hang: the update starts but never reaches the desktop (deadline $DEADLINE s)"
  newdisk s3 userspace-hang; runvm s3
  prep_checks s3
  rollback_checks s3 6 ""
  check "s3: the updated system started three times and hung (mode=userspace-hang in try1, try2, try3)" bash -c "[ \$(grep -a -c '^VM: BOOT [0-9]* mode=userspace-hang fsroot=/@ state=try[123] version=updated-system' '$LOGT') = 3 ] && grep -a -q 'state=try1 version=updated-system' '$LOGT' && grep -a -q 'state=try2 version=updated-system' '$LOGT' && grep -a -q 'state=try3 version=updated-system' '$LOGT'"
  check "s3: the deadline restarted each try (three messages before the copy boots)" bash -c "[ \$(awk '/VM: BOOT [0-9]+ mode=copy/{exit} /boot guard: the desktop was not reached within $DEADLINE seconds: restarting/{c++} END{print c+0}' '$LOGT') = 3 ]"
  check "s3: the deadline logged each restart (rolledback line follows three try lines)" bash -c "[ \$(awk '/VM: FACTS final/{c=0} /VM: FACT log: .* try[123]: the desktop was not reached within $DEADLINE seconds, restarting/{c++} END{print c+0}' '$LOGT') = 3 ]"
  check "s3: the confirm command was never run in the updated system" bash -c "! awk '/VM: BOOT [0-9]+ mode=copy/{exit} /VM: CONFIRM/{f=1} END{exit !f}' '$LOGT'"
  check "s3: @sunshine-failed is the hung system (it has /sbin/init)" has 'VM: FACT @sunshine-failed: exists version=updated-system init=present'
  endscn s3
fi

# ---- 5 hang in the initramfs: the early watchdog of the hook restarts
if onlyrun 5; then
  scn s5 "5. initramfs hang: a hook that never returns; the hook's watchdog (limit $LIMIT s) restarts"
  newdisk s5 initramfs-hang; runvm s5
  prep_checks s5
  rollback_checks s5 3 ""
  check "s5: the hanging hook ran three times" bash -c "[ \$(grep -a -c 'VM-INITRAMFS-HANG-RUNNING' '$LOGT') = 3 ]"
  check "s5: the watchdog reported no progress for $LIMIT seconds three times before the copy" bash -c "[ \$(awk '/VM: BOOT [0-9]+ mode=copy/{exit} /the start made no progress for $LIMIT seconds/{c++} END{print c+0}' '$LOGT') = 3 ]"
  check "s5: the emergency shell was never reached" not has 'Sunshine OS boot guard: the system did not start'
  endscn s5
fi

echo
echo "bootguard-vm: $pass passed, $fail failed ($((SECONDS - start_all)) s)"
[ "$fail" = 0 ]
