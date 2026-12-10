#!/usr/bin/env bash
# sunshine-bootguard on a fake root: fake btrfs/findmnt/systemctl, real grub-editenv and mv --exchange. No root, no block devices.
cd "$(dirname "$0")/.." || exit 1
G=${SUNSHINE_BOOTGUARD:-$PWD/overlay/system/usr/local/bin/sunshine-bootguard}; pass=0; fail=0
check() { local n=$1; shift; if "$@"; then pass=$((pass+1)); else fail=$((fail+1)); echo "FAIL: $n"; sed 's/^/    /' "$W/out"; fi; }
ALL=$(mktemp -d); trap 'rm -rf "$ALL"' EXIT
new() {
  W=$(mktemp -d -p "$ALL"); R=$W/root; T=$R/run/sunshine/btrfs-top
  mkdir -p "$W/bin" "$R/sys/firmware/efi" "$R/boot/efi" "$R/boot/grub" "$R/etc" "$R/proc/sys/kernel/random" "$R/usr/lib/modules/test-kernel" "$T/@/.snapshots/1" "$T/@/etc"
  : > "$T/@/.subvol"; : > "$T/@/.snapshots/.subvol"; echo before > "$T/@/etc/version"; echo one > "$T/@/.snapshots/1/info"
  : > "$R/boot/vmlinuz-linux"; : > "$R/boot/initramfs-linux.img"; : > "$R/boot/amd-ucode.img"
  echo 'BOOT_IMAGE=/@/boot/vmlinuz-linux root=UUID=1111 rw rootflags=subvol=@ quiet splash' > "$R/proc/cmdline"
  echo boot-a > "$R/proc/sys/kernel/random/boot_id"
  echo 'UUID=1111 / btrfs subvol=/@,noatime 0 0' > "$R/etc/fstab"
  echo /@ > "$W/fsroot"; echo btrfs > "$W/fstype"; echo active > "$W/dm"
  echo rw,relatime > "$W/rootmount"; echo healthy > "$W/localfs"
  cat > "$W/bin/findmnt" <<S
#!/bin/sh
case "\$*" in
  "-no FSROOT /") cat $W/fsroot ;;
  "-no OPTIONS /") cat $W/rootmount ;;
  "-no FSTYPE /") cat $W/fstype ;;
  *"--target $R/boot") echo $R ;;
  "-no FSTYPE $R/boot/efi") echo vfat ;;
  "-no SOURCE /") echo "/dev/fake[/@]" ;;
  "-no UUID $R/boot/efi") echo AAAA-BBBB ;;
  "-no UUID /") echo 1111 ;;
esac
S
  cat > "$W/bin/btrfs" <<'S'
#!/bin/bash
case "$1 $2" in
  "subvolume snapshot") cp -a "$3" "$4"; find "$4" -mindepth 2 -name .subvol -printf '%h\n' | while read -r d; do rm -rf "$d"; mkdir "$d"; done ;;
  "subvolume delete") [ -z "$(find "$3" -mindepth 2 -name .subvol)" ] || exit 1; rm -rf "$3" ;;
  "subvolume list") find "$4" -mindepth 2 -name .subvol -printf '%h\n' | while read -r d; do echo "ID 9 gen 1 top level 5 path $(basename "$4")/${d#"$4"/}"; done ;;
esac
S
  cat > "$W/bin/systemctl" <<S
#!/bin/sh
case "\$1" in
  is-enabled) exit 0 ;;
  is-active) [ "\$3" != display-manager.service ] || grep -qx active $W/dm ;;
  is-failed) grep -qx failed $W/localfs ;;
esac
S
  printf '#!/bin/sh\necho test-kernel\n' > "$W/bin/uname"
  printf '#!/bin/sh\necho shutdown >> %s/shutdown.calls\n' "$W" > "$W/bin/shutdown"
  cat > "$W/bin/grub-mkconfig" <<S
#!/bin/sh
[ -e $W/mkfail ] && exit 1
echo grub-mkconfig >> $W/bootloader.calls
out=\$2; [ "\$out" != /boot/grub/grub.cfg ] || out=$R/boot/grub/grub.cfg
{ if [ -x $R/etc/grub.d/15_sunshine_bootguard ]; then SUNSHINE_ROOT=$R $G grub-snippet; fi; printf 'menuentry Linux {\n\tload_video\n}\n'; } > "\$out"
S
  cat > "$W/bin/grub-install" <<S
