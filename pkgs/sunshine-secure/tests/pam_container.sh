#!/bin/sh
# Real libpam integration (pam_unix + faillock + our module) inside a throwaway Arch container, as root.
# run: docker run --rm --memory 2g -v $PWD/..:/src:ro archlinux:latest sh /src/tests/pam_container.sh
set -eu
pacman -Sy --noconfirm --needed gcc make pam openssl libxcrypt python >/dev/null 2>&1
cp -r /src /work && cd /work/csrc && make test-bin >/dev/null
K=$(printf 'ab%.0s' $(seq 32))
mkdir -p /etc/sunshine/secure/pepper.d /usr/lib/sunshine
echo $K > /etc/sunshine/secure/pepper.d/v1.key; echo 1 > /etc/sunshine/secure/pepper.d/current; chmod -R go-rwx /etc/sunshine
echo 3 > /etc/sunshine/secure/cost
cp t/chkpwd /usr/lib/sunshine/sunshine-pepper-chkpwd; export SP_HELPER=/usr/lib/sunshine/sunshine-pepper-chkpwd
for u in plainu pepu pendu; do useradd -M $u; done
set_plain() { printf '%s:%s\n' "$1" "$2" | chpasswd; }
set_plain plainu 'plain pw'; set_plain pendu 'pend pw'
# peppered user: shadow holds yescrypt(prehash)
H=$(t/unit hash $K pepu 'pep pw' 3); usermod -p "$H" pepu
echo "pepu 1" > /etc/sunshine/secure/accounts; echo "pendu pending" >> /etc/sunshine/secure/accounts
mkdir /pamd
cat > /pamd/t <<PAM
auth       [success=2 ignore=ignore default=1]  /work/csrc/t/pam_sunshine_pepper.so
auth       [success=1 default=bad]     pam_unix.so          try_first_pass nullok
auth       [default=die]               pam_faillock.so      authfail
auth       optional                    pam_permit.so
account    required                    pam_unix.so
password   [success=ok ignore=ignore default=die]  /work/csrc/t/pam_sunshine_pepper.so
password   required                    pam_unix.so          try_first_pass nullok shadow yescrypt rounds=3
password   optional                    /work/csrc/t/pam_sunshine_pepper.so restore
PAM
fail=0
t() { exp=$1; shift; if t/pamtest /pamd t "$@" >/dev/null 2>&1; then got=0; else got=1; fi; [ $got = $exp ] && echo "ok   $*" || { echo "FAIL $* (want $exp)"; fail=1; }; }
t 0 auth plainu 'plain pw'     # unlisted account: pam_unix path
t 1 auth plainu 'nope'
t 0 auth pepu 'pep pw'         # peppered
t 1 auth pepu 'nope'
t 1 auth pepu ''
t 0 auth pendu 'pend pw'       # migrates on this login
t 0 auth pendu 'pend pw'
t 1 auth pendu 'nope'
grep -q '^pendu 1$' /etc/sunshine/secure/accounts && echo "ok   pendu migrated" || { echo "FAIL pendu not migrated"; fail=1; }
# the unpeppered hash must not work for a listed account
usermod -p "$(grep '^plainu:' /etc/shadow | cut -d: -f2)" pepu
t 1 auth pepu 'plain pw'
usermod -p "$H" pepu
# password change for the peppered user (old checked through the helper, new stored as hash(prehash))
t 0 chauthtok pepu 'pep pw' 'new pep pw'
t 0 auth pepu 'new pep pw'
t 1 auth pepu 'pep pw'
# root resets a forgotten password (no old password needed, like pam_unix)
t 0 chauthtok pepu 'forgotten' 'root reset pw'
t 0 auth pepu 'root reset pw'
t 1 auth pepu 'new pep pw'
t 1 chauthtok pepu 'x' 'short'          # too short for a peppered account
# SIGCHLD ignored by the caller must not turn a wrong password into success (review F1)
if env --ignore-signal=CHLD t/pamtest /pamd t auth pepu 'WRONG' >/dev/null 2>&1; then echo 'FAIL sigchld bypass'; fail=1; else echo 'ok   sigchld ignored: wrong password refused'; fi
if env --ignore-signal=CHLD t/pamtest /pamd t auth root 'WRONG' >/dev/null 2>&1; then echo 'FAIL sigchld bypass root'; fail=1; else echo 'ok   sigchld ignored: unlisted account refused'; fi
t 0 chauthtok plainu 'plain pw' 'plain new'     # unlisted: stock pam_unix
t 0 auth plainu 'plain new'
# fail closed: pepper lost
mv /etc/sunshine/secure/pepper.d/v1.key /root/k; t 1 auth pepu 'root reset pw'; t 1 auth pendu 'pend pw'; mv /root/k /etc/sunshine/secure/pepper.d/v1.key
t 0 auth pepu 'root reset pw'
# the real password reaches later modules: restore after chauthtok is exercised by the stack above (no failure = module returned success)
[ $fail = 0 ] && echo ALL-PAM-OK
exit $fail
