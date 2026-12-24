# Sourced by every scenario inside the container. Result lines: "RESULT <scenario> <assertion> PASS|FAIL <message>"
# A scenario makes four kinds of assertions: repaired, strategy (the right fallback ran, in order), journal (evidence written), clean (no raw errors / hooks exit 0)
SCN=${SCN:-unknown}
res() { printf 'RESULT %s %s %s %s\n' "$SCN" "$1" "$2" "${3:-}"; }
ok_if() { local id=$1 msg=$2; shift 2; if "$@"; then res "$id" PASS "$msg"; else res "$id" FAIL "$msg"; fi; }
JOURNAL_DIR=/var/lib/sunshine/care/journal
LOG=/tmp/scn-$SCN.log
# run the tool under test; output and exit code kept for the assertions
run() { timeout "${RUN_TIMEOUT:-120}" "$@" >"$LOG" 2>&1 </dev/null; RC=$?; }
a_no_raw_errors() { ! grep -qE 'No such file or directory|command not found|Traceback' "$LOG"; }
a_journal() { [ -n "$(find $JOURNAL_DIR -name '*.jsonl' -size +0 2>/dev/null | head -1)" ] && { [ -z "${1:-}" ] || grep -rqE "$1" $JOURNAL_DIR 2>/dev/null; }; }
a_strategy() { grep -qE "$1" "$LOG" || grep -rqE "$1" $JOURNAL_DIR 2>/dev/null; }   # the named strategy id shows in output or journal
a_ladder_order() { local pos=0 p n; for p in "$@"; do n=$(cat "$LOG" $JOURNAL_DIR/*.jsonl 2>/dev/null | grep -nE "$p" | head -1 | cut -d: -f1); [ -n "$n" ] && [ "$n" -ge "$pos" ] || return 1; pos=$n; done; }
a_hook_exit0() { local h; for h in "$@"; do [ "$HOOK_RC" = 0 ] || return 1; done; }
pkgver_of() { pacman -Q "$1" 2>/dev/null | awk '{print $2}'; }
need() { command -v "$1" >/dev/null || { res precondition FAIL "$1 missing in the harness image"; exit 0; }; }

# the check itself says the system is healthy again (what the owner would see), not just a file that exists
a_check_ok() { sunshine-health run "$@" >/dev/null 2>&1; }
export -f pkgver_of a_check_ok
