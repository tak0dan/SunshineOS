#!/usr/bin/env bash
# Phase B (hold the VM slot): the installed Eirwen disk -> UEFI first boot, typed rebuild (+ssh), generations, rollback, BIOS boot of the SAME disk, UEFI again.
# Everything is recorded in $EIRWEN_E2E/logs/phase-boot.log; screenshots in $EIRWEN_E2E/shots.
set -uo pipefail
here=$(cd "$(dirname "$0")" && pwd); e2e="$here/e2e.py"
state=${EIRWEN_E2E:-/var/tmp/eirwen-e2e}; mkdir -p "$state/logs" "$state/shots"
exec > >(tee "$state/logs/phase-boot.log") 2>&1
user=eirwen-test; pass=eirwen-e2e-pass
fail=0
ok()   { echo "PASS  $*"; }
bad()  { echo "FAIL  $*"; fail=1; }
check() { local what=$1; shift; if "$@"; then ok "$what"; else bad "$what"; fi; }
guest() { EIRWEN_E2E_USER=$user "$e2e" ssh "$@"; }
sudo_guest() { guest "echo '$pass' | sudo -S -p '' bash -c $(printf '%q' "$1")"; }
wait_up() { EIRWEN_E2E_USER=$user "$e2e" wait-ssh "$1" "$user"; }

echo "== 1. fresh install, first boot, UEFI"
"$e2e" boot
sleep 150
"$e2e" shot "$state/shots/uefi-first-boot.png"
echo "-- typed login on tty2, then add ssh to configuration.nix and rebuild (also the changed-configuration test)"
"$e2e" key ctrl alt f2; sleep 3
"$e2e" type "$user"; "$e2e" key ret; sleep 2
"$e2e" type "$pass"; "$e2e" key ret; sleep 4
pub=$(cut -d' ' -f1,2 "$state/key.pub")
# the shipped configuration says `services.openssh.enable = false;`: flip it (a real edit of the manifesto) and authorise the test key
"$e2e" type "echo '$pass' | sudo -S -p '' sed -i -e 's|services.openssh.enable = false|services.openssh.enable = true|' -e 's|^  system.stateVersion|  users.users.$user.openssh.authorizedKeys.keys = [ \"$pub\" ];\n  system.stateVersion|' /etc/nixos/configuration.nix"
"$e2e" key ret; sleep 3
"$e2e" type "echo '$pass' | sudo -S -p '' nixos-rebuild switch > /tmp/rebuild1.log 2>&1; echo done >> /tmp/rebuild1.log"
"$e2e" key ret
wait_up 900 && ok "ssh works after the typed rebuild" || bad "no ssh after the typed rebuild"
guest 'for i in $(seq 1 90); do grep -q "^done" /tmp/rebuild1.log && break; sleep 5; done; tail -5 /tmp/rebuild1.log'
check "first rebuild succeeded (switch finished)" guest 'grep -q "^done" /tmp/rebuild1.log && ! grep -qi "^error\|failed" /tmp/rebuild1.log'
check "UEFI firmware (efivars present)" guest 'test -d /sys/firmware/efi'
echo "-- facts"
guest 'cat /etc/os-release | head -3; cat /etc/sunshine/sun; findmnt -no SOURCE,FSTYPE,OPTIONS /; systemctl is-active display-manager; systemctl is-system-running; ls /etc/nixos; grep -c . /boot/grub/grub.cfg; ls /boot/efi/EFI /boot/efi/EFI/BOOT; readlink /run/current-system'
check "no flake files on the installed system" guest '! ls /etc/nixos | grep -qi flake'
check "plain channel, no flakes in nix.conf" guest '! grep -qi flakes /etc/nix/nix.conf'
check "stale Arch loader gone from the ESP" guest '! test -e /boot/efi/EFI/SunshineOS'
check "display manager is active" guest 'systemctl is-active display-manager'
sudo_guest 'nixos-rebuild list-generations 2>&1 | head -5' 
echo "== 2. second changed configuration, then rollback"
sudo_guest "sed -i 's|^  system.stateVersion|  environment.etc.\"eirwen-e2e-gen3\".text = \"gen3\";\n  system.stateVersion|' /etc/nixos/configuration.nix && nixos-rebuild switch 2>&1 | tail -3"
check "generation 3 is active (marker present)" guest 'test "$(cat /etc/eirwen-e2e-gen3)" = gen3'
g3=$(guest 'readlink /run/current-system')
sudo_guest 'nixos-rebuild switch --rollback 2>&1 | tail -3'
check "rollback removed the marker" guest '! test -e /etc/eirwen-e2e-gen3'
check "rollback changed the active system" test "$(guest 'readlink /run/current-system')" != "$g3"
check "ssh survived the rollback (generation 2 keeps it)" guest 'systemctl is-active sshd'
echo "-- reboot: the default entry must be the rolled-back generation"
sudo_guest 'systemctl reboot' || true
sleep 40; wait_up 600 && ok "rebooted" || bad "no ssh after reboot"
check "marker still absent after reboot" guest '! test -e /etc/eirwen-e2e-gen3'
check "GRUB lists the older generations" guest 'grep -c "menuentry" /boot/grub/grub.cfg | awk "{exit !(\$1>=3)}"'
"$e2e" shot "$state/shots/uefi-after-rollback.png"
sudo_guest 'systemctl poweroff' || true; sleep 15; "$e2e" stop
echo "== 3. SAME disk, BIOS firmware"
"$e2e" boot --bios; sleep 60
wait_up 900 && ok "BIOS boot: ssh" || { bad "BIOS boot: no ssh"; "$e2e" shot "$state/shots/bios-fail.png"; }
check "BIOS firmware (no efivars)" guest '! test -d /sys/firmware/efi'
check "BIOS boot reached the display manager" guest 'systemctl is-active display-manager'
"$e2e" shot "$state/shots/bios-boot.png"
sudo_guest 'systemctl poweroff' || true; sleep 15; "$e2e" stop
echo "== 4. SAME disk, UEFI again"
"$e2e" boot; sleep 60
wait_up 900 && ok "UEFI again: ssh" || bad "UEFI again: no ssh"
check "UEFI firmware again" guest 'test -d /sys/firmware/efi'
sudo_guest 'systemctl poweroff' || true; sleep 15; "$e2e" stop
echo "RESULT: $([ $fail = 0 ] && echo PASS || echo FAIL)"; exit $fail
