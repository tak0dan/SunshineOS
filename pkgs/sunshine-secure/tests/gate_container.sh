#!/bin/sh
# Real-binary gate in a throwaway Arch container (root, real /etc/pam.d, the INSTALLED setuid helper, real sudo/su/passwd/sshd).
# run: docker run --rm --memory 2g -v $PKGDIR:/pkg:ro -v $PWD:/src:ro archlinux:latest sh /src/tests/gate_container.sh   ($PKGDIR holds sunshine-secure-*.pkg.tar.zst)
# Not covered here (needs a VM): pkexec/polkit (polkitd + dbus), a real display manager and screen locker, boot, TPM. See vm_gate.sh.
set -u
pacman -Sy --noconfirm --needed sudo openssh sshpass python python-cryptography gcc pam polkit dbus >/dev/null 2>&1
pacman -U --noconfirm /pkg/sunshine-secure-*.pkg.tar.zst >/dev/null 2>&1 || { echo "FAIL install"; exit 1; }
ls -l /usr/lib/sunshine/sunshine-pepper-chkpwd | cut -c1-10 | grep -q s && echo "ok   helper installed setuid" || { echo "FAIL not setuid"; exit 1; }
export SUNSHINE_SECURE_KERNELCHECK=0
fail=0
ok() { if [ "$1" = 0 ]; then echo "ok   $2"; else echo "FAIL $2"; fail=1; fi; }
no() { if [ "$1" != 0 ]; then echo "ok   $2"; else echo "FAIL $2"; fail=1; fi; }
for u in alice bob; do useradd -m -s /bin/sh $u; done
printf 'alice:alice-pw-1\nbob:bob-pw-1\n' | chpasswd
printf 'alice ALL=(ALL) ALL\nDefaults !tty_tickets\n' > /etc/sudoers.d/alice
cp /src/tests/ptydrive.py /usr/local/bin/ptydrive.py; chmod 755 /usr/local/bin/ptydrive.py
PD="python /usr/local/bin/ptydrive.py"
rb() { rm -rf /run/sunshine-secure; faillock --user alice --reset; faillock --user bob --reset; }   # the backoff is exercised on its own below
gcc -o /usr/local/bin/pamtest /src/csrc/pamtest.c -lpam 2>/dev/null
cp /etc/pam.d/system-auth /root/system-auth.orig
# declining is first-class: no consent, no change (stock Arch stays)
sunshine-secure enable --user alice >/root/enable.out 2>&1 </dev/null; no $? "enable without consent or terminal refuses"
$PD n -- sunshine-secure enable --user alice >/root/enable.out 2>&1; ok $? "answering no leaves the system alone (exit 0)"
[ ! -e /etc/sunshine/secure/pepper.d ] && [ "$(cat /etc/pam.d/system-auth)" = "$(cat /root/system-auth.orig)" ] && [ ! -d /run/sunshine-secure ]; ok $? "declined: no pepper, no PAM change"
$PD y ZZZZ -- sunshine-secure enable --user alice >/root/enable.out 2>&1; no $? "wrong acknowledgement refuses"
[ ! -e /etc/sunshine/secure/pepper.d ] && [ "$(cat /etc/pam.d/system-auth)" = "$(cat /root/system-auth.orig)" ]; ok $? "unacknowledged: still nothing written"
sunshine-secure enable --yes --user alice >/dev/null 2>&1 </dev/null; no $? "--yes without a terminal still needs an acknowledged code"
CODE=$(sunshine-secure gen-code); [ ${#CODE} -eq 58 ]; ok $? "gen-code prints a 58-character code and writes nothing"
sunshine-secure enable --yes --user alice --recovery-code-fd 3 3<<<"$CODE" >/root/enable.out 2>&1; ok $? "enable with the installer-acknowledged code (real Arch system-auth)"
grep -q 'pam_sunshine_pepper' /etc/pam.d/system-auth && ok 0 "stack edited" || ok 1 "stack edited"
# before the first login alice is "pending": plain hash still works and migrates
rb
su alice -c "echo alice-pw-1 | sudo -S -k id -u" >/dev/null 2>&1; ok $? "sudo alice (migrates on this login)"
grep -q '^alice 1$' /etc/sunshine/secure/accounts; ok $? "alice is peppered now"
rb
su alice -c "echo alice-pw-1 | sudo -S -k id -u" >/dev/null 2>&1; ok $? "sudo alice again"
rb; su alice -c "echo WRONG | sudo -S -k id -u" >/dev/null 2>&1; no $? "sudo alice wrong password refused"; echo "     (counter after one wrong sudo: $(cat /run/sunshine-secure/alice 2>/dev/null))"
su alice -c "echo WRONG | env --ignore-signal=CHLD sudo -S -k id -u" >/dev/null 2>&1; no $? "sudo with SIGCHLD ignored, wrong password refused"
su bob -c "echo WRONG | env --ignore-signal=CHLD sudo -S -k id -u" >/dev/null 2>&1; no $? "sudo bob (not in sudoers) refused"
rb
su bob -c "$PD WRONG -- su alice -c true" >/dev/null 2>&1; no $? "bob su alice wrong refused"
rb
su bob -c "$PD alice-pw-1 -- su alice -c true" >/dev/null 2>&1; ok $? "bob su alice right (unprivileged caller, setuid su, Arch su calls pam_unix directly: patched by apply-pam)"
# screen-locker style: a user-run PAM check against system-auth with the real setuid helper
printf 'auth include system-auth\naccount include system-auth\n' > /etc/pam.d/sunshine-lock
rb
su alice -c "pamtest /etc/pam.d sunshine-lock auth alice alice-pw-1" >/dev/null 2>&1; ok $? "locker-style check as alice (own password)"
su alice -c "pamtest /etc/pam.d sunshine-lock auth alice WRONG" >/dev/null 2>&1; no $? "locker-style wrong refused"
su alice -c "env --ignore-signal=CHLD pamtest /etc/pam.d sunshine-lock auth alice WRONG" >/dev/null 2>&1; no $? "locker-style wrong refused with SIGCHLD ignored"
su alice -c "pamtest /etc/pam.d sunshine-lock auth root WRONG" >/dev/null 2>&1; no $? "locker-style cannot check root with a wrong password"
# passwd
su alice -c "$PD alice-pw-1 new-alice-pw-2 new-alice-pw-2 -- passwd" >/dev/null 2>&1; ok $? "passwd as alice"
rb
su alice -c "echo new-alice-pw-2 | sudo -S -k id -u" >/dev/null 2>&1; ok $? "new password works"
su alice -c "echo alice-pw-1 | sudo -S -k id -u" >/dev/null 2>&1; no $? "old password refused"
$PD root-reset-pw-3 root-reset-pw-3 -- passwd alice >/dev/null 2>&1; ok $? "root passwd alice (no old password needed)"
rb
su alice -c "echo root-reset-pw-3 | sudo -S -k id -u" >/dev/null 2>&1; ok $? "root-reset password works"
# ssh with password
ssh-keygen -A >/dev/null 2>&1
printf 'UsePAM yes\nPasswordAuthentication yes\nPort 2222\nListenAddress 127.0.0.1\n' > /etc/ssh/sshd_config.d/99-test.conf
/usr/bin/sshd -f /etc/ssh/sshd_config; sleep 1
rb
sshpass -p root-reset-pw-3 ssh -p 2222 -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null alice@127.0.0.1 id -un >/dev/null 2>&1; ok $? "ssh password login alice"
sshpass -p WRONG ssh -p 2222 -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null alice@127.0.0.1 id -un >/dev/null 2>&1; no $? "ssh wrong password refused"
sshpass -p bob-pw-1 ssh -p 2222 -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null bob@127.0.0.1 id -un >/dev/null 2>&1; ok $? "ssh unlisted bob (pam_unix path)"
# forced password change over ssh (chage -d 0 -> PAM_CHANGE_EXPIRED_AUTHTOK in the root-run sshd)
rb; chage -d 0 alice
$PD root-reset-pw-3 root-reset-pw-3 forced-new-pw-5 forced-new-pw-5 -- ssh -tt -p 2222 -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null alice@127.0.0.1 true >/dev/null 2>&1; ok $? "ssh forced password change of a peppered user"
rb; su alice -c "echo forced-new-pw-5 | sudo -S -k id -u" >/dev/null 2>&1; ok $? "forced-change password works"
rb; su alice -c "echo root-reset-pw-3 | sudo -S -k id -u" >/dev/null 2>&1; no $? "old password refused after the forced change"
# polkit: pkexec -> polkit-agent-helper-1 (setuid) -> PAM service polkit-1 (needs polkitd on a system bus; no systemd in the container)
usermod -aG wheel alice
mkdir -p /run/dbus; dbus-uuidgen --ensure; dbus-daemon --system --fork >/dev/null 2>&1
/usr/lib/polkit-1/polkitd --no-debug >/dev/null 2>&1 &
sleep 2
rb; su alice -c "$PD forced-new-pw-5 -- pkexec /usr/bin/id -u" >/dev/null 2>&1; ok $? "pkexec as alice with the right password (setuid polkit helper, peppered account)"
rb; su alice -c "$PD WRONG -- pkexec /usr/bin/id -u" >/dev/null 2>&1; no $? "pkexec wrong password refused"
# backoff
for i in 1 2 3 4 5; do su alice -c "pamtest /etc/pam.d sunshine-lock auth alice WRONG" >/dev/null 2>&1; done
su alice -c "pamtest /etc/pam.d sunshine-lock auth alice forced-new-pw-5" >/dev/null 2>&1; no $? "backoff: right password blocked right after 5 wrong ones"
sleep 5; faillock --user alice --reset; su alice -c "pamtest /etc/pam.d sunshine-lock auth alice forced-new-pw-5" >/dev/null 2>&1; ok $? "backoff window over"
# rotate, recover, disable
sunshine-secure rotate >/dev/null 2>&1; ok $? "rotate"
rb
su alice -c "echo forced-new-pw-5 | sudo -S -k id -u" >/dev/null 2>&1; ok $? "login after rotation moves the account"
grep -q '^alice 2$' /etc/sunshine/secure/accounts; ok $? "alice on pepper v2"
sunshine-secure doctor >/root/doctor.out 2>&1; grep -q fail /root/doctor.out && { echo "FAIL doctor:"; grep fail /root/doctor.out; fail=1; } || echo "ok   doctor has no failures"
cp -r /etc/sunshine/secure /root/secure.bak; rm -f /etc/sunshine/secure/pepper.d/v1.key
rb
su alice -c "echo forced-new-pw-5 | sudo -S -k id -u" >/dev/null 2>&1; ok $? "v1 removed: v2 still enough"
rm -f /etc/sunshine/secure/pepper.d/v2.key
su alice -c "echo forced-new-pw-5 | sudo -S -k id -u" >/dev/null 2>&1; no $? "pepper lost: alice cannot log in (fail closed)"
su bob -c "echo bob-pw-1 | sudo -S -k id -u" >/dev/null 2>&1; no $? "bob still refused (not sudoer), root login unaffected:"
$PD forced-new-pw-5 -- su alice -c true >/dev/null 2>&1; ok $? "root can still su (no password needed)"
printf '#!/bin/sh\nexec python /usr/local/bin/ptydrive.py alice-recovered-4 alice-recovered-4 -- /usr/bin/passwd "$1"\n' > /usr/local/bin/passwd; chmod +x /usr/local/bin/passwd   # first in PATH: what `reset` runs
sunshine-secure reset alice >/dev/null 2>&1; ok $? "reset alice (root sets a new password)"; rm -f /usr/local/bin/passwd
sunshine-secure enable --yes --user alice --recovery-code-fd 3 3<<<"$(sunshine-secure gen-code)" >/dev/null 2>&1; ok $? "enable again after the keys were lost (new pepper, alice pending)"
grep -q '^alice pending$' /etc/sunshine/secure/accounts; ok $? "alice is listed as pending"
rb
su alice -c "echo alice-recovered-4 | sudo -S -k id -u" >/dev/null 2>&1; ok $? "alice logs in after reset (pending -> peppered)"
grep -Eq '^alice [0-9]+$' /etc/sunshine/secure/accounts; ok $? "alice is peppered now"
V0=$(awk '$1=="alice"{print $2}' /etc/sunshine/secure/accounts)
sunshine-secure rotate >/dev/null 2>&1; rb
[ "$(cat /etc/sunshine/secure/pepper.d/current)" -gt "$V0" ]; ok $? "rotation created a newer pepper than alice's"
su alice -c "$PD alice-recovered-4 after-rotate-pw-7 after-rotate-pw-7 -- passwd" >/dev/null 2>&1; ok $? "first passwd right after a rotation (the check rotates the account)"
rb; su alice -c "echo after-rotate-pw-7 | sudo -S -k id -u" >/dev/null 2>&1; ok $? "password set after rotation works"
[ "$(awk '$1=="alice"{print $2}' /etc/sunshine/secure/accounts)" = "$(cat /etc/sunshine/secure/pepper.d/current)" ]; ok $? "alice is on the current pepper after that passwd"
sunshine-secure disable >/dev/null 2>&1; rb
su alice -c "$PD after-rotate-pw-7 after-disable-pw-8 after-disable-pw-8 -- passwd" >/dev/null 2>&1; ok $? "first passwd right after disable (the check un-peppers the account)"
rb; su alice -c "echo after-disable-pw-8 | sudo -S -k id -u" >/dev/null 2>&1; ok $? "password set after disable works"
! grep -q '^alice ' /etc/sunshine/secure/accounts; ok $? "alice is no longer listed (plain hash)"
rb
su alice -c "echo after-disable-pw-8 | sudo -S -k id -u" >/dev/null 2>&1; ok $? "login after disable (plain hash again)"
sunshine-secure apply-pam --remove >/dev/null 2>&1; ok $? "apply-pam --remove allowed once nobody is peppered"
[ "$(cat /etc/pam.d/system-auth)" = "$(cat /root/system-auth.orig)" ]; ok $? "system-auth is byte-identical to the original"
rb
su alice -c "echo after-disable-pw-8 | sudo -S -k id -u" >/dev/null 2>&1; ok $? "stock stack works with the plain hash"
[ $fail = 0 ] && echo ALL-GATE-OK
exit $fail
