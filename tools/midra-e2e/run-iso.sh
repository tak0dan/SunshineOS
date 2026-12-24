#!/bin/bash
# One whole Midra ISO test (hold the VM slot):  flock /var/tmp/sunshine-vm-slot.lock tools/midra-e2e/run-iso.sh ISO [plain|luks]
# live boot -> repo scripts over the ISO's -> install -> UEFI boot + screenshot -> BIOS boot + screenshot. Logs and shots in $MIDRA_E2E/out.
set -uo pipefail
here=$(cd "$(dirname "$0")" && pwd); repo=$here/../..; v=$here/iso-e2e.py; ISO=${1:?iso}; mode=${2:-plain}
out=${MIDRA_E2E:-/var/tmp/midra-e2e}/out; mkdir -p "$out"; trap '"$v" stop --purge >/dev/null 2>&1' EXIT
"$v" live "$ISO" --fresh --size 30 || exit 1
for f in profile/airootfs/usr/local/lib/sunshine/midra-chroot.sh profile/airootfs/usr/local/lib/sunshine/midra-lib.sh profile/airootfs/usr/local/lib/sunshine/midra-update.sh; do
  "$v" push "$repo/$f" /usr/local/lib/sunshine/; done
"$v" push "$repo/profile/airootfs/usr/local/bin/sunshine-midra-install" /usr/local/bin/
"$v" push "$here/guest-install.sh" /root/; "$v" ssh "nohup /root/guest-install.sh $mode >/dev/null 2>&1 &"
start=$(date +%s)
while ! "$v" ssh 'grep -qE "INSTALL-(OK|FAILED)" /root/install.log' 2>/dev/null; do
  sleep 60; "$v" ssh 'tail -n1 /root/install.log; cat /mnt/var/lib/sunshine/midra/progress 2>/dev/null' 2>/dev/null | cut -c1-150
  [ $(( $(date +%s) - start )) -lt 14400 ] || { echo "install exceeded 4 h"; break; }
done
"$v" ssh 'cat /root/install.log' > "$out/install-$mode.log"; "$v" ssh 'cat /mnt/var/log/sunshine-midra.log' > "$out/chroot-$mode.log" 2>/dev/null
tail -3 "$out/install-$mode.log"; grep -q INSTALL-OK "$out/install-$mode.log" || exit 2
"$v" ssh 'poweroff' >/dev/null 2>&1; sleep 15; "$v" stop
for fw in uefi bios; do
  "$v" boot $([ $fw = bios ] && echo --bios); sleep 150
  [ "$mode" = luks ] && { "$v" type midra-test-pw; "$v" key ret; sleep 120; }
  "$v" shot "$out/$fw-$mode-boot.png"; sleep 30
  "$v" type midra-test-pw; "$v" key ret; sleep 90; "$v" shot "$out/$fw-$mode-login.png"
  "$v" stop
done
