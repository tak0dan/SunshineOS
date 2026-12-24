#!/usr/bin/env bash
# stage.sh SRC OUT: lay out what the Sunshine packages install (/usr/bin tools, /usr/lib/sunshine libs, health, boot-rebuild, update wrapper, hooks)
# from a checkout, the way tools/stage-base.sh does (same tool list, same /usr/local -> /usr rewrite), without needing the sunshineos-repo clone.
set -euo pipefail
SRC=$1 OUT=$2; O=$SRC/overlay/system
rm -rf "$OUT"; mkdir -p "$OUT"/{base,health,bootrebuild,update}/usr/bin "$OUT/base/usr/lib/sunshine" "$OUT/base/usr/share/libalpm/hooks"
list=$(sed -n '/^for s in /,/; do/p' "$SRC/tools/stage-base.sh" | sed 's/^for s in //; s/; do.*//; s/\\$//' | tr -s ' \n' ' ')
for s in $list; do [ -f "$O/usr/local/bin/sunshine-$s" ] && install -m755 "$O/usr/local/bin/sunshine-$s" "$OUT/base/usr/bin/sunshine-$s"; done
for f in "$O"/usr/local/lib/sunshine/*; do [ -f "$f" ] && grep -q "$(basename "$f")" "$SRC/tools/stage-base.sh" && cp -p "$f" "$OUT/base/usr/lib/sunshine/"; done
[ -d "$O/usr/share/libalpm/hooks" ] && cp -a "$O/usr/share/libalpm/hooks/." "$OUT/base/usr/share/libalpm/hooks/"
grep -rlI '/usr/local/lib/sunshine/' "$OUT/base" | xargs -r sed -i 's#/usr/local/lib/sunshine/#/usr/lib/sunshine/#g'
grep -rlI '/usr/local/bin/sunshine-' "$OUT/base" | xargs -r sed -i 's#/usr/local/bin/sunshine-#/usr/bin/sunshine-#g'
H=$SRC/pkgs/sunshine-health
install -Dm755 "$H/bin/sunshine-health" "$OUT/health/usr/bin/sunshine-health"
install -Dm755 "$H/bin/sunshine-health-hook" "$OUT/health/usr/lib/sunshine-health/sunshine-health-hook"
install -Dm644 -t "$OUT/health/usr/lib/sunshine-health/sunshine_health" "$H"/lib/sunshine_health/*.py
[ -d "$H/lib/sunshine_health/i18n" ] && cp -a "$H/lib/sunshine_health/i18n" "$OUT/health/usr/lib/sunshine-health/sunshine_health/"
install -Dm755 "$SRC/pkgs/sunshine-boot-rebuild/sunshine-boot-rebuild" "$OUT/bootrebuild/usr/bin/sunshine-boot-rebuild"
install -Dm755 "$SRC/pkgs/sunshine-update/sunshine-update" "$OUT/update/usr/bin/sunshine-update"
mkdir -p "$OUT/update/usr/lib/sunshine/evolution-engine"; cp -a "$SRC/pkgs/sunshine-update/engine/src" "$OUT/update/usr/lib/sunshine/evolution-engine/"
# framework self-repair parts, as stage-base does them (hooks/units from automation.d, fallback payload, integrity manifest); present only once the framework landed
B=$OUT/base
if [ -f "$SRC/tools/make-manifest.sh" ]; then
  A=$SRC/profile/airootfs; [ -d "$A/usr/share/sunshine/tools.d" ] || A=$SRC/overlay/system
  mkdir -p "$B/usr/share/sunshine/tools.d" "$B/usr/share/sunshine/automation.d"
  cp "$A"/usr/share/sunshine/tools.d/*.toml "$B/usr/share/sunshine/tools.d/" 2>/dev/null || true
  cp "$A"/usr/share/sunshine/automation.d/*.toml "$B/usr/share/sunshine/automation.d/" 2>/dev/null || true
  python3 "$SRC/tools/gen-automation.py" "$B/usr/share/sunshine/automation.d" "$B" >/dev/null
  [ -f "$B/usr/lib/sunshine/hook-run" ] && chmod 755 "$B/usr/lib/sunshine/hook-run"
  find "$B" -type d -exec chmod 755 {} +; find "$B" -type f -perm -u+x -exec chmod 755 {} +; find "$B" -type f ! -perm -u+x -exec chmod 644 {} +
  mkdir -p "$B/usr/share/sunshine/fallback"
  tar --zstd --owner=0 --group=0 --numeric-owner -C "$B" -cf "$B/usr/share/sunshine/fallback/framework.tar.zst" usr/bin/sunshine-selfheal usr/lib/sunshine/bootstrap.sh usr/lib/sunshine/hook-run usr/lib/sunshine/common.sh usr/lib/sunshine/ui.sh
  "$SRC/tools/make-manifest.sh" sunshine-base "$B" 0.9.9; "$SRC/tools/make-manifest.sh" --root "$B"
fi
# new framework pieces appear here when their packages land (selfheal, bootstrap): staged if present, so the same harness runs before and after
for f in sunshine-selfheal sunshine-care; do for d in "$SRC/pkgs/sunshine-care/bin" "$SRC/pkgs/sunshine-selfheal/bin" "$SRC/pkgs/sunshine-base/bin"; do [ -f "$d/$f" ] && install -Dm755 "$d/$f" "$OUT/base/usr/bin/$f"; done; done
[ -f "$SRC/pkgs/sunshine-care/lib/bootstrap.sh" ] && install -Dm644 "$SRC/pkgs/sunshine-care/lib/bootstrap.sh" "$OUT/base/usr/lib/sunshine/bootstrap.sh"
find "$OUT" -type f | wc -l
