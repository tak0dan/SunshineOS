#!/usr/bin/env bash
# Unit test of sunshine-doctor's restore-point parts: the two blocks are cut out of the script and run with fake commands. No root, no system access.
cd "$(dirname "$0")/.."; D=profile/airootfs/usr/local/bin/sunshine-doctor; pass=0; fail=0
check() { local n=$1; shift; if "$@"; then pass=$((pass+1)); else fail=$((fail+1)); echo "FAIL: $n"; cat "$W/out" "$W/log"; fi; }
first=$(sed -n '/^# a restore-point tool saved for another/,/^if \[ \$FIX = 1 \] && \[ \$LIVE = 0 \] && \[ -z/{/\[ -z/!p}' "$D")
second=$(sed -n '/^sec "Restore points"/,/^if \[ -x \/usr\/local\/bin\/sunshine-declare/{/sunshine-declare/!p}' "$D")
[ -n "$first" ] && [ -n "$second" ] || { echo "blocks not found in $D"; exit 1; }
run() { # fix fs saved after [off_reason]
  W=$(mktemp -d); : > "$W/log"; echo "$3" > "$W/saved"; printf '%s\n' "${5:-}" > "$W/conf"
  ( FIX=$1; LIVE=0; RESCUE=0; fs_now=$2; after=$4
    sec() { :; }; ok() { echo "ok $*"; }; warn() { echo "warn $*"; }; bad() { echo "bad $*"; }; fx() { echo "fixed $*"; }; loc() { printf %s "$*"; }
    findmnt() { echo "$fs_now"; }
    sunshine-snapshot() { case $1 in backend) cat "$W/saved";; reconcile) echo reconcile >> "$W/log"; echo "$after" > "$W/saved";; esac; }
    systemctl() { echo "systemctl $*" >> "$W/log"; }; timeshift() { :; }; snapper() { :; }; pacman() { :; }
    eval "$first"; eval "${second//\/etc\/sunshine\/snapshots.conf/$W\/conf}" ) > "$W/out" 2>&1
}
run 1 ext4 snapper timeshift;   check "--fix calls reconcile" grep -qx reconcile "$W/log"; check "--fix reports the change" grep -q 'fixed.*snapper -> timeshift' "$W/out"
run 0 ext4 snapper snapper;     check "check only: no reconcile" bash -c "! grep -q reconcile $W/log"; check "check only: mismatch reported" grep -q '^bad restore points are set to snapper' "$W/out"
check "mismatch: nothing enabled" bash -c "! grep -q 'enable --now' $W/log"
run 0 btrfs timeshift timeshift; check "timeshift on btrfs reported" grep -q '^bad restore points are set to timeshift' "$W/out"
run 1 btrfs none none;          check "own none: respected" grep -q '^ok restore points are switched off' "$W/out"; check "own none: no timers enabled" bash -c "! grep -q enable $W/log"
run 1 ext4 none none OFF_REASON=setup; check "setup's none: warned" grep -q '^warn restore points are off because' "$W/out"
run 1 overlay snapper snapper;  check "booted snapshot: only a warning" bash -c "grep -q 'snapshot) is booted' $W/out && ! grep -q '^bad' $W/out && ! grep -q enable $W/log"
echo "passed $pass, failed $fail"; [ $fail = 0 ]