#!/bin/sh
echo "grub-install \$*" >> $W/bootloader.calls
S
  for f in mount umount; do printf '#!/bin/sh\nexit 0\n' > "$W/bin/$f"; done
  printf '#!/bin/sh\nexit 1\n' > "$W/bin/mountpoint"
  printf '#!/bin/sh\nexit 0\n' > "$W/bin/grub-script-check"
  chmod +x "$W/bin/"*
}
run() { SUNSHINE_ROOT=$R PATH=$W/bin:$PATH "$G" "$@" >"$W/out" 2>&1; }
var() { grub-editenv "$R/boot/efi/sunshine/bootstate" list | sed -n "s/^$1=//p"; }
is() { [ "$(var sun_state)" = "$1" ]; }
set_state() { grub-editenv "$R/boot/efi/sunshine/bootstate" set sun_state="$1"; }
reboot_as() { echo "$1" > "$R/proc/sys/kernel/random/boot_id"; echo "${2:-/@}" > "$W/fsroot"; }

new; run enable; mkdir -p "$T/@/var/lib/pacman"; : > "$T/@/var/lib/pacman/db.lck"; run arm; check "arm: the copy has no pacman lock" [ ! -e "$T/@sunshine-rollback/var/lib/pacman/db.lck" ]
new; run arm; check "off: arm is silent and does nothing" bash -c "[ ! -s $W/out ] && [ ! -e $T/@sunshine-rollback ]"
run enable; check "enable" [ $? = 0 ]; check "enable: snippet in grub.cfg" grep -q 'function sunshine_count' "$R/boot/grub/grub.cfg"
check "enable: menu script sorts after 10_linux" [ -x "$R/etc/grub.d/15_sunshine_bootguard" ]
check "enable: menu script runs after 10_linux, so the copy is never the default entry" [ -x "$R/etc/grub.d/15_sunshine_bootguard" ]
check "enable: health check gates boot completion" grep -q '^Before=boot-complete.target$' "$R/etc/systemd/system/sunshine-bootguard.service"
check "enable: health check uses packaged executable" grep -q '^ExecStart=/usr/local/bin/sunshine-bootguard confirm$' "$R/etc/systemd/system/sunshine-bootguard.service"
run arm; check "arm" [ $? = 0 ]; check "arm: state" is armed; check "arm: copy made" grep -qx before "$T/@sunshine-rollback/etc/version"
check "arm: kernel of the copy" [ "$(var sun_kernel)" = /@sunshine-rollback/boot/vmlinuz-linux ]
check "arm: initrd with microcode first" [ "$(var sun_initrd)" = "/@sunshine-rollback/boot/amd-ucode.img /@sunshine-rollback/boot/initramfs-linux.img" ]
check "arm: command line" [ "$(var sun_cmdline)" = "root=UUID=1111 rw rootflags=subvol=@sunshine-rollback quiet splash sunshine.rollback=1" ]
run confirm; check "same boot does not confirm" is armed
set_state try1; run confirm; check "a counted resume from hibernation is taken back" is armed
echo after > "$T/@/etc/version"; run arm; check "second arm keeps the older copy" grep -qx before "$T/@sunshine-rollback/etc/version"
reboot_as boot-b; echo failed > "$W/dm"; run confirm; check "dead login screen is not success" is armed
check "pending only: no restart is forced" [ ! -e "$W/shutdown.calls" ]
set_state try1; run confirm; check "a counted broken boot restarts by itself" grep -qx shutdown "$W/shutdown.calls"; check "and stays counted" is try1; set_state armed
echo active > "$W/dm"; rm -rf "$R/usr/lib/modules/test-kernel"; run confirm; check "missing running-kernel modules are not success" is armed
mkdir -p "$R/usr/lib/modules/test-kernel"; echo ro > "$W/rootmount"; run confirm; check "read-only root is not success" is armed
echo rw,relatime > "$W/rootmount"; echo failed > "$W/localfs"; run confirm; check "failed local filesystem is not success" is armed
echo healthy > "$W/localfs"
echo active > "$W/dm"; set_state try1; run confirm; check "good boot confirms" is good
run arm; check "after good: a new copy" grep -qx after "$T/@sunshine-rollback/etc/version"

