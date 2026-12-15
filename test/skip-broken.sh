#!/usr/bin/env bash
# shellcheck disable=SC2034 # colours are read by the functions eval-ed from the script
# Self-check of the dependency resolver in sunshine-update-run (parser + skip list), no root and no pacman needed.
set -u
src=$(dirname "$0")/../overlay/system/usr/local/bin/sunshine-update-run
loc() { printf '%s' "$*"; }; bad() { echo "x $*"; }
Y=; B=; N=
eval "$(sed -n '/^SKIP_ARGS=/p;/^dep_failures()/,/^}/p;/^skip_broken()/,/^}/p' "$src")"
out=$(cat <<'P'
error: failed to prepare transaction (could not satisfy dependencies)
:: installing libfoo (2.0-1) breaks dependency 'libfoo<2' required by barapp
:: unable to satisfy dependency 'libgone' required by bazapp
P
)
got=$(printf '%s\n' "$out" | dep_failures)
[ "$(printf '%s\n' "$got" | cut -f1 | tr '\n' ' ')" = "libfoo bazapp " ] || { echo "FAIL parse: $got"; exit 1; }
SUNSHINE_SKIP_BROKEN=yes skip_broken "$out" >/dev/null || { echo "FAIL: nothing skipped"; exit 1; }
[ "${SKIP_ARGS[*]}" = "--ignore libfoo --ignore bazapp" ] || { echo "FAIL args: ${SKIP_ARGS[*]}"; exit 1; }
SUNSHINE_SKIP_BROKEN=yes skip_broken "$out" >/dev/null && { echo "FAIL: same packages offered twice (endless loop)"; exit 1; }
SKIP_ARGS=(); SUNSHINE_SKIP_BROKEN=no skip_broken "$out" >/dev/null && { echo "FAIL: no must not skip"; exit 1; }
echo "ok"

# trust_cycle: the pacman.conf change is made, kept on success and put back on failure
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
ok() { :; }; say() { :; }
eval "$(sed -n '/^TRUST_CYCLED=/p;/^trust_cycle()/,/^}/p' "$src")"
printf 'CURRENT_REPO_URL=https://example.org/new\n' > "$T/up"; printf '#!/bin/sh\nexit 0\n' > "$T/okbin"; chmod +x "$T/okbin"
printf '[core]\nServer = x\n\n[sunshine]\nSigLevel = Required\nServer = https://example.org/old\n' > "$T/conf"
mk() { printf '#!/bin/sh\n[ "$1" = --repair-current-repo-trust ] || exit 9\nexit %s\n' "$1" > "$T/ur"; chmod +x "$T/ur"; cat "$T/up" >> "$T/ur"; }
export SUNSHINE_PACMAN_CONF="$T/conf" SUNSHINE_UPDATE_BIN="$T/ur"
mk 0; pacman() { return 0; }
trust_cycle || { echo "FAIL: cycle"; exit 1; }
grep -qx 'Server = https://example.org/new' "$T/conf" || { echo "FAIL: server not switched"; exit 1; }
printf '[sunshine]\nServer = https://example.org/old\n' > "$T/conf"; TRUST_CYCLED=; pacman() { return 1; }
trust_cycle && { echo "FAIL: pacman failed but cycle said ok"; exit 1; }
grep -qx 'Server = https://example.org/old' "$T/conf" || { echo "FAIL: conf not restored"; exit 1; }
trust_cycle && { echo "FAIL: ran twice"; exit 1; }
echo "ok trust_cycle"
