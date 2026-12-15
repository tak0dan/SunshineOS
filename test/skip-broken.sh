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