# the update does not boot: GRUB reaches rollback and starts the copy
echo broken > "$T/@/etc/version"; set_state rollback; reboot_as boot-c /@snapshots; run confirm; check "snapper snapshot boot changes nothing" is rollback
reboot_as boot-c /@sunshine-rollback; : > "$W/bootloader.calls"; run confirm; check "rollback commits" is rolledback
check "rollback notice is saved for the user" grep -q 'restored the earlier system' "$R/var/lib/sunshine/rollback-notice"
check "rollback reinstalls GRUB" grep -q '^grub-install --target=x86_64-efi' "$W/bootloader.calls"
check "rollback rebuilds the GRUB menu" grep -qx grub-mkconfig "$W/bootloader.calls"
check "@ is the old system" grep -qx after "$T/@/etc/version"; check "broken one kept" grep -qx broken "$T/@sunshine-failed/etc/version"
check "snapshots moved back" grep -qx one "$T/@/.snapshots/1/info"; check "slot gone" [ ! -e "$T/@sunshine-rollback" ]
check "menu entry data cleared" [ -z "$(var sun_kernel)" ]; check "marker removed" [ ! -e "$R/etc/sunshine/bootguard-restored" ]
reboot_as boot-d; run arm; check "arm after a rollback" is armed; run confirm; check "still same boot" is armed

# manual boot of the copy changes nothing; explicit rollback does
set_state try1; reboot_as boot-e /@sunshine-rollback; run confirm; check "manual boot of the copy is not a rollback" is try1
run arm; check "cannot arm into a copy" [ $? != 0 ]
run rollback; check "explicit rollback commits" is rolledback
check "only one failed system is kept" [ "$(ls -d "$T"/@sunshine-* | wc -l)" = 1 ]

# power loss after the swap, before the rename and the move
new; run enable; run arm; mv --exchange --no-copy -T "$T/@sunshine-rollback" "$T/@"; set_state swapping; mkdir -p "$R/etc/sunshine"; : > "$R/etc/sunshine/bootguard-restored"
reboot_as boot-z; run confirm; check "interrupted swap is finished" is rolledback; check "interrupted swap: snapshots moved" grep -qx one "$T/@/.snapshots/1/info"
check "interrupted swap: failed renamed" [ -d "$T/@sunshine-failed" ]

# a swap that fails leaves @ alone and the rollback pending
new; run enable; run arm; echo broken > "$T/@/etc/version"; set_state rollback; reboot_as boot-f /@sunshine-rollback
printf '#!/bin/sh\ncase "$*" in *--exchange*) exit 1;; esac\nexec /usr/bin/mv "$@"\n' > "$W/bin/mv"; chmod +x "$W/bin/mv"
run confirm; check "failed swap: error" [ $? != 0 ]; check "failed swap: still pending" is rollback; check "failed swap: @ untouched" grep -qx broken "$T/@/etc/version"

# refusals: never half-protect
refused() { run arm; [ $? != 0 ] && [ ! -e "$T/@sunshine-rollback" ]; }
new; run enable; echo ext4 > "$W/fstype"; check "ext4 refused" refused
new; run enable; rm -r "$R/sys/firmware/efi"; check "BIOS refused" refused
new; run enable; echo 'UUID=1 / btrfs subvolid=256 0 0' > "$R/etc/fstab"; check "subvolid fstab refused" refused
new; run enable; echo 'BOOT_IMAGE=/@/boot/vmlinuz-linux root=x rw' > "$R/proc/cmdline"; check "no rootflags refused" refused
new; run enable; sed -i 's/quiet/x=$(y)/' "$R/proc/cmdline"; check "odd characters refused" refused
new; run enable; rm "$R/boot/initramfs-linux.img"; check "missing initramfs refused" refused
new; run enable; printf 'menuentry Linux {\n}\n' > "$R/boot/grub/grub.cfg"; check "uncounted menu refused" refused
new; printf '#!/bin/sh\nexit 0\n' > "$W/bin/findmnt"; run grub-snippet; check "no UUIDs: grub-mkconfig is not stopped" [ $? = 0 ]
new; : > "$W/mkfail"; run enable; check "enable: mkconfig failure" [ $? != 0 ]; check "enable: failure leaves nothing" [ ! -e "$R/etc/grub.d/15_sunshine_bootguard" ]
new; run enable; run arm; run disable; check "disable removes everything" bash -c "[ ! -e $R/etc/grub.d/15_sunshine_bootguard ] && [ ! -e $R/boot/efi/sunshine/bootstate ]"

echo "bootguard: $pass passed, $fail failed"; [ $fail = 0 ]
