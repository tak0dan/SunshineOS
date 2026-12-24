# Contract of the care engine (docs/FRAMEWORK-SPEC.md sec 4, 7.1, 7.2): lint, exit codes, NDJSON event order, fix.skipped, dry-run plan.rung, damaged launcher.
# The engine comes from a sunshine-care checkout mounted at /sc (SUNSHINE_CARE_SRC or ../sunshine-care); rungs are the fake module qa_fakemod placed beside the engine.
[ -d /sc/sunshine_care ] || { res precondition SKIP "no sunshine-care checkout (set SUNSHINE_CARE_SRC)"; exit 0; }
LIB=/tmp/sclib; cp -a /sc "$LIB"; FX=/tmp/fx; mkdir -p $FX
cat > $LIB/qa_fakemod.py <<'P'
import os
FIXED = "/tmp/qa-fixed"
def care_check_runner(ctx): return lambda c: os.path.exists(FIXED)
def care_checks(ids, ctx): return [{"id": i, "result": "ok" if os.path.exists(FIXED) else "issue"} for i in ids]
def care_rung(name, args, ctx):
    if ctx.get("dry_run"): return True, {"plan": [["touch", FIXED]]}
    if name == "fix": open(FIXED, "w").close(); return True, {}
    if name == "nofix": return True, {}
    return False, {"error": "injected failure", "exit": 7}
P
SC="sh /sc/bin/sunshine-care"; export SUNSHINE_CARE_LIB=$LIB
mkfix() { # mkfix FILE ID RISK rung... (rung = module:name or MANUAL)
  f=$1; id=$2; risk=$3; shift 3; printf 'id = "%s"\nfixes = ["chk"]\nrisk = "%s"\n' $id $risk > $f; n=0
  for r in "$@"; do n=$((n+1)); if [ "$r" = MANUAL ]; then printf '[[strategy]]\nid = "r%s"\nkind = "manual"\nsteps = ["demo.%s"]\n' $n $id >> $f
    else printf '[[strategy]]\nid = "r%s"\nkind = "strategy"\nrun = "qa_fakemod:%s"\n' $n $r >> $f; fi; done; }
