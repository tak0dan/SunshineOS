#!/usr/bin/env bash
# The command that runs every fault-injection scenario:   test/fault/run-all.sh [scenario-name-fragment ...]
# Containers only (name prefix fwqa-), --network none, --memory 2g, --rm. Exit 0 when nothing regressed against test/fault/xfail.txt:
#   an assertion listed in xfail.txt is a known gap (reported XFAIL, owner shown); a FAIL not listed there fails the run;
#   a listed assertion that now passes is reported XPASS and also fails the run until the line is removed (the ratchet only moves forward).
set -u
HERE=$(cd "$(dirname "$0")" && pwd); SRC=$(cd "$HERE/../.." && pwd)
IMG=fwqa-arch:1
free_gb=$(df --output=avail -BG /home | tail -1 | tr -dc 0-9); [ "${free_gb:-0}" -ge 8 ] || { echo "run-all: /home has under 8 GB free ($free_gb), not running" >&2; exit 2; }
docker image inspect $IMG >/dev/null 2>&1 || docker build -q -t $IMG "$HERE" >/dev/null || { echo "image build failed" >&2; exit 2; }
STG=$(mktemp -d "${TMPDIR:-/tmp}/fwqa-stage.XXXXXX"); trap 'rm -rf "$STG"' EXIT
"$HERE/stage.sh" "$SRC" "$STG" >/dev/null || exit 2
OUT=$(mktemp); fails=0; i=0
for s in "$HERE"/scn/*.sh; do
  n=$(basename "$s" .sh); [ $# -eq 0 ] || { m=0; for f in "$@"; do [[ $n == *$f* ]] && m=1; done; [ $m = 1 ] || continue; }
  c=fwqa-$n-$$
  extra=; [ -f "${s%.sh}.docker" ] && extra=$(cat "${s%.sh}.docker")
  SC=${SUNSHINE_CARE_SRC:-$SRC/../sunshine-care}; [ -d "$SC/sunshine_care" ] && extra="$extra -v $(cd "$SC" && pwd):/sc:ro"
  docker run --rm $extra --name "$c" --memory 2g --network none -e SCN=$n -e QA_DEBUG=${QA_DEBUG:-} -v "$SRC":/work:ro -v "$STG":/stage:ro $IMG \
    bash -c 'set -e; bash /work/test/fault/setup.sh; cd /; set +e; . /work/test/fault/lib.sh; trap "[ -z \"\$QA_DEBUG\" ] || { echo \"--- log \$LOG\"; tail -n 25 \$LOG; }" EXIT; . /work/test/fault/scn/'$n'.sh' >"$OUT.$n" 2>&1
  grep '^RESULT' "$OUT.$n" >> "$OUT" || echo "RESULT $n harness FAIL scenario produced no result: $(tail -3 "$OUT.$n" | tr '\n' ' ')" >> "$OUT"
done
declare -A X; while read -r id owner _; do [ -n "${id:-}" ] && [[ $id != \#* ]] && X[$id]=$owner; done < "$HERE/xfail.txt"
p=0 x=0 xp=0
while read -r _ scn a st msg; do
  id=$scn/$a
  case $st in
    SKIP) echo "SKIP  $id  $msg" ;;
    PASS) if [ -n "${X[$id]:-}" ]; then echo "XPASS $id (remove it from xfail.txt)"; xp=$((xp+1)); fails=$((fails+1)); else p=$((p+1)); echo "PASS  $id  $msg"; fi ;;
    FAIL) if [ -n "${X[$id]:-}" ]; then x=$((x+1)); echo "XFAIL $id  [${X[$id]}]  $msg"; else fails=$((fails+1)); echo "FAIL  $id  $msg"; fi ;;
  esac
done < "$OUT"
[ -z "${QA_DEBUG:-}" ] || cat "$OUT".* | grep -v "^RESULT"
echo "== pass $p, expected-fail $x, unexpected-pass $xp, unexpected-fail $((fails-xp)) =="
rm -f "$OUT" "$OUT".*; [ $fails -eq 0 ]
