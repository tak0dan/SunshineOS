#!/usr/bin/env bash
# shellcheck disable=SC2034,SC2218 # colours are read by, and the functions come from, the eval-ed script
# Self-check of the guardrails in sunshine-update-run: low battery, a running package manager, booting from a restore point.
set -u
src=$(dirname "$0")/../overlay/system/usr/local/bin/sunshine-update-run
loc() { printf '%s' "$*"; }; bad() { echo "x $*" >&2; }; ok() { :; }; Y=; B=; N=
sun_conf() { local v=LB_${1}; printf '%s' "${!v:-$2}"; }
eval "$(sed -n '/^take_restore_point()/,/^}/p;/^SUN_WAIT=/p;/^ask_yes()/p;/^guard_secs()/p;/^have_tty()/p;/^UPDATE_LIST=; UPDATE_LIST_SET=/p;/^load_update_list()/,/^}/p;/^preflight_args()/,/^}/p;/^run_preflight()/,/^}/p;/^preflight_blockers()/,/^}/p;/^overrule_blockers()/,/^}/p;/^low_battery_gate()/,/^}/p;/^PACMAN_LOCK=/p;/^lock_holders()/,/^}/p;/^pacman_lock_gate()/,/^}/p;/^random_code()/p;/^SNAPSHOT_BOOT_OK=/p;/^snapshot_boot_gate()/,/^}/p' "$src")"
load_update_list() { UPDATE_LIST=; UPDATE_LIST_SET=1; }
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
eval "$(sed -n '/^base_adoption_args()/,/^}/p;/^self_update()/,/^}/p' "$src")"
say() { :; }; exec() { echo "EXEC $*" >> "$T/exec"; }
ul_self_update_off() { return 1; }; ul_self_update_newer() { return 1; }; ul_self_update_line() { :; }   # tested with real lib code in test_self_update.py
ul_sync() { pacman -Sy --noconfirm; }
SELF=$T/self; echo v1 > "$SELF"; SELF_HASH=$(sha256sum < "$SELF"); SUN_ARGS=(--x)
mkpac() {   # mkpac DB_OK UPGRADABLE_NAMES REPLACE_SELF
  cat > "$T/bin/pacman" <<P
#!/bin/sh
case "\$1" in
  -Sy) exit $1 ;;
  -Quq) case " $2 " in *" \$2 "*) exit 0;; *) exit 1;; esac ;;
  -Qq) exit 0 ;;
  -Sw) [ -f "$T/nodl" ] && exit 1; exit 0 ;;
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
touch "$T/nodl"; unset SUN_SELF_UPDATED; echo v1 > "$SELF"; SELF_HASH=$(sha256sum < "$SELF"); : > "$T/pacman.log"; : > "$T/exec"
mkpac 0 "sunshine-base" yes; SUNSHINE_SELF_DOWNLOAD_TIMEOUT=5 self_update; [ ! -s "$T/pacman.log" ] && [ ! -s "$T/exec" ] || fail "a download that fails installs nothing and does not restart"
rm -f "$T/nodl"
echo ok self_update

# --- files of sunshine-base that an older tools sync wrote: adopted only when every conflict is such a file, and no package owns it
mkdir -p "$T/fs"; : > "$T/fs/a.hook"; : > "$T/fs/b.sh"
printf '#!/bin/sh\n[ "$1" = -Qqo ] && exit 1\nexit 0\n' > "$T/bin/pacman"; chmod +x "$T/bin/pacman"
out="error: failed to commit transaction (conflicting files)
sunshine-base: $T/fs/a.hook exists in filesystem
sunshine-base: $T/fs/b.sh exists in filesystem
Errors occurred, no packages were upgraded."
got=$(base_adoption_args <<< "$out" | tr '\n' ' ')
[ "$got" = "--overwrite ${T#/}/fs/a.hook --overwrite ${T#/}/fs/b.sh " ] || fail "adoption arguments: $got"
base_adoption_args <<< "$out
other-pkg: /etc/foo exists in filesystem" >/dev/null && fail "a conflict of another package is never adopted"
base_adoption_args <<< "sunshine-base: $T/fs/../x exists in filesystem" >/dev/null && fail "unsafe path"
base_adoption_args <<< "sunshine-base: $T/fs/missing exists in filesystem" >/dev/null && fail "a file that is not there is not adopted"
printf '#!/bin/sh\n[ "$1" = -Qqo ] && { echo someone; exit 0; }\nexit 0\n' > "$T/bin/pacman"
base_adoption_args <<< "$out" >/dev/null && fail "a file owned by a package is never adopted"
echo ok adoption

# --- the migration that clears the way on systems with an old sunshine-base
M=$(dirname "$src")/../../share/sunshine/migrations/0019-release-base-files.sh
export SUNSHINE_ROOT=$T/root; for p in usr/share/libalpm/hooks/60-sunshine-bootguard.hook usr/share/sunshine/migrations/0010-pastel-boot-colours.sh usr/share/applications/sunshine-visuals.desktop; do mkdir -p "$SUNSHINE_ROOT/$(dirname "$p")"; echo x > "$SUNSHINE_ROOT/$p"; done
mkdir -p "$SUNSHINE_ROOT/usr/share/other"; echo keep > "$SUNSHINE_ROOT/usr/share/other/file"
mkmig() {   # mkmig INSTALLED_VERSION OWNED_PATH_PATTERN
  printf '#!/bin/sh\ncase "$1" in -Qq) exit 0;; -Q) echo "sunshine-base %s";; -Qoq) case "$2" in *%s*) exit 0;; *) exit 1;; esac;; esac\n' "$1" "$2" > "$T/bin/pacman"
  printf '#!/bin/sh\n[ "$1" = "$2" ] && echo 0 && exit 0\ncase "$1" in 0.9-13) echo -1;; *) echo 1;; esac\n' > "$T/bin/vercmp"; chmod +x "$T/bin/pacman" "$T/bin/vercmp"; }
