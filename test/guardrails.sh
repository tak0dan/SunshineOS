#!/usr/bin/env bash
# shellcheck disable=SC2034,SC2218 # colours are read by, and the functions come from, the eval-ed script
# Self-check of the guardrails in sunshine-update-run: low battery, a running package manager, booting from a restore point.
set -u
src=$(dirname "$0")/../overlay/system/usr/local/bin/sunshine-update-run
loc() { printf '%s' "$*"; }; bad() { echo "x $*" >&2; }; ok() { :; }; Y=; B=; N=
sun_conf() { local v=LB_${1}; printf '%s' "${!v:-$2}"; }
eval "$(sed -n '/^take_restore_point()/,/^}/p;/^ask_yes()/p;/^guard_secs()/p;/^have_tty()/p;/^preflight_blockers()/,/^}/p;/^overrule_blockers()/,/^}/p;/^low_battery_gate()/,/^}/p;/^PACMAN_LOCK=/p;/^lock_holders()/,/^}/p;/^pacman_lock_gate()/,/^}/p;/^random_code()/p;/^SNAPSHOT_BOOT_OK=/p;/^snapshot_boot_gate()/,/^}/p' "$src")"
T=$(mktemp -d); trap 'kill $(jobs -p) 2>/dev/null; rm -rf "$T"' EXIT
mkdir "$T/bin"; export PATH="$T/bin:$PATH"; export LOG="$T/log"
snap() { printf '#!/bin/sh\n[ "$1" = check ] && exit %s\necho "$@" >> "$LOG"\nexit %s\n' "$1" "$2" > "$T/bin/sunshine-snapshot"; chmod +x "$T/bin/sunshine-snapshot"; }
fail() { echo "FAIL: $*"; exit 1; }
q() { "$@" >/dev/null 2>&1; }

# --- low battery
snap 0 0; : > "$LOG"
echo y | q low_battery_gate || fail "y must continue"
grep -q '^create' "$LOG" || fail "y must take a restore point first"
echo n | q low_battery_gate && fail "n must stop"
echo Y | q low_battery_gate || fail "Y must continue"
LB_low_battery_timeout=1
sleep 3 | { start=$SECONDS; low_battery_gate >/dev/null 2>&1 && exit 1; [ $((SECONDS - start)) -le 2 ]; } || fail "no answer must stop after the timeout"
echo | q low_battery_gate && fail "empty answer must stop (default N)"
LB_low_battery_timeout=abc
snap 0 1; echo y | q low_battery_gate && fail "a failed restore point must stop"
snap 3 0; echo y | q low_battery_gate || fail "no snapshot backend: y still continues, with a warning"
snap 0 0; unset LB_low_battery_timeout

# --- blockers: each must be overruled by its own question
pf() { printf '#!/bin/sh\necho '"'"'{"result":2,"checks":[%s]}'"'"'\n' "$1" > "$T/bin/sunshine-preflight"; chmod +x "$T/bin/sunshine-preflight"; }
pf '{"check":"power","state":"block"},{"check":"disk-space","state":"ok"}'; echo y | q overrule_blockers || fail "power alone is overruled by y"
echo n | q overrule_blockers && fail "n stops"
pf '{"check":"power","state":"block"},{"check":"disk-space","state":"block"}'; echo y | q overrule_blockers && fail "an unknown blocker is never overruled"
pf '{"check":"power","state":"ok"}'; q overrule_blockers && fail "nothing blocking is not an overrule"

# --- a running package manager
export SUNSHINE_PACMAN_LOCK="$T/db.lck"; PACMAN_LOCK=$SUNSHINE_PACMAN_LOCK; : > "$PACMAN_LOCK"
bash -c 'exec 8<"$1"; exec sleep 300' _ "$PACMAN_LOCK" & holder=$!
sleep 0.5; [ -n "$(lock_holders)" ] || fail "the holder of the lock is not found"
echo n | q pacman_lock_gate && fail "n must not stop the other process"
kill -0 "$holder" 2>/dev/null || fail "n killed it"
[ -e "$PACMAN_LOCK" ] || fail "n removed the lock"
echo | q pacman_lock_gate && fail "no answer must not stop it"
snap 0 1; echo y | q pacman_lock_gate && fail "a failed restore point must not kill it"
kill -0 "$holder" 2>/dev/null || fail "failed restore point killed it"
snap 0 0; echo y | q pacman_lock_gate || fail "y stops it"
sleep 0.2; kill -0 "$holder" 2>/dev/null && fail "the process is still alive"
[ ! -e "$PACMAN_LOCK" ] || fail "the lock file is still there"
: > "$PACMAN_LOCK"; q pacman_lock_gate || fail "a lock nobody holds is simply removed"
[ ! -e "$PACMAN_LOCK" ] || fail "leftover lock not removed"

