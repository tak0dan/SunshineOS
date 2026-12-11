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
check "arm: command line" [ "$(var sun_cmdline)" = "root=UUID=1111 rw rootflags=subvol=@sunshine-rollback quiet splash panic=30 sunshine.rollback=1" ]
check "arm: warns about a command line without panic=" grep -q 'warning: this boot has no panic=N' "$W/out"
check "arm: says the emergency shell needs a manual restart" grep -q 'initramfs emergency shell' "$W/out"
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
new; run enable; sed -i 's/quiet/panic=10 quiet/' "$R/proc/cmdline"; run arm
check "arm: an existing panic= is kept as it is" [ "$(var sun_cmdline)" = "root=UUID=1111 rw rootflags=subvol=@sunshine-rollback panic=10 quiet splash sunshine.rollback=1" ]
check "arm: no panic warning when panic= is set" bash -c "! grep -q 'no panic=N' $W/out"
new; run enable; echo ext4 > "$W/fstype"; run arm; check "cannot arm: the tool says so and fails" bash -c "[ ! -e $T/@sunshine-rollback ] && grep -q 'not protecting this update' $W/out"
check "cannot arm: no state is left for GRUB to count" bash -c "[ -z \"\$(grub-editenv $R/boot/efi/sunshine/bootstate list | sed -n 's/^sun_state=//p')\" ]"
check "pacman hook: a failed arm must not stop the transaction" bash -c "! grep -qx AbortOnFail overlay/system/usr/share/libalpm/hooks/60-sunshine-bootguard.hook && grep -qx 'When=PreTransaction' overlay/system/usr/share/libalpm/hooks/60-sunshine-bootguard.hook"
new; run enable; echo 'UUID=1 / btrfs subvolid=256 0 0' > "$R/etc/fstab"; check "subvolid fstab refused" refused
new; run enable; echo 'BOOT_IMAGE=/@/boot/vmlinuz-linux root=x rw' > "$R/proc/cmdline"; check "no rootflags refused" refused
new; run enable; sed -i 's/quiet/x=$(y)/' "$R/proc/cmdline"; check "odd characters refused" refused
new; run enable; rm "$R/boot/initramfs-linux.img"; check "missing initramfs refused" refused
new; run enable; printf 'menuentry Linux {\n}\n' > "$R/boot/grub/grub.cfg"; check "uncounted menu refused" refused
new; printf '#!/bin/sh\nexit 0\n' > "$W/bin/findmnt"; run grub-snippet; check "no UUIDs: grub-mkconfig is not stopped" [ $? = 0 ]
new; : > "$W/mkfail"; run enable; check "enable: mkconfig failure" [ $? != 0 ]; check "enable: failure leaves nothing" [ ! -e "$R/etc/grub.d/15_sunshine_bootguard" ]
new; run enable; run arm; run disable; check "disable removes everything" bash -c "[ ! -e $R/etc/grub.d/15_sunshine_bootguard ] && [ ! -e $R/boot/efi/sunshine/bootstate ]"

# boot counting as GRUB does it (the transitions of the printed snippet, on the real grub-editenv block); the real GRUB interpreter is test/bootguard-grub.sh
gboot() { # entry (linux|other): the state GRUB leaves behind before the kernel starts; prints the system it starts
  local f=$R/boot/efi/sunshine/bootstate s n=; [ -s "$f" ] || { echo current; return; }
  s=$(var sun_state)
  [ "$s" != try3 ] || { grub-editenv "$f" set sun_state=rollback; s=rollback; }
  [ "$s" != rollback ] || { echo copy; return; }
  if [ "$1" = linux ]; then case $s in armed) n=try1 ;; try1) n=try2 ;; try2) n=try3 ;; esac; [ -z "$n" ] || grub-editenv "$f" set sun_state=$n; fi
  echo current
}
snippet_matches() { SUNSHINE_ROOT=$R PATH=$W/bin:$PATH "$G" grub-snippet > "$W/snippet" &&
  grep -q 'armed ]; then set sun_state=try1' "$W/snippet" && grep -q 'try1 ]; then set sun_state=try2' "$W/snippet" && grep -q 'try2 ]; then set sun_state=try3' "$W/snippet" &&
  grep -q 'try3 ]; then set sun_state=rollback' "$W/snippet" && awk '/function load_video/{f=1} f&&/sunshine_count/{ok=1} /menuentry .Sunshine OS/{exit} END{exit !ok}' "$W/snippet" &&
  awk '/menuentry .Sunshine OS/{m=1} m&&/}/{exit} m&&/load_video|sunshine_count/{bad=1} END{exit bad}' "$W/snippet"; }
