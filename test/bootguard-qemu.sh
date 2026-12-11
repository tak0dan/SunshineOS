#!/usr/bin/env bash
# The boot guard initramfs hook in QEMU: real mkinitcpio init + build, static busybox, host kernel, serial log.
# Needs a prepared dir (BOOTGUARD_QEMU_SRC) with mkinitcpio/ (git clone) and busybox-1.36.1/ (patched source).
set -u
here=$(cd "$(dirname "$0")" && pwd); top=$(dirname "$here")
G=${SUNSHINE_BOOTGUARD:-$top/overlay/system/usr/local/bin/sunshine-bootguard}
SRC=${BOOTGUARD_QEMU_SRC:-/tmp/tmp.NZWleBbLVq}
KERNEL=${BOOTGUARD_QEMU_KERNEL:-/boot/vmlinuz-linux-zen}
WAIT=5
LIMIT=10
pass=0; fail=0
check() { local n=$1; shift; if "$@"; then pass=$((pass+1)); echo "ok:   $n"; else fail=$((fail+1)); echo "FAIL: $n"; fi; }
skip() { echo "bootguard-qemu: skipped: $*"; exit 0; }

for c in qemu-system-x86_64 gcc make bsdtar gzip timeout mkfifo; do command -v "$c" >/dev/null || skip "$c is missing"; done
[ -r "$KERNEL" ] || skip "$KERNEL is not readable"
[ -f "$G" ] || skip "$G not found"
[ -f "$SRC/mkinitcpio/mkinitcpio" ] && [ -f "$SRC/mkinitcpio/init" ] || skip "$SRC/mkinitcpio is missing"
[ -f "$SRC/busybox-1.36.1/Makefile" ] || skip "$SRC/busybox-1.36.1 is missing"

T=$(mktemp -d -t bootguard-qemu.XXXXXX) || exit 1
vmpid=''
cleanup() { [ -z "$vmpid" ] || kill "$vmpid" 2>/dev/null; rm -rf "$T"; }
trap cleanup EXIT

BB=$SRC/busybox-1.36.1/busybox
if ! [ -x "$BB" ] || ldd "$BB" >/dev/null 2>&1; then
  # the Arch config does not build against current kernel headers while the tc applet is on; tc is not needed here
  sed -i 's/^CONFIG_TC=y/# CONFIG_TC is not set/; /^CONFIG_FEATURE_TC_INGRESS=/d' "$SRC/busybox-1.36.1/.config"
  yes '' | make -C "$SRC/busybox-1.36.1" CC=gcc oldconfig >/dev/null 2>&1
  make -C "$SRC/busybox-1.36.1" CC=gcc -j"$(nproc)" >"$T/busybox-build.log" 2>&1 || tail -20 "$T/busybox-build.log"
fi
check "static busybox is available" bash -c '[ -x "$1" ] && ! ldd "$1" >/dev/null 2>&1' _ "$BB"
[ -x "$BB" ] || { echo "bootguard-qemu: $pass passed, $fail failed"; exit 1; }
echo "busybox:    $("$BB" 2>&1 | head -1)"
echo "mkinitcpio: git $(git -C "$SRC/mkinitcpio" log -1 --format='%h %cs' 2>/dev/null)"
echo "kernel:     $KERNEL"

# mkinitcpio library dir: a copy of the clone with the meson placeholders filled in, base pointed at our busybox
L=$T/lib; mkdir -p "$L/hooks" "$L/install" "$T/stub" "$T/etc/initcpio/hooks" "$T/etc/initcpio/install" "$T/etc/mkinitcpio.conf.d" "$T/root/lib/modules/test-kernel"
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

# the hook files exactly as sunshine-bootguard writes them (same text, same umask-default mode); only the wait is shortened
umask 022
awk "/^BUILDFILE\$/{f=0} f{print} /<<'BUILDFILE'/{f=1}" "$G" > "$T/etc/initcpio/install/sunshine-bootguard"
awk "/^RUNFILE\$/{f=0} f{print} /<<'RUNFILE'/{f=1}" "$G" > "$T/etc/initcpio/hooks/sunshine-bootguard"
sed -n "s/.*printf '%s\\\\n' '\\(HOOKS+=(sunshine-bootguard)\\)'.*/\\1/p" "$G" > "$T/etc/mkinitcpio.conf.d/zz-sunshine-bootguard.conf"
sed -i -e "s/local wait=120 /local wait=$WAIT /" -e "s/local limit=300 /local limit=$LIMIT /" "$T/etc/initcpio/hooks/sunshine-bootguard"
printf '%s\n' 'HOOKS=(base)' 'COMPRESSION=gzip' > "$T/etc/mkinitcpio.conf"
check "hook files extracted from the tool" bash -c "grep -q run_emergencyhook '$T/etc/initcpio/hooks/sunshine-bootguard' && grep -q add_runscript '$T/etc/initcpio/install/sunshine-bootguard' && grep -q 'local wait=$WAIT ' '$T/etc/initcpio/hooks/sunshine-bootguard' && grep -q 'local limit=$LIMIT ' '$T/etc/initcpio/hooks/sunshine-bootguard' && [ -s '$T/etc/mkinitcpio.conf.d/zz-sunshine-bootguard.conf' ]"

