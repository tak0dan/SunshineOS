# Fault: a library the shell tools source (common.sh, then every other lib) is deleted. Expect: selfheal/bootstrap restores it (cache first),
# no tool prints "No such file or directory", the repair is journaled.
L=/usr/lib/sunshine
bad=0; raw=0
for lib in $(cd $L && find . -maxdepth 1 -type f -printf "%f\n"); do
  cp -a "${L:?}/${lib:?}" "/tmp/keep-$lib"; rm -f "${L:?}/${lib:?}"
  for t in $(grep -l "$lib" /usr/bin/sunshine-* 2>/dev/null | head -8); do
    out=$(timeout 10 "$t" --help 2>&1 </dev/null); echo "$out" | grep -qE 'No such file or directory' && { raw=$((raw+1)); echo "RAW $lib via $t: $(echo "$out" | grep -m1 'No such file')" >> $LOG; }
  done
  [ -f "$L/$lib" ] || { bad=$((bad+1)); echo "NOT RESTORED $lib" >> $LOG; }
  cp -a "/tmp/keep-$lib" "${L:?}/${lib:?}"
done
ok_if repaired "every deleted library is restored without manual action ($bad stayed missing)" [ $bad = 0 ]
ok_if clean "no tool prints a raw 'No such file or directory' ($raw tools did)" [ $raw = 0 ]
cp "$LOG" /tmp/libscan.log
rm -f /usr/lib/sunshine/common.sh
if command -v sunshine-selfheal >/dev/null; then run sunshine-selfheal repair; ok_if strategy "selfheal restored common.sh from the pacman cache" bash -c "[ -f /usr/lib/sunshine/common.sh ] && grep -qi cache $LOG"; else res strategy FAIL "sunshine-selfheal does not exist yet"; fi
ok_if journal "the repair was journaled" a_journal
[ -z "${QA_DEBUG:-}" ] || { echo "--- not restored:"; grep -E 'NOT RESTORED|^RAW' /tmp/libscan.log | head -30; }
