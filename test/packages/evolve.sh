# sunshine-evolve on the machine it runs in (throw-away container). REAL=1 also applies. Needs stagea.py beside it.
export LANG=en_US.UTF-8; fail=0; here=$(dirname "$0")
ok(){ echo "  ok   $*"; }; bad(){ echo "  FAIL $*"; fail=1; }
W=/tmp/sa; rm -rf $W; python3 $here/stagea.py $W || exit 1
T="--trust-index $W/index.json --trust-policy $W/policy.json --trust-keyring $W/trust.kbx"
echo "--- check --unverified"; sunshine-evolve --check --unverified >/tmp/check.log 2>&1 && ok check || bad "check rc=$?"; head -c 1800 /tmp/check.log
echo "--- plan"; sunshine-evolve --plan --unverified >/tmp/plan.log 2>&1; echo rc=$?; head -c 2500 /tmp/plan.log
sunshine-evolve --apply >/tmp/n.log 2>&1; [ $? = 3 ] && ok "apply without trust refused" || bad "apply without trust not refused"
sed 's/1.0-wsl131-test/9.9-tampered/' $W/index.json > $W/bad.json
sunshine-evolve --apply --trust-index $W/bad.json --trust-policy $W/policy.json --trust-keyring $W/trust.kbx >/tmp/n.log 2>&1; [ $? = 3 ] && ok "tampered index refused" || bad "tampered index accepted"
echo "--- apply --dry-run"; sunshine-evolve --apply --dry-run $T $DECIDE >/tmp/dry.log 2>&1; echo rc=$?; tail -c 2000 /tmp/dry.log
if [ "${REAL:-0}" = 1 ]; then
  echo "--- apply"; timeout 1700 sunshine-evolve --apply $T $DECIDE >/tmp/apply.log 2>&1; rc=$?; echo rc=$rc; tail -c 3500 /tmp/apply.log; [ $rc = 0 ] && ok apply || bad "apply rc=$rc"
  echo "--- verify"; sunshine-evolve --verify $T >/tmp/verify.log 2>&1; echo rc=$?; tail -c 1500 /tmp/verify.log
  echo "--- second apply"; timeout 900 sunshine-evolve --apply $T $DECIDE >/tmp/apply2.log 2>&1; echo rc=$?; tail -c 1200 /tmp/apply2.log
  echo "--- history"; sunshine-evolve --history --unverified | head -30
fi
exit $fail
