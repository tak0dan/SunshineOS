#!/usr/bin/env bash
# Static checks for the WSL builder: a few seconds, no Docker, no root, no build.
#   test/wsl-static.sh
# Checks that sunshineos-wsl-build.sh parses, that --dry-run exits 0 and prints the package list
# without root, that it does not create the output directory, and that --packages-from is read.
set -u
cd "$(dirname "$0")/.."
fail=0
ok()  { printf '  ok   %s\n' "$*"; }
bad() { printf '  FAIL %s\n' "$*"; fail=1; }

echo "== syntax"
for f in sunshineos-wsl-build.sh test/wsl-static.sh; do
  if bash -n "$f" 2>/tmp/wsl-static.err; then ok "$f parses"; else bad "$f: $(head -1 /tmp/wsl-static.err)"; fi
done

tmp=$(mktemp -d "${TMPDIR:-/tmp}/sunshineos-wsl-static.XXXXXX") || exit 1
trap 'rm -rf "$tmp"' EXIT

echo "== dry run (no root, no output)"
out=$tmp/dry-run.txt
if bash ./sunshineos-wsl-build.sh --dry-run --output "$tmp/out" >"$out" 2>"$tmp/err"; then
  ok "--dry-run exits 0"
else
  bad "--dry-run failed: $(tail -1 "$tmp/err")"
fi
for p in plasma-desktop kwin sudo; do
  grep -qx -- "$p" "$out" && ok "package list has $p" || bad "package list is missing $p"
done
n=$(grep -c '^[a-z0-9]' "$out" || true)
[ "${n:-0}" -gt 100 ] && ok "package list has $n names" || bad "package list looks empty ($n names)"
[ ! -e "$tmp/out" ] && ok "--dry-run created no output directory" || bad "--dry-run created $tmp/out"

echo "== --packages-from"
mkdir -p "$tmp/lists"
printf '# a custom list\nbase\nplasma-desktop\nwsl-static-only-package\n' > "$tmp/lists/packages.x86_64"
if bash ./sunshineos-wsl-build.sh --dry-run --packages-from "$tmp/lists" --output "$tmp/out2" >"$tmp/custom.txt" 2>"$tmp/err"; then
  ok "--packages-from exits 0"
else
  bad "--packages-from failed: $(tail -1 "$tmp/err")"
fi
grep -qx 'wsl-static-only-package' "$tmp/custom.txt" && ok "custom package list is used" \
  || bad "custom package list is not used"

echo "== [sunshine] stays signed in the build"
[ "$(grep -c 'SigLevel = .*TrustAll' sunshineos-wsl-build.sh)" = 1 ] && ok "only [sunshine-local] is unsigned" \
  || bad "the builder trusts more than the local repository without signatures"
grep -q 'releases/download' sunshineos-wsl-build.sh && bad "the builder carries its own repository address" \
  || ok "repository address comes from profile pacman.conf"
sed -n '/^\[sunshine\]$/,/^$/p' profile/airootfs/etc/pacman.conf | grep -qx 'SigLevel = PackageRequired DatabaseOptional' \
  && ok "profile [sunshine] requires signed packages" || bad "profile [sunshine] does not require signatures"

echo "== builder container and smoke test"
grep -q 'pacman -Sy --noconfirm --needed python' sunshineos-wsl-build.sh && ok "the builder installs python3 (tools/apply-components.sh needs it)" \
  || bad "the builder container has no python3: component swaps and the catalogue lookup fail"
grep -q '|| true   # local component swaps' sunshineos-wsl-build.sh && bad "component swap failures are swallowed" || ok "component swap failures are reported"
[ -x test/wsl-smoke.sh ] && ok "test/wsl-smoke.sh is executable" || bad "test/wsl-smoke.sh is not executable"
grep -q 'yes y | SUN_INHIBITED' test/wsl-smoke.sh && ok "the smoke test answers pacman's question" || bad "the smoke test gives sunshine-update no answer for pacman"

echo
if [ "$fail" = 0 ]; then echo "WSL static checks passed"; else echo "WSL static checks FAILED"; fi
[ "$(id -u)" = 0 ] && echo "note: run as a normal user to prove --dry-run needs no root" || true
exit "$fail"