cat > "$T/stub/grub-editenv" <<'S'
#!/bin/sh
[ "$1" = /boot/efi/sunshine/bootstate ] && [ "$2" = list ] || exit 1
echo "stub $*" >> "$STUBLOG"
[ -z "$BOOTGUARD_FAKE_STATE" ] || echo "sun_state=$BOOTGUARD_FAKE_STATE"
S
chmod 755 "$T/stub/grub-editenv"

# build NAME STATE [HOOKS]: image $T/NAME.img made while grub-editenv reports sun_state=STATE, HOOKS=(base HOOKS) plus the drop-in
build() {
  local c=$T/etc/$1.conf
  mkdir -p "$c.d"; cp "$T/etc/mkinitcpio.conf.d/zz-sunshine-bootguard.conf" "$c.d/"
  printf '%s\n' "HOOKS=(base ${3:-})" 'COMPRESSION=gzip' > "$c"
  STUBLOG=$T/$1.stub BOOTGUARD_FAKE_STATE=$2 MKINITCPIO_LIBRARY=$L MKINITCPIO_CONF=$c \
    MKINITCPIO_HOOKS=${HD:-$T/etc/initcpio/hooks}:$L/hooks MKINITCPIO_INSTALL=$T/etc/initcpio/install:$L/install \
    "$L/mkinitcpio" -k test-kernel -r "$T/root" -g "$T/$1.img" >"$T/$1.build" 2>&1
}
not() { ! "$@"; }
inimg() { bsdtar -tf "$T/$1.img" 2>/dev/null | grep -qx '\(\./\)\?hooks/sunshine-bootguard'; }

build armed armed; build good good; build empty ''
check "armed image built" test -s "$T/armed.img"
check "good image built" test -s "$T/good.img"
check "build consulted grub-editenv on the bootstate file" grep -q 'stub /boot/efi/sunshine/bootstate list' "$T/armed.stub"
check "armed: the hook is in the initramfs" inimg armed
check "armed: init will run it as emergency hook" bash -c "bsdtar -xOf '$T/armed.img' config | grep -q 'EMERGENCYHOOKS=.*sunshine-bootguard'"
check "state good: the hook is not in the initramfs" not inimg good
check "no state: the hook is not in the initramfs" not inimg empty
for s in try1 try2 try3; do build "s$s" "$s"; check "state $s: the hook is in the initramfs" inimg "s$s"; done
if ! [ -s "$T/armed.img" ] || ! inimg armed; then
  echo "--- armed build output:"; sed 's/^/    /' "$T/armed.build"
  echo "bootguard-qemu: $pass passed, $fail failed"; exit 1
fi

accel=tcg; [ -w /dev/kvm ] && accel=kvm
msgre='Sunshine OS boot guard: the system did not start'

# vm NAME IMAGE LIMIT FEED EXTRA: boots IMAGE; FEED=enter types Enter after the guard message; sets rc (124 = still running at LIMIT) and log
vm() {
  local fifo=$T/$1.in feeder='' i
  log=$T/$1.log; mkfifo "$fifo"; : > "$log"
  timeout -k 2 "$3" qemu-system-x86_64 -machine q35 -accel "$accel" -cpu max -m 512 -display none -serial stdio -monitor none -no-reboot \
    -kernel "$KERNEL" ${VMARGS:-} -initrd "$T/$2.img" -append "console=ttyS0 panic=5 root=${ROOT:-/dev/doesnotexist} rootdelay=1 loglevel=4 ${5:-}" \
    <>"$fifo" >"$log" 2>&1 &
  vmpid=$!
  if [ "$4" = enter ]; then
    ( for i in $(seq 1 300); do grep -q "$msgre" "$log" && { sleep 1; printf '\n' > "$fifo"; break; }; sleep 0.2; done ) &
    feeder=$!
  fi
  wait "$vmpid"; rc=$?; vmpid=''
  [ -z "$feeder" ] || { kill "$feeder" 2>/dev/null; wait "$feeder" 2>/dev/null; }
  return 0
}
logged() { grep -q "$1" "$log"; }
vm_stays() { [ "$rc" = 124 ]; }

