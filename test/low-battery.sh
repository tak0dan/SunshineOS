#!/usr/bin/env bash
# shellcheck disable=SC2034 # colours are read by the functions eval-ed from the script
# Self-check of the low-battery question in sunshine-update-run: timeout and n stop, y takes a restore point first.
set -u
src=$(dirname "$0")/../overlay/system/usr/local/bin/sunshine-update-run
loc() { printf '%s' "$*"; }; bad() { echo "x $*" >&2; }; ok() { :; }; Y=; B=; N=
sun_conf() { printf '%s' "${LB_TIMEOUT:-$2}"; }
eval "$(sed -n '/^only_power_blocks()/,/^}/p;/^low_battery_gate()/,/^}/p' "$src")"
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
mkdir "$T/bin"; export PATH="$T/bin:$PATH"; export LOG="$T/log"
snap() { printf '#!/bin/sh\n[ "$1" = check ] && exit %s\necho "$@" >> "$LOG"\nexit %s\n' "$1" "$2" > "$T/bin/sunshine-snapshot"; chmod +x "$T/bin/sunshine-snapshot"; }
fail() { echo "FAIL: $*"; exit 1; }

snap 0 0; : > "$LOG"
echo y | low_battery_gate >/dev/null 2>&1 || fail "y must continue"
grep -q '^create' "$LOG" || fail "y must take a restore point first"
echo n | low_battery_gate >/dev/null 2>&1 && fail "n must stop"
echo Y | low_battery_gate >/dev/null 2>&1 || fail "Y must continue"
LB_TIMEOUT=1
# the writer stays silent for 3 s: the question itself must give up after 1 s
sleep 3 | { start=$SECONDS; low_battery_gate >/dev/null 2>&1 && exit 1; [ $((SECONDS - start)) -le 2 ]; } || fail "no answer must stop after the timeout"
LB_TIMEOUT=abc; echo | low_battery_gate >/dev/null 2>&1 && fail "empty answer must stop (default N)"
LB_TIMEOUT=10
snap 0 1; echo y | low_battery_gate >/dev/null 2>&1 && fail "a failed restore point must stop"
snap 3 0; echo y | low_battery_gate >/dev/null 2>&1 || fail "no snapshot backend: y still continues, with a warning"

pf() { printf '#!/bin/sh\necho '"'"'{"result":2,"checks":[%s]}'"'"'\n' "$1" > "$T/bin/sunshine-preflight"; chmod +x "$T/bin/sunshine-preflight"; }
pf '{"check":"power","state":"block"},{"check":"disk-space","state":"ok"}'; only_power_blocks || fail "only power blocks"
pf '{"check":"power","state":"block"},{"check":"pacman-lock","state":"block"}'; only_power_blocks && fail "another blocker must not be overruled"
echo ok
