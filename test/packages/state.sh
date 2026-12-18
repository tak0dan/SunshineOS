# sunshine-state on an installed system: real pacman, a throw-away signing key, a local file:// release
export LANG=en_US.UTF-8; fail=0
ok(){ echo "  ok   $*"; }; bad(){ echo "  FAIL $*"; fail=1; }
pacman-key --init >/dev/null 2>&1; pacman-key --populate >/dev/null 2>&1; pacman -Syu --noconfirm >/tmp/syu.log 2>&1 && echo "system brought up to date first (state refuses to start when old packages are not cached)" || { tail -5 /tmp/syu.log; }
export GNUPGHOME=/tmp/pubkey; mkdir -p -m700 $GNUPGHOME
gpg --batch --passphrase '' --quick-generate-key 'wsl131 throwaway <t@example.invalid>' default sign never >/dev/null 2>&1
FP=$(gpg --with-colons --list-secret-keys | awk -F: '/^fpr:/{print $10; exit}')
mkdir -p /usr/share/sunshine-state
printf '{"channel":"stable","accepted":["%s"]}\n' $FP > /usr/share/sunshine-state/trust.json
gpg --armor --export $FP > /usr/share/sunshine-state/test.asc
W=/tmp/w; rm -rf $W; mkdir -p $W/tree
printf '[s]\nvalue=1\n' > $W/tree/x.conf; printf 'hello\n' > $W/tree/motd
spec(){ cat > $W/spec.json <<S
{"channel":"stable","serial":$1,"release":"$2","keys":{"accepted":["$FP"],"revoked":[]},
 "packages":{"required":[$3],"default":[],"tombstones":[]},
 "files":[{"path":"/etc/sunshine/wsl131.conf","class":"managed","source":"x.conf","validator":"ini"},
          {"path":"/etc/sunshine/wsl131-motd","class":"distro","source":"motd"}],
 "steps":[],"limits":{"root_free_mb":100,"boot_free_mb":0,"esp_free_mb":0}}
S
rm -rf $W/out; sunshine-state-release build $W/spec.json $W/tree $W/out && sunshine-state-release sign $W/out --key $FP --gnupghome /tmp/pubkey; }
unset GNUPGHOME
S="--source $W/out"
spec 1 t.1 '"figlet"' && ok "release 1 built and signed" || bad "release build"
sunshine-state status
sunshine-state check $S && ok check || bad "check rc=$?"
sunshine-state apply $S && ok "apply release 1" || bad "apply rc=$?"
pacman -Q figlet >/dev/null && ok "required package installed" || bad "tree missing"
cat /etc/sunshine/wsl131.conf /etc/sunshine/wsl131-motd
printf '[s]\nvalue=user\n' > /etc/sunshine/wsl131.conf; echo tampered > /etc/sunshine/wsl131-motd
printf '[s]\nvalue=2\n' > $W/tree/x.conf; spec 2 t.2 '"figlet","cowsay"'
sunshine-state apply $S && ok "apply release 2" || bad "apply 2 rc=$?"
grep -qx value=user /etc/sunshine/wsl131.conf && ok "user value kept" || bad "user value lost"
ls /etc/sunshine/wsl131.conf*; sunshine-state conflicts
grep -qx hello /etc/sunshine/wsl131-motd && ok "distro file restored" || bad "distro file not restored"
sunshine-state rollback && ok rollback || bad "rollback rc=$?"
grep -qx tampered /etc/sunshine/wsl131-motd && ok "rollback restored pre-update file" || bad "rollback did not restore"
pacman -Q cowsay >/dev/null 2>&1 && bad "cowsay still installed after rollback" || ok "cowsay removed by rollback"
sunshine-state history; sunshine-state status
spec 3 t.3 '"figlet"'; sed -i 's/t\.3/t.X/' $W/out/target.json
sunshine-state apply $S; [ $? != 0 ] && ok "tampered release refused" || bad "tampered release applied"
spec 1 t.1 '"figlet"'; sunshine-state apply $S; [ $? != 0 ] && ok "old serial refused" || bad "old serial accepted"
exit $fail
