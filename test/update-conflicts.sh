#!/usr/bin/env bash
# Exercise sunshine-update-run's Pacman file-conflict retry without touching the host package database.
set -euo pipefail
cd "$(dirname "$0")/.."
T=$(mktemp -d)
trap 'rm -rf "$T"' EXIT
CONFLICT_PATHS=(
  /etc/fish/conf.d/sunshine-repair.fish
  /etc/grub.d/11_sunshine_modes
  /etc/profile.d/sunshine-repair.sh
  /usr/lib/systemd/system/sunshine-repair-hint.service
  /usr/share/grub/themes/sunshine/IMAGES-LICENSE
  /usr/share/grub/themes/sunshine/NOTICE
  /usr/share/libalpm/hooks/99-sunshine-bootmodes.hook
  /usr/share/sunshine/logo-anim/__pycache__/sunshine_anim.cpython-314.pyc
  /usr/share/sunshine/logo-anim/logo-site.bin
  /usr/share/sunshine/logo-anim/sunshine_anim.py
)
mkdir -p "$T/bin" "$T/tmp"
for path in "${CONFLICT_PATHS[@]}"; do mkdir -p "$T$(dirname "$path")"; touch "$T$path"; done
UPDATE_SOURCE=${UPDATE_SOURCE:-profile/airootfs/usr/local/bin/sunshine-update-run}
sed -n '/^run_update() {$/,/^}$/p' "$UPDATE_SOURCE" | sed "s#/var/log/sunshine#$T/log/sunshine#g" > "$T/function"

cat > "$T/bin/pacman" <<'SH'
#!/usr/bin/env bash
printf 'pacman %s\n' "$*" >> "$T/calls"
if [ "$1" = -Qqo ]; then
  owner=${TEST_OWNER:-}
  [ "$2" != "${T}${TEST_FOREIGN_PATH:-/nonexistent}" ] || owner=another-package
  if [ -z "$owner" ] && [ -f "$T/attempts" ] && [ "$(cat "$T/attempts")" -gt 1 ]; then
    owner=${TEST_POST_OWNER:-sunshine-base}
  fi
  [ -n "$owner" ] || exit 1
  printf '%s\n' "$owner"
  exit 0
fi
if [ "$1" = -Su ]; then
  n=0; [ ! -f "$T/attempts" ] || n=$(cat "$T/attempts")
  n=$((n+1)); printf '%s' "$n" > "$T/attempts"
  if [ "$n" = 1 ]; then
    # Match pacman's actual transaction error, including ANSI styling and CRLF
    # terminal capture. These paths caused the reported SunshineOS update failure.
    printf '\033[1;31merror:\033[0m failed to commit transaction (conflicting files)\r\n'
    while IFS= read -r path; do
      [ -n "$path" ] || continue
      printf 'sunshine-base: %s%s exists in filesystem\r\n' "$T" "$path"
    done <<< "$TEST_CONFLICT_PATHS"
    exit 1
  fi
  exit 0
fi
exit 2
SH
chmod +x "$T/bin/pacman"

cat > "$T/run.sh" <<'SH'
#!/usr/bin/env bash
set -u
source "$T/function"
HOLD_ARGS=()
ok() { :; }
bad() { :; }
refresh_mirrors() { :; }
if run_update >/dev/null 2>&1; then exit 0; else exit $?; fi
SH
chmod +x "$T/run.sh"

run_case() {
  local installed_owner=$1 foreign_path=$2 expected=$3 post_owner=${4:-sunshine-base}
  : > "$T/calls"
  rm -f "$T/attempts"
  mkdir -p "$T/log/sunshine"
  if T="$T" TEST_OWNER="$installed_owner" TEST_FOREIGN_PATH="$foreign_path" TEST_POST_OWNER="$post_owner" TEST_CONFLICT_PATHS="$(printf '%s\n' "${CONFLICT_PATHS[@]}")" PATH="$T/bin:$PATH" TMPDIR="$T/tmp" bash "$T/run.sh" >"$T/run.out" 2>&1; then rc=0; else rc=$?; fi
  if [ "$rc" != "$expected" ]; then
    echo "FAIL: updater returned $rc; expected $expected" >&2
    cat "$T/run.out" >&2
    echo "mock pacman calls:" >&2
    cat "$T/calls" >&2 || true
    echo "captured update log:" >&2
    cat "$T/log/sunshine/update.log" >&2 || true
    return 1
  fi
}

run_case "" "" 0
expected="pacman -Su"
for path in "${CONFLICT_PATHS[@]}"; do expected+=" --overwrite ${T#/}${path}"; done
grep -Fx "$expected" "$T/calls" >/dev/null
echo "PASS: real-format unowned Sunshine base conflicts retry with exact overwrite paths"

run_case sunshine-base "" 0
grep -Fx "pacman -Su" "$T/calls" >/dev/null
if grep -q -- '--overwrite' "$T/calls"; then echo "FAIL: same-package paths got overwrite rules" >&2; exit 1; fi
echo "PASS: same-package ownership is accepted and retried without overwrite rules"

run_case "" /etc/fish/conf.d/sunshine-repair.fish 1
if grep -q -- '--overwrite' "$T/calls"; then echo "FAIL: foreign-owned path got overwrite rules" >&2; exit 1; fi
echo "PASS: foreign ownership is refused without overwrite"

run_case "" "" 1 another-package
echo "PASS: retry success is rejected unless every adopted path is owned by sunshine-base"
