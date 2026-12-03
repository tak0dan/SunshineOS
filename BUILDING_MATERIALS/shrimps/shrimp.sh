#!/bin/bash
# shrimp.sh NAME MODEL TASK.md EVIDENCE... : one small, fresh tester with no knowledge of the implementation. It sees only the evidence
# files given here, may not run commands, edit files or browse, and writes its report to stdout, kept in <run>/<name>/report.md.
set -u
name=$1; model=$2; task=$3; shift 3
RUN=${SHRIMP_RUN:-$HOME/sunshineos-build/shrimps/run-$(date +%Y%m%d)}
d=$RUN/$name; mkdir -p "$d"; rm -f "$d"/report.md
cp "$@" "$d/" 2>/dev/null
printf '{\n  "$schema": "https://opencode.ai/config.json",\n  "permission": { "bash": "deny", "edit": "deny", "webfetch": "deny", "websearch": "deny", "external_directory": "deny", "task": "deny" }\n}\n' > "$d/opencode.json"
[ -d "$d/.git" ] || git -C "$d" init -q
attach=(); for f in "$d"/*; do case "$f" in *.png|*.jpg) attach+=(-f "$f");; esac; done
files=$(cd "$d" && ls | grep -v -E 'opencode.json|report.md|raw.log')
prompt="$(cat "$task")

Evidence files in the current directory (read them): $files
Rules: judge ONLY what the evidence shows; never assume something works if you cannot see it. Do not try to run commands or change files.
Answer with a short report in this form:
VERDICT: PASS | FAIL | UNSURE
FINDINGS: numbered list, each with severity (blocker/major/minor), what exactly is wrong, and which file or screen shows it. Write 'none' if there is nothing."
# free models have daily limits: fall back through the others (vision-capable first when screenshots are attached)
chain=("$model" opencode/nemotron-3.5-super-vl-free opencode/mimo-v2.6-flash-free opencode/big-pickle opencode/flint-40b-free opencode/deepseek-v4.1-flash-free opencode/hy4-flash-free)
for m in "${chain[@]}"; do
  (cd "$d" && timeout 600 opencode run -m "$m" "$prompt" "${attach[@]}" > raw.log 2>&1); rc=$?
  grep -qE "usage limit|rate limit|Model not found|Unauthorized" "$d/raw.log" || { model=$m; break; }
done
sed -r 's/\x1b\[[0-9;]*[a-zA-Z]//g' "$d/raw.log" | awk '/VERDICT:/{f=1} f' > "$d/report.md"
[ -s "$d/report.md" ] || sed -r 's/\x1b\[[0-9;]*[a-zA-Z]//g' "$d/raw.log" | tail -30 > "$d/report.md"
echo "== $name [$model] rc=$rc"; head -30 "$d/report.md"
