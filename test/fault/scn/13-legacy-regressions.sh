# Regressions of the brief's real bugs, run against the packaged tree: every tool answers --help without a tty and without a core dump;
# the update wrapper is the package one; the pacman hooks of sunshine-base run and exit 0 on a damaged system (hooks never fail a transaction).
bad=0; : > "$LOG"
for t in /usr/bin/sunshine-*; do
  out=$(timeout 10 "$t" --help 2>&1 </dev/null); rc=$?
  if [ $rc -ne 0 ] || echo "$out" | grep -qiE 'core dumped|segmentation|No such file or directory|command not found'; then bad=$((bad+1)); echo "HELP-FAIL $t rc=$rc: $(echo "$out" | head -1 | cut -c1-100)" >> "$LOG"; fi
done
ok_if help_contract "every tool: --help exits 0 without a tty and without raw errors ($bad tools do not)" [ $bad = 0 ]
run sunshine-update --help; ok_if update_help "sunshine-update --help works (the old copy core-dumped without a tty)" [ $RC = 0 ]
ok_if update_single "one sunshine-update on PATH, from the package" bash -c '[ "$(readlink -f "$(command -v sunshine-update)")" = /usr/bin/sunshine-update ] && [ ! -e /usr/local/bin/sunshine-update ]'
# hooks: damage a library, then execute the Exec of every hook; each must exit 0 unless it is a declared guard
rm -f /usr/lib/sunshine/common.sh; hb=0
for h in /usr/share/libalpm/hooks/*sunshine*.hook; do
  ex=$(sed -n 's/^Exec *= *//p' "$h" | head -1); [ -n "$ex" ] || continue
  timeout 30 sh -c "$ex" </dev/null >/tmp/hook.out 2>&1; r=$?; [ $r -eq 0 ] || { hb=$((hb+1)); echo "HOOK-FAIL $(basename "$h") rc=$r" >> "$LOG"; }
done
ok_if hooks_exit0 "no hook fails with a library missing ($hb did)" [ $hb = 0 ]
