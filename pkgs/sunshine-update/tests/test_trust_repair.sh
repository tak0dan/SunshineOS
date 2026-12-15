#!/usr/bin/env bash
set -euo pipefail

HERE=$(cd "$(dirname "$0")/.." && pwd)
CURRENT=D529E172B85954614BE625CDA74372511A583EBA
OLD=3C3DAF1291CF343D16E2C11C606C659613D69B87
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
BIN=$TMP/bin
mkdir -p "$BIN"

# The wrapper's privilege check is exercised without requiring a root test
# environment. All writes are redirected to a private temporary directory.
cat > "$BIN/id" <<'SH'
#!/bin/sh
echo 0
SH
cat > "$BIN/curl" <<'SH'
#!/bin/sh
[ "${CURL_FAIL:-0}" = 0 ] || exit 22
while [ "$#" -gt 0 ]; do
  if [ "$1" = -o ]; then shift; printf 'test public key\n' > "$1"; fi
  shift
done
SH
cat > "$BIN/gpg" <<'SH'
#!/bin/sh
fpr=${GPG_FINGERPRINT:-D529E172B85954614BE625CDA74372511A583EBA}
printf 'pub:-:0:1:KEYID:0:::::scESC:\nfpr:::::::::%s:\n' "$fpr"
SH
cat > "$BIN/repo-keys" <<'SH'
#!/bin/sh
printf '%s\n' "$*" >> "$REPO_KEYS_LOG"
grep -Fqx D529E172B85954614BE625CDA74372511A583EBA "$SUNSHINE_REPO_PINS_FILE" || exit 90
exit "${REPO_KEYS_STATUS:-0}"
SH
chmod +x "$BIN"/*

new_case() {
  CASE=$(mktemp -d "$TMP/case.XXXXXX")
  printf '%s\n' "$OLD" > "$CASE/pins"
  export PATH="$BIN:/usr/bin:/bin"
  export WRAPPER="$HERE/sunshine-update"
  export SUNSHINE_REPO_PINS_FILE="$CASE/pins"
  export SUNSHINE_REPO_POPULATE_TRUSTED="$CASE/keyring-trusted"
  export REPO_KEYS_LOG="$CASE/repo-keys.log"
  unset CURL_FAIL GPG_FINGERPRINT REPO_KEYS_STATUS
}

run_repair() {
  if ! bash -c 'source "$WRAPPER" --repair-current-repo-trust' >"$CASE/out" 2>"$CASE/err"; then
    cat "$CASE/out" "$CASE/err" >&2
    return 1
  fi
}

new_case
run_repair
grep -Fqx "$OLD" "$CASE/pins"
grep -Fqx "$CURRENT" "$CASE/pins"
grep -Fq -- "--url https://github.com/tak0dan/sunshineos-repo/releases/download/repo-2026d" "$REPO_KEYS_LOG"
grep -Fq "$CURRENT" "$CASE/err"
echo 'PASS: pinned current key is accepted only through repo-keys verification'

new_case
if GPG_FINGERPRINT=DEADBEEFDEADBEEFDEADBEEFDEADBEEFDEADBEEF run_repair; then
  echo 'FAIL: wrong key fingerprint was accepted' >&2; exit 1
fi
grep -Fqx "$OLD" "$CASE/pins"
[ ! -e "$REPO_KEYS_LOG" ]
echo 'PASS: wrong key fingerprint leaves local trust unchanged'

new_case
if REPO_KEYS_STATUS=5 run_repair; then
  echo 'FAIL: invalid repository database was accepted' >&2; exit 1
fi
grep -Fqx "$OLD" "$CASE/pins"
! grep -Fqx "$CURRENT" "$CASE/pins"
echo 'PASS: failed repository signature validation rolls back the added pin'

new_case
if CURL_FAIL=1 run_repair; then
  echo 'FAIL: failed key download was accepted' >&2; exit 1
fi
grep -Fqx "$OLD" "$CASE/pins"
[ ! -e "$REPO_KEYS_LOG" ]
echo 'PASS: unavailable key source leaves local trust unchanged'
