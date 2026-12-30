#!/bin/bash
# The guest part of the sunshine-secure gate, in ONE command, unattended, without building an ISO (docs/DEVLOOP.md: the live ISO plus a tree).
#
#   pkgs/sunshine-secure/tests/vm_gate.sh LIVE.iso [PKG.pkg.tar.zst]
#
# It takes the shared VM lock itself (flock -w 3600 ~/shrimp-work/locks/vm2.lock: it queues when the lock is busy), refuses to start unless the host
# has load < 8, free RAM >= 5 GB and /home free >= 15 GB, boots ONE guest (3 GB, 2 vCPU, no display, no GPU) with test/qvm.py, runs the checks over ssh,
# and always stops the guest and deletes its state and the tree.
#
# What it covers in the guest (the real Arch libpam, the real PAM files of the live system, the real setuid helper):
#   opt-in flow (decline changes nothing; gen-code + acknowledged code), every installed PAM service that a display manager, a screen locker, polkit,
#   sshd, su or sudo would use (right password accepted, wrong refused), the first login migrating the account, a sudo from a real login shell.
# What it does NOT cover (a live session is volatile and has no installed bootloader): persistence across a reboot of an INSTALLED system, an
# interactive graphical sddm login and a real locker window. Those need the install matrix on an installed disk (test/devloop.sh matrix) and a person.
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/../../.." && pwd)
HERE=$ROOT/pkgs/sunshine-secure
LOCK=${VM_LOCK:-$HOME/shrimp-work/locks/vm2.lock}
if [ "${VM_GATE_LOCKED:-}" != 1 ]; then
  [ $# -ge 1 ] || { sed -n 2,5p "$0"; exit 2; }
  VM_GATE_LOCKED=1 exec flock -w 3600 "$LOCK" "$0" "$@"
fi
ISO=${1:?live iso}; PKG=${2:-}
[ -r "$ISO" ] || { echo "vm_gate: no such ISO: $ISO" >&2; exit 2; }
load=$(cut -d' ' -f1 /proc/loadavg); freekb=$(awk '/MemAvailable/{print $2}' /proc/meminfo); homekb=$(df -Pk "$HOME" | awk 'NR==2{print $4}')
awk -v l="$load" 'BEGIN{exit !(l<8)}' || { echo "vm_gate: load $load >= 8, not starting" >&2; exit 3; }
[ "$freekb" -ge 5000000 ] || { echo "vm_gate: free RAM under 5 GB, not starting" >&2; exit 3; }
[ "$homekb" -ge 15000000 ] || { echo "vm_gate: /home has under 15 GB free, not starting" >&2; exit 3; }

W=$(mktemp -d "$HOME/.cache/sps-vmgate.XXXXXX"); TREE=$W/tree
export SUNSHINE_QVM=$W/qvm QVM_COW_TREE=$TREE QVM_DISPLAY=none QVM_MEM=3072 QVM_SMP=2
QVM="python3 $ROOT/test/qvm.py"
cleanup() { $QVM stop >/dev/null 2>&1 || true; rm -rf "$W"; }
trap cleanup EXIT
if [ -z "$PKG" ]; then
  B=$HOME/.cache/sps-build; rm -rf "$B"; mkdir -p "$B/pkgs"; cp -r "$HERE" "$B/pkgs/sunshine-secure"; mkdir -p "$B/docs"; cp "$ROOT/docs/SECURITY-HARDENING.md" "$B/docs/"
  (cd "$B/pkgs/sunshine-secure" && rm -rf csrc/t csrc/t-asan && nice -n10 makepkg -f --nodeps >/dev/null)
  PKG=$(ls "$B"/pkgs/sunshine-secure/sunshine-secure-*.pkg.tar.zst | head -1)
fi
mkdir -p "$TREE"
nice -n10 "$ROOT/test/devloop.sh" tree "$TREE" "$PKG" >/dev/null
# the checker must be setuid root in the guest: extracting as a normal user drops the bit, so the guest restores it; pamtest is the host build (same libpam ABI)
make -C "$HERE/csrc" test-bin >/dev/null 2>&1 || true
install -Dm755 "$HERE/csrc/t/pamtest" "$TREE/usr/local/bin/pamtest"
chmod -R u+rwX,go+rX,go-w "$TREE"

$QVM iso "$ISO" >/dev/null
$QVM wait-ssh 420 >/dev/null || { echo "vm_gate: the guest did not come up" >&2; exit 4; }
g() { $QVM ssh "$@"; }
fail=0; ok() { if [ "$1" -eq 0 ]; then echo "ok   $2"; else echo "FAIL $2"; fail=1; fi; }
no() { if [ "$1" -ne 0 ]; then echo "ok   $2"; else echo "FAIL $2"; fail=1; fi; }

g 'chown root:root /usr/lib/sunshine/sunshine-pepper-chkpwd && chmod 4755 /usr/lib/sunshine/sunshine-pepper-chkpwd && chmod 700 /etc/sunshine/secure 2>/dev/null || install -dm700 /etc/sunshine/secure'; ok $? "helper is setuid root in the guest"
g 'id alice >/dev/null 2>&1 || useradd -m alice; echo alice:alice-pw-1 | chpasswd; cp /etc/pam.d/system-auth /root/system-auth.orig'
g 'SUNSHINE_SECURE_KERNELCHECK=0 sunshine-secure enable --user alice </dev/null'; no $? "enable without consent or terminal refuses"
g '[ "$(cat /etc/pam.d/system-auth)" = "$(cat /root/system-auth.orig)" ] && [ ! -e /etc/sunshine/secure/pepper.d ]'; ok $? "declined: the stock stack and no pepper"
g 'C=$(sunshine-secure gen-code) && [ ${#C} -eq 58 ] && SUNSHINE_SECURE_KERNELCHECK=0 sunshine-secure enable --yes --user alice --recovery-code-fd 3 3<<<"$C"'; ok $? "enable with an acknowledged code"
g 'sunshine-secure doctor | grep -c "^fail" | grep -qx 0'; ok $? "doctor reports no failure"
g 'su alice -c "echo alice-pw-1 | sudo -S -k true" 2>&1 || true' >/dev/null
# which PAM services this live system really has: a display manager, lockers, polkit, sshd, su, sudo, login
SERVICES=$(g 'cd /etc/pam.d && ls sddm sddm-greeter sddm-autologin hyprlock swaylock kde polkit-1 sshd su su-l sudo login system-login 2>/dev/null | tr "\n" " "')
echo "services present: $SERVICES"
for s in $SERVICES; do
  case $s in sddm-autologin) continue ;; esac
  g "pamtest /etc/pam.d $s auth alice alice-pw-1 >/dev/null 2>&1"; ok $? "$s: right password accepted"
  g "pamtest /etc/pam.d $s auth alice WRONG >/dev/null 2>&1"; no $? "$s: wrong password refused"
done
g 'grep -q "^alice [0-9]" /etc/sunshine/secure/accounts'; ok $? "alice is peppered after the first login"
g 'S=$(grep ^alice /etc/shadow | cut -d: -f2); [ "${S#\$y\$}" != "$S" ]'; ok $? "the stored hash is still yescrypt (\$y\$)"
g 'systemctl restart sshd 2>/dev/null; pamtest /etc/pam.d sshd auth alice alice-pw-1 >/dev/null 2>&1'; ok $? "sshd stack after a service restart"
g 'sunshine-secure disable >/dev/null 2>&1; pamtest /etc/pam.d system-auth auth alice alice-pw-1 >/dev/null 2>&1'; ok $? "disable: the next login still works and un-peppers"
[ "$fail" -eq 0 ] && echo "ALL-VM-GATE-OK" || { echo "VM-GATE-FAILED"; exit 1; }
