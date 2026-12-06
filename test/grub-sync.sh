#!/usr/bin/env bash
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
SYNC="$ROOT/BUILDING_MATERIALS/newpkgs/sunshine-handoff/bin/sunshine-grub-sync"
T=$(mktemp -d)
trap 'rm -rf "$T"' EXIT
mkdir -p "$T/boot/grub" "$T/bin"
printf 'menuentry old { true; }\n' > "$T/boot/grub/grub.cfg"
chmod 640 "$T/boot/grub/grub.cfg"
cat > "$T/bin/mkconfig" <<'SCRIPT'
#!/bin/sh
[ "$1" = -o ] || exit 3
printf 'menuentry new { true; }\n' > "$2"
SCRIPT
cat > "$T/bin/check" <<'SCRIPT'
#!/bin/sh
grep -q '^menuentry new' "$1"
SCRIPT
chmod +x "$T/bin/"*
env SUNSHINE_GRUB_CFG="$T/boot/grub/grub.cfg" \
  SUNSHINE_GRUB_MKCONFIG="$T/bin/mkconfig" \
  SUNSHINE_GRUB_SCRIPT_CHECK="$T/bin/check" "$SYNC"
grep -q '^menuentry new' "$T/boot/grub/grub.cfg"
[ "$(stat -c %a "$T/boot/grub/grub.cfg")" = 640 ]
[ -z "$(find "$T/boot/grub" -name '.grub.cfg.sunshine.*' -print -quit)" ]

# Invalid generator output must leave the existing menu untouched.
printf 'menuentry old { true; }\n' > "$T/boot/grub/grub.cfg"
cat > "$T/bin/mkconfig" <<'SCRIPT'
#!/bin/sh
printf 'not a menu\n' > "$2"
SCRIPT
chmod +x "$T/bin/mkconfig"
if env SUNSHINE_GRUB_CFG="$T/boot/grub/grub.cfg" \
  SUNSHINE_GRUB_MKCONFIG="$T/bin/mkconfig" \
  SUNSHINE_GRUB_SCRIPT_CHECK="$T/bin/check" "$SYNC"; then
  echo 'expected invalid GRUB output to fail' >&2
  exit 1
fi
grep -q '^menuentry old' "$T/boot/grub/grub.cfg"
[ -z "$(find "$T/boot/grub" -name '.grub.cfg.sunshine.*' -print -quit)" ]

# A system without GRUB is a no-op, not a transaction failure.
env SUNSHINE_GRUB_CFG="$T/missing/grub.cfg" \
  SUNSHINE_GRUB_MKCONFIG="$T/missing/mkconfig" "$SYNC"
echo 'GRUB sync tests passed'

# The hook must be installed as part of the default target package set.
grep -qx 'sunshine-handoff' "$ROOT/profile/packages.x86_64"
grep -q 'install -Dm755 bin/sunshine-grub-sync' "$ROOT/pkgs/sunshine-handoff/PKGBUILD"
grep -q 'install -Dm755 bin/sunshine-grub-sync' "$ROOT/BUILDING_MATERIALS/newpkgs/sunshine-handoff/PKGBUILD"
grep -q '^Target = linux-\*$' "$ROOT/BUILDING_MATERIALS/newpkgs/sunshine-handoff/hooks/99-sunshine-kernel-grub.hook"
grep -q '^Exec = /usr/bin/sunshine-grub-sync$' "$ROOT/BUILDING_MATERIALS/newpkgs/sunshine-handoff/hooks/99-sunshine-kernel-grub.hook"