mkmig 0.9-51 NOTHING; bash "$M" >/dev/null; [ -f "$SUNSHINE_ROOT/usr/share/libalpm/hooks/60-sunshine-bootguard.hook" ] || fail "a current sunshine-base: nothing moved"
mkmig 0.9-13 bootguard; bash "$M" >/dev/null
[ -f "$SUNSHINE_ROOT/usr/share/libalpm/hooks/60-sunshine-bootguard.hook" ] || fail "a file a package owns stays"
[ ! -e "$SUNSHINE_ROOT/usr/share/sunshine/migrations/0010-pastel-boot-colours.sh" ] || fail "an unowned copy is moved aside"
[ ! -e "$SUNSHINE_ROOT/usr/share/applications/sunshine-visuals.desktop" ] || fail "the desktop file is moved aside"
[ "$(cat "$SUNSHINE_ROOT/usr/share/other/file")" = keep ] || fail "other files stay"
find "$SUNSHINE_ROOT/var/lib/sunshine/tools-backup" -name "0010-pastel-boot-colours.sh" | grep -q . || fail "the moved copy is kept"
bash "$M" >/dev/null || fail "running it again is harmless"
echo ok migration

# --- 0020: the wrapper check no longer stops the update for a wrapper that stays installed
M20=$(dirname "$M")/0020-tolerate-kept-wrappers.sh
HK=$SUNSHINE_ROOT/usr/lib/sunshine/pre-update.d; mkdir -p "$HK"
orig() { printf '%s\n' '#!/usr/bin/env bash' "# Outside pacman: remove obsolete wrappers before the next update's resolver runs." 'exec /usr/lib/sunshine/migrate-wrappers' > "$HK/20-migrate-wrappers"; }
vc() { printf '#!/bin/sh\ncase "$1" in 0.9-53) echo -1;; 0.9-54) echo 0;; *) echo 1;; esac\n' > "$T/bin/vercmp"; chmod +x "$T/bin/vercmp"; }
orig; mkmig 0.9-53 X; vc; bash "$M20" >/dev/null; grep -q "left installed" "$HK/20-migrate-wrappers" || fail "0020 replaces the old check"
orig; mkmig 0.9-54 X; vc; bash "$M20" >/dev/null; grep -q "exec /usr/lib" "$HK/20-migrate-wrappers" || fail "0020: a current base is left alone"
echo '# changed by the user' >> "$HK/20-migrate-wrappers"; mkmig 0.9-53 X; vc; bash "$M20" >/dev/null; grep -q "changed by the user" "$HK/20-migrate-wrappers" && ! grep -q "left installed" "$HK/20-migrate-wrappers" || fail "0020: a file that is not the shipped one is left alone"
orig; mkmig 0.9-53 X; vc; bash "$M20" >/dev/null
# the new check, with a fake migrate-wrappers: only "left installed" notes are tolerated
sed -i "s#/usr/lib/sunshine/migrate-wrappers#$T/mw#g" "$HK/20-migrate-wrappers"
printf '#!/bin/sh\necho "sunshine-app-zen: has an install script; left installed" >&2; exit 1\n' > "$T/mw"; chmod +x "$T/mw"
"$HK/20-migrate-wrappers" 2>/dev/null || fail "a wrapper that stays installed does not stop the update"
printf '#!/bin/sh\necho "Package manager is busy; wrapper migration deferred." >&2; exit 1\n' > "$T/mw"
"$HK/20-migrate-wrappers" 2>/dev/null && fail "a real failure still stops the update"
echo ok wrappers

# --- sunshine-reboot-recommended: written down once per package, never fails the transaction
RR=$(dirname "$M")/../../../local/bin/sunshine-reboot-recommended
export SUNSHINE_STATE_DIR=$T/state SUNSHINE_NO_NOTIFY=1
printf 'linux-zen\nmesa\n' | bash "$RR" || fail "reboot hook must not fail"
printf 'mesa\nsystemd\n' | bash "$RR"
[ "$(sort "$T/state/reboot-recommended" | tr '\n' ' ')" = "linux-zen mesa systemd " ] || fail "reboot marker lists each package once: $(cat "$T/state/reboot-recommended")"
echo ok reboot
unset SUNSHINE_STATE_DIR SUNSHINE_NO_NOTIFY

# --- tools/sunshine-recover.sh: the same rule for taking over files, for base and keyring only
rec=$(dirname "$src")/../../../../../tools/sunshine-recover.sh
eval "$(sed -n '/^adopt() {/,/^}/p' "$rec")"
printf '#!/bin/sh\n[ "$1" = -Qqo ] && exit 1\nexit 0\n' > "$T/bin/pacman"
got=$(adopt <<< "sunshine-keyring: $T/fs/a.hook exists in filesystem
sunshine-base: $T/fs/b.sh exists in filesystem" | tr '\n' ' ')
[ "$got" = "--overwrite ${T#/}/fs/a.hook --overwrite ${T#/}/fs/b.sh " ] || fail "recover adoption: $got"
adopt <<< "sunshine-store: $T/fs/a.hook exists in filesystem" >/dev/null && fail "recover: another package's conflict is never adopted"
echo ok recover