echo "qemu accel: $accel"

start=$SECONDS
vm armed armed 60 none
echo "--- armed, nobody there (rc=$rc, $((SECONDS-start)) s):"; grep -a -i -E 'boot guard|Restarting|emergency|Failed to mount|rootfs|panic' "$log" | sed 's/^/    /'
check "armed: guard message is printed" logged "$msgre"
check "armed: message says how long it waits" logged "Restarting in $WAIT seconds"
check "armed: the hook reaches its restart" logged 'boot guard: restarting'
check "armed: qemu ended by itself (the VM restarted)" test "$rc" = 0
check "armed: the kernel logged the restart" logged 'reboot: Restarting system'

start=$SECONDS
vm good good $((WAIT+20)) none
echo "--- state good (rc=$rc, $((SECONDS-start)) s):"; grep -a -i -E 'boot guard|Restarting|emergency|Failed to mount|rootfs|panic' "$log" | sed 's/^/    /'
check "good: reached the emergency shell" logged 'You are now being dropped into an emergency shell'
check "good: no guard message" not logged "$msgre"
check "good: the VM stays in the shell" vm_stays

start=$SECONDS
vm enter armed $((WAIT+20)) enter
echo "--- armed, Enter typed (rc=$rc, $((SECONDS-start)) s):"; grep -a -i -E 'boot guard|Restarting|emergency|Failed to mount|rootfs|panic' "$log" | sed 's/^/    /'
check "enter: guard message is printed" logged "$msgre"
check "enter: no restart message" not logged "boot guard: restarting"
check "enter: the shell prompt is up" logged 'rootfs'
check "enter: the VM stays in the shell" vm_stays

start=$SECONDS
vm brk armed $((WAIT+20)) none break=premount
echo "--- armed, break=premount (rc=$rc, $((SECONDS-start)) s):"; grep -a -i -E 'boot guard|Restarting|emergency|Failed to mount|rootfs|panic|break' "$log" | sed 's/^/    /'
check "break: pre-mount break was taken" logged 'Pre-mount break requested'
check "break: no guard message" not logged "$msgre"
check "break: the VM stays in the shell" vm_stays


show() { grep -a -i -E "$1" "$log" | sed 's/^/    /'; }
nomsg='made no progress'

# fixture hooks: hanghook never returns; fakecrypt / slowtool run the same 40 s script under the name cryptsetup / slowtool
mkdir -p "$T/fake" "$T/etc/initcpio/hooks-nc"
printf '%s\n' '#!/usr/bin/ash' 'sleep 40' > "$T/fake/cryptsetup"; cp "$T/fake/cryptsetup" "$T/fake/slowtool"
printf '%s\n' '#!/usr/bin/ash' 'run_hook() {' '    echo HANG-HOOK-RUNNING' '    sleep 1000' '}' > "$T/etc/initcpio/hooks/hanghook"
for n in fakecrypt:cryptsetup slowtool:slowtool; do
  printf '%s\n' '#!/usr/bin/ash' 'run_hook() {' '    echo FAKE-TOOL-START' "    /usr/bin/${n#*:}" '    echo FAKE-TOOL-DONE' '}' > "$T/etc/initcpio/hooks/${n%%:*}"
  printf '%s\n' 'build() {' '    add_runscript' "    add_file '$T/fake/${n#*:}' /usr/bin/${n#*:} 755" '}' > "$T/etc/initcpio/install/${n%%:*}"
done
printf '%s\n' 'build() {' '    add_runscript' '}' > "$T/etc/initcpio/install/hanghook"
build hang armed hanghook; build hanggood good hanghook; build crypt armed fakecrypt; build slow armed slowtool

start=$SECONDS
vm hang hang 60 none
echo "--- hang before the emergency shell, armed (rc=$rc, $((SECONDS-start)) s):"; show 'boot guard|HANG|Restarting|emergency|progress'
check "hang: the hanging hook ran" logged HANG-HOOK-RUNNING
check "hang: watchdog reports no progress" logged "$nomsg for $LIMIT seconds"
check "hang: the watchdog restarts" logged 'boot guard: restarting'
check "hang: the emergency shell was never reached" not logged "$msgre"
check "hang: qemu ended by itself (the VM restarted)" test "$rc" = 0
check "hang: the restart came within the limit plus slack" test $((SECONDS-start)) -le $((LIMIT+10+5))