# --- booted from a restore point: password, then the typed code
printf '#!/bin/sh\nexec "$@" 2>/dev/null\n' > "$T/bin/sudo"; chmod +x "$T/bin/sudo"   # sudo -u USER CMD runs CMD; the inner sudo calls below are faked by CMD
c1=$(random_code); c2=$(random_code)
[[ $c1 =~ ^[a-z0-9]{10}$ ]] && [ "$c1" != "$c2" ] || fail "the code has 10 characters and is different every time"
random_code() { echo abcde12345; }
have_tty() { return 0; }
REAL_USER=root; SNAPSHOT_BOOT_OK=
echo abcde12345 | q snapshot_boot_gate || fail "the right code continues"
SNAPSHOT_BOOT_OK=; echo wrongwrong | q snapshot_boot_gate && fail "a wrong code stops"
SNAPSHOT_BOOT_OK=; echo "" | q snapshot_boot_gate && fail "no code stops"
have_tty() { return 1; }; SNAPSHOT_BOOT_OK=; echo abcde12345 | q snapshot_boot_gate && fail "without a terminal it stops"
have_tty() { return 0; }
printf '#!/bin/sh\nexit 1\n' > "$T/bin/sudo"; REAL_USER=bob; SNAPSHOT_BOOT_OK=
echo abcde12345 | q snapshot_boot_gate && fail "a wrong password stops, whatever the code"
printf '#!/bin/sh\nexit 0\n' > "$T/bin/sudo"; SNAPSHOT_BOOT_OK=
echo abcde12345 | q snapshot_boot_gate || fail "right password and right code continue"
echo ok

# --- the updater updates itself first, then starts again from the new copy, once
eval "$(sed -n '/^self_update()/,/^}/p' "$src")"
say() { :; }; exec() { echo "EXEC $*" >> "$T/exec"; }
SELF=$T/self; echo v1 > "$SELF"; SELF_HASH=$(sha256sum < "$SELF"); SUN_ARGS=(--x)
mkpac() {   # mkpac DB_OK UPGRADABLE_NAMES REPLACE_SELF
  cat > "$T/bin/pacman" <<P
#!/bin/sh
case "\$1" in
  -Sy) exit $1 ;;
  -Quq) case " $2 " in *" \$2 "*) exit 0;; *) exit 1;; esac ;;
  -Qq) exit 0 ;;
  -S) echo "\$@" >> "$T/pacman.log"; [ "$3" = yes ] && echo v2 > "$SELF"; exit 0 ;;
esac
P
  chmod +x "$T/bin/pacman"; }
: > "$T/exec"; : > "$T/pacman.log"; unset SUN_SELF_UPDATED
mkpac 0 "sunshine-base" yes; self_update
grep -q "sunshine-base" "$T/pacman.log" && ! grep -q "sunshine-update" "$T/pacman.log" || fail "only the updater packages that have an update are installed"
grep -qx "EXEC $SELF --x" "$T/exec" || fail "a replaced updater starts again from the new copy"
[ "${SUN_SELF_UPDATED:-}" = 1 ] || fail "the restart is marked, so it happens once"
: > "$T/exec"; self_update; [ ! -s "$T/exec" ] || fail "no second restart"
unset SUN_SELF_UPDATED; echo v1 > "$SELF"; SELF_HASH=$(sha256sum < "$SELF"); : > "$T/pacman.log"
mkpac 0 "" no; self_update; [ ! -s "$T/exec" ] && [ ! -s "$T/pacman.log" ] || fail "nothing to update: nothing happens"
mkpac 0 "sunshine-update" no; self_update; [ ! -s "$T/exec" ] || fail "no restart when the file did not change"
mkpac 1 "sunshine-base" yes; : > "$T/pacman.log"; self_update; [ ! -s "$T/pacman.log" ] && [ ! -s "$T/exec" ] || fail "no database refresh, no update"
echo ok self_update