ev() { python3 -I - "$@" <<'P'
import json,sys
want=sys.argv[1]; rows=[json.loads(l) for l in open("/tmp/ev.out") if l.startswith("{")]
types=[r["type"] for r in rows]
if want=="types": print(" ".join(types))
elif want=="strategies": print(" ".join(f'{r["strategy"]}:{r["state"]}' + (f'({r["skipped_why"]})' if r.get("skipped_why") else "") for r in rows if r["type"]=="strategy"))
elif want=="field": print(next((str(r.get(sys.argv[3])) for r in rows if r["type"]==sys.argv[2]), "NONE"))
elif want=="maxdur": print(max([r.get("duration_s") or 0 for r in rows] or [0]))
P
}
export -f ev
fixrun() { rm -f /tmp/qa-fixed; [ "${PRE:-}" = fixed ] && touch /tmp/qa-fixed; $SC fix "$@" > /tmp/ev.out 2>/tmp/ev.err; RC=$?; }
rm -f $FX/*.toml

# lint
mkfix $FX/good.toml good low fix MANUAL; $SC lint --dir $FX >$LOG 2>&1; ok_if lint_clean "lint of a correct fix exits 0 and prints nothing" bash -c "[ $? = 0 ] && [ ! -s $LOG ]"
mkfix $FX/nomanual.toml nomanual low fix; $SC lint --dir $FX >$LOG 2>&1; RC=$?
ok_if lint_manual "lint rejects a fix whose last rung is not manual (exit 1, one line naming it)" bash -c "[ $RC = 1 ] && grep -q 'last strategy must be kind=manual' $LOG"
rm $FX/nomanual.toml; mkfix $FX/risky.toml risky high fix MANUAL; $SC lint --dir $FX >$LOG 2>&1; RC=$?
ok_if lint_undo "lint requires undo for risk >= medium" bash -c "[ $RC = 1 ] && grep -q undo $LOG"
rm $FX/risky.toml; mkfix $FX/a.toml a low fix MANUAL; echo 'depends_on = ["b"]' >> $FX/a.toml; sed -i '/^risk/a depends_on = ["b"]' $FX/a.toml
mkfix $FX/b.toml b low fix MANUAL; sed -i '/^risk/a depends_on = ["a"]' $FX/b.toml; sed -i '$d' $FX/a.toml
$SC lint --dir $FX >$LOG 2>&1; RC=$?; ok_if lint_cycle "lint finds a dependency cycle" bash -c "[ $RC = 1 ] && grep -q 'dependency cycle' $LOG"
rm -f $FX/a.toml $FX/b.toml

# ladder, events, exit codes
mkfix $FX/good.toml good low fix fix MANUAL; fixrun --id good --events --dir $FX
ok_if exit_ok "a verified first rung exits 0" [ $RC = 0 ]
ok_if event_order "event order: fix.start, strategy rows, verify, ladder, run.end last" bash -c "[ \"\$(ev types | awk '{print \$1\" \"\$NF\" \"(\$(NF-1))}')\" = 'fix.start run.end ladder' ]"
ok_if later_rungs_skipped "rungs after the verified one are recorded skipped: earlier-strategy-worked" bash -c "ev strategies | grep -q 'r2:skipped(earlier-strategy-worked)'"
ok_if duration_sane "durations are numbers below 24 h (the 34228s bug class)" bash -c "[ \"\$(ev maxdur | cut -d. -f1)\" -lt 86400 ]"
mkfix $FX/good.toml good low nofix MANUAL; fixrun --id good --events --dir $FX
ok_if exit_attention "only the manual rung left: exit 5 and a manual event before the ladder summary" bash -c "[ $RC = 5 ] && ev types | grep -qE 'manual (strategy )?ladder run.end'"
ok_if unverified_named "a rung that ran but did not clear the check is 'unverified', never 'verified'" bash -c "ev strategies | grep -q 'r1:unverified'"
mkfix $FX/good.toml good low fail; fixrun --id good --events --dir $FX
ok_if exit_issues "every rung fails and there is no manual rung: exit 1" [ $RC = 1 ]
fixrun --id nosuch --dir $FX
ok_if exit_usage "an unknown fix id exits 2 with the message on stderr" bash -c "[ $RC = 2 ] && grep -q 'unknown fix' /tmp/ev.err"
mkfix $FX/good.toml good low fix MANUAL; PRE=fixed fixrun --id good --events --dir $FX
ok_if fix_skipped "a check that is already ok gives fix.skipped why=no-issue, no strategy runs, exit 0" bash -c "[ $RC = 0 ] && [ \"\$(ev field fix.skipped why)\" = no-issue ] && ! ev types | grep -qw strategy"
fixrun --id good --dry-run --events --dir $FX
ok_if dry_plan "--dry-run emits plan.rung with the argv list and changes nothing" bash -c "[ \"\$(ev field plan.rung plan)\" != NONE ] && [ ! -e /tmp/qa-fixed ] && ev strategies | grep -q 'r1:skipped(dry-run)'"
fixrun --id good --json --dir $FX
ok_if json_doc "--json prints schema 1 with status, exit and counts" bash -c "python3 -I -c \"import json;d=json.load(open('/tmp/ev.out'));assert d['schema']==1 and 'status' in d and 'exit' in d and 'counts' in d\""
# the damaged launcher: guided stop, exit 4, no traceback or raw error
SUNSHINE_CARE_LIB=/nonexistent SUNSHINE_CARE_HEALING=1 sh /sc/bin/sunshine-care lint >$LOG 2>&1; RC=$?
ok_if launcher_damaged "a missing engine exits 4 and names the recovery commands" bash -c "[ $RC = 4 ] && grep -q 'pacman -S' $LOG && ! grep -qE 'Traceback|No such file' $LOG"
ok_if journal "the engine writes the run to /var/lib/sunshine/care/journal (spec 8)" a_journal