new; run enable; check "grub snippet: transitions the counting test relies on" snippet_matches
run arm; r=$(gboot linux); check "boot 1 starts the current system" [ "$r" = current ]; check "boot 1: counted before the system ran, nothing confirmed" is try1
# emergency shell or hang with no panic: the system never starts, nobody confirms, the owner restarts by hand
gboot linux >/dev/null; check "boot 2: counted" is try2
r=$(gboot linux); check "boot 3 still the current system" [ "$r" = current ]; check "boot 3 counted" is try3
r=$(gboot linux); check "boot 4: GRUB selects the rollback entry without the system having started" [ "$r" = copy ]; check "boot 4: rollback saved" is rollback
new; run enable; run arm; gboot linux >/dev/null; gboot other >/dev/null; check "a non-Linux boot does not count" is try1
# a good boot never triggers a rollback, however often it is repeated
reboot_as boot-g; run confirm; check "good boot clears the counter" is good
for i in 1 2 3 4 5 6; do gboot linux >/dev/null; done; r=$(gboot linux)
check "a good system is never rolled back by later boots" is good; check "a good system keeps starting the current system" [ "$r" = current ]
# two bad boots and then a good one: the third try succeeds, so no rollback
new; run enable; run arm; gboot linux >/dev/null; gboot linux >/dev/null; r=$(gboot linux); check "third try starts the current system" [ "$r" = current ]
reboot_as boot-i; run confirm; check "third try confirmed: good, no rollback" is good

# idempotence: enable twice, arm twice, disable twice
new; run enable; cp "$R/boot/grub/grub.cfg" "$W/cfg1"; run enable; check "enable twice: same menu" cmp -s "$W/cfg1" "$R/boot/grub/grub.cfg"
check "enable twice: one counting function" bash -c "[ \$(grep -c 'function sunshine_count' $R/boot/grub/grub.cfg) = 1 ]"
run arm; cp "$R/boot/efi/sunshine/bootstate" "$W/env1"; echo changed > "$T/@/etc/version"; run arm
check "arm twice: state unchanged" cmp -s "$W/env1" "$R/boot/efi/sunshine/bootstate"; check "arm twice: the first copy is kept" grep -qx before "$T/@sunshine-rollback/etc/version"
run disable; run disable; check "disable twice is harmless" [ $? = 0 ]

# initramfs hook: written by enable, removed by disable, added to an image only while an update is pending
new; run enable
check "enable: initramfs hook files and mkinitcpio drop-in" bash -c "[ -f $R/etc/initcpio/hooks/sunshine-bootguard ] && [ -f $R/etc/initcpio/install/sunshine-bootguard ] && grep -qx 'HOOKS+=(sunshine-bootguard)' $R/etc/mkinitcpio.conf.d/zz-sunshine-bootguard.conf"
check "initramfs hook: valid shell" bash -c "bash -n $R/etc/initcpio/hooks/sunshine-bootguard && bash -n $R/etc/initcpio/install/sunshine-bootguard"
check "initramfs hook: break= keeps the shell for its owner" bash -c "getarg() { echo premount; }; . $R/etc/initcpio/hooks/sunshine-bootguard; run_emergencyhook"
built() { # state: does the install script add the runscript when grub-editenv reports it?
  mkdir -p "$W/ic"; printf '#!/bin/sh\necho sun_state=%s\n' "$1" > "$W/ic/grub-editenv"; chmod +x "$W/ic/grub-editenv"
  PATH=$W/ic:$PATH bash -c "add_runscript() { echo ADDED; }; . $R/etc/initcpio/install/sunshine-bootguard; build" 2>/dev/null
}
for s in armed try1 try2 try3; do check "initramfs hook: added while $s" bash -c "[ \"$(built $s)\" = ADDED ]"; done
for s in good rolledback rollback swapping ""; do check "initramfs hook: not added when state is '$s'" bash -c "[ -z \"$(built "$s")\" ]"; done
run enable; check "enable twice: one drop-in line" bash -c "[ \$(wc -l < $R/etc/mkinitcpio.conf.d/zz-sunshine-bootguard.conf) = 1 ]"
run disable; check "disable removes the initramfs hook" bash -c "[ ! -e $R/etc/initcpio/hooks/sunshine-bootguard ] && [ ! -e $R/etc/initcpio/install/sunshine-bootguard ] && [ ! -e $R/etc/mkinitcpio.conf.d/zz-sunshine-bootguard.conf ]"
new; : > "$W/mkfail"; run enable; check "failed enable leaves no initramfs hook" bash -c "[ ! -e $R/etc/initcpio/hooks/sunshine-bootguard ] && [ ! -e $R/etc/mkinitcpio.conf.d/zz-sunshine-bootguard.conf ]"