start=$SECONDS
vm hanggood hanggood $((LIMIT+20)) none
echo "--- hang, state good (rc=$rc, $((SECONDS-start)) s):"; show 'boot guard|HANG|Restarting|emergency|progress'
check "hang good: the hanging hook ran" logged HANG-HOOK-RUNNING
check "hang good: no watchdog message" not logged "$nomsg"
check "hang good: the VM stays hung" vm_stays

start=$SECONDS
vm crypt crypt 90 none
echo "--- fake cryptsetup runs 40 s, limit $LIMIT (rc=$rc, $((SECONDS-start)) s):"; show 'boot guard|FAKE|Restarting|emergency|progress'
check "cryptsetup: the fake tool started and finished" bash -c "grep -q FAKE-TOOL-START '$log' && grep -q FAKE-TOOL-DONE '$log'"
check "cryptsetup: no 'made no progress' while it ran" not logged "$nomsg"
check "cryptsetup: the normal flow went on afterwards" logged "$msgre"
check "cryptsetup: it really ran longer than the limit" test $((SECONDS-start)) -gt 40

start=$SECONDS
vm slow slow 60 none
echo "--- control: same script named slowtool (rc=$rc, $((SECONDS-start)) s):"; show 'boot guard|FAKE|Restarting|emergency|progress'
check "control: another name is a hang and restarts" logged "$nomsg for $LIMIT seconds"
check "control: qemu ended by itself" test "$rc" = 0

# a real root: busybox as /bin/busybox, /sbin/init prints, waits past the limit, powers off
# (the wait is a loop on /proc/uptime: busybox sleep runs inside PID 1's ash and a SIGCHLD from the stopped watchdog ends it early)
if ! command -v mke2fs >/dev/null; then
  echo "skipped: real system case (mke2fs is missing)"
else
  r=$T/rootdir; mkdir -p "$r/bin" "$r/sbin" "$r/proc" "$r/sys" "$r/dev" "$r/run" "$r/etc"
  cp "$BB" "$r/bin/busybox"; ln -s busybox "$r/bin/sleep"; ln -s busybox "$r/bin/poweroff"
  printf '%s\n' '#!/bin/busybox ash' 'export PATH=/bin' 'echo REAL-SYSTEM-UP' 'read up _ < /proc/uptime' 'end=$((${up%.*} + 30))' \
    'while [ "${up%.*}" -lt "$end" ]; do sleep 1; read up _ < /proc/uptime; done' 'echo REAL-SYSTEM-STILL-UP' 'poweroff -f' > "$r/sbin/init"
  chmod 755 "$r/sbin/init"
  truncate -s 16M "$T/root.img" && mke2fs -q -t ext4 -F -E root_owner=0:0 -d "$r" "$T/root.img" >"$T/mke2fs.log" 2>&1
  check "root filesystem image made" test -s "$T/root.img"
  # virtio_blk and ext4 are built into the zen kernel, so the initramfs needs no modules
  build real armed
  sed '/^run_cleanuphook/,/^}/ s/^    sb_stop.*/    :/' "$T/etc/initcpio/hooks/sunshine-bootguard" > "$T/etc/initcpio/hooks-nc/sunshine-bootguard"
  HD=$T/etc/initcpio/hooks-nc build realnc armed
  check "real: the cleanup hook stops the watchdog" bash -c "bsdtar -xOf '$T/real.img' hooks/sunshine-bootguard | sed -n '/^run_cleanuphook/,/^}/p' | grep -q sb_stop"
  check "real, variant: the cleanup hook is disabled in this image" bash -c "! bsdtar -xOf '$T/realnc.img' hooks/sunshine-bootguard | sed -n '/^run_cleanuphook/,/^}/p' | grep -q sb_stop"
  for n in real realnc; do
    start=$SECONDS
    ROOT=/dev/vda VMARGS="-drive file=$T/root.img,if=virtio,format=raw,readonly=on" vm $n $n 70 none "rootfstype=ext4 ro"
    echo "--- real system, armed$([ $n = realnc ] && echo ', cleanup hook disabled') (rc=$rc, $((SECONDS-start)) s):"; show 'boot guard|REAL|Restarting|Power down|emergency|progress|mount'
    check "$n: the real system came up" logged REAL-SYSTEM-UP
    check "$n: it was still up after limit + slack" logged REAL-SYSTEM-STILL-UP
    check "$n: no 'made no progress' message" not logged "$nomsg"
    check "$n: no restart; qemu ended by the power off" bash -c "grep -q 'reboot: Power down' '$log' && ! grep -q 'Restarting system' '$log' && [ $rc = 0 ]"
    check "$n: it ran the full sleep" test $((SECONDS-start)) -ge 30
  done
fi

echo "bootguard-qemu: $pass passed, $fail failed ($SECONDS s)"; [ $fail = 0 ]