# early failures: the initramfs watchdog and the userspace deadline, and the log that says why
new; run enable
check "initramfs hook: early, cleanup and emergency functions (mkinitcpio finds them by name)" bash -c "for f in run_earlyhook run_cleanuphook run_emergencyhook; do grep -q \"^\$f()\" $R/etc/initcpio/hooks/sunshine-bootguard || exit 1; done"
check "initramfs hook: break= starts no watchdog" bash -c "getarg() { echo premount; }; . $R/etc/initcpio/hooks/sunshine-bootguard; run_earlyhook; [ ! -e /run/sunshine-bootguard.pid ]"
check "initramfs hook: passphrase and fsck are never a hang" bash -c "grep -q 'cryptsetup|plymouth|fsck|fsck.\*|e2fsck' $R/etc/initcpio/hooks/sunshine-bootguard"
check "initramfs hook: a copy outliving the switch to the real system stops itself" grep -q '\[ -e /hooks/sunshine-bootguard \] || exit 0' "$R/etc/initcpio/hooks/sunshine-bootguard"
check "enable: deadline service" bash -c "grep -qx 'ExecStart=/usr/local/bin/sunshine-bootguard deadline' $R/etc/systemd/system/sunshine-bootguard-deadline.service && grep -qx 'WantedBy=sysinit.target' $R/etc/systemd/system/sunshine-bootguard-deadline.service"
check "enable: the desktop service marks the desktop as reached" grep -q '^ExecStartPre=/usr/bin/touch /run/sunshine-bootguard-reached$' "$R/etc/systemd/system/sunshine-bootguard.service"
dl() { rm -f "$R/run/sunshine-forced-reboot" "$R/run/sunshine-bootguard-reached"; SUNSHINE_BOOTGUARD_DEADLINE=2 SUNSHINE_BOOTGUARD_STEP=1 run deadline; }
run arm; reboot_as boot-b; set_state try1
dl; check "deadline: a try that never reaches the desktop restarts" [ -e "$R/run/sunshine-forced-reboot" ]
check "deadline: the log says why" grep -q 'try1: the desktop was not reached within 2 seconds' "$R/var/log/sunshine-bootguard.log"
rm -f "$R/run/sunshine-forced-reboot"; ( sleep 1; : > "$R/run/sunshine-bootguard-reached" ) & SUNSHINE_BOOTGUARD_DEADLINE=6 SUNSHINE_BOOTGUARD_STEP=1 run deadline; wait
check "deadline: a desktop that is reached in time is left alone" [ ! -e "$R/run/sunshine-forced-reboot" ]
set_state good; dl; check "deadline: a confirmed system is left alone" [ ! -e "$R/run/sunshine-forced-reboot" ]
set_state armed; dl; check "deadline: an armed update that has not been counted is left alone" [ ! -e "$R/run/sunshine-forced-reboot" ]
set_state try2; reboot_as boot-c /@sunshine-rollback; dl; check "deadline: the kept copy is left alone" [ ! -e "$R/run/sunshine-forced-reboot" ]
reboot_as boot-d; echo failed > "$W/dm"; set_state try1; run confirm; check "confirm: a failed check is logged with its reason" grep -q 'try1: the login screen is not running' "$R/var/log/sunshine-bootguard.log"
echo active > "$W/dm"; set_state try1; run confirm; check "confirm: a good boot is logged" grep -q 'good: the update booted' "$R/var/log/sunshine-bootguard.log"
run status; check "status: shows the log" grep -q 'good: the update booted' "$W/out"
run disable; check "disable removes the deadline service" [ ! -e "$R/etc/systemd/system/sunshine-bootguard-deadline.service" ]

echo "bootguard: $pass passed, $fail failed"; [ $fail = 0 ]
