#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
T=$(mktemp -d)
trap 'rm -rf "$T"' EXIT
mkdir -p "$T/bin"
cat > "$T/bin/paccheck" <<'SH'
#!/bin/sh
printf '%s\n' "$*" > "$PACHECK_ARGS"
if [ "$PACHECK_MODE" = damaged ]; then
  echo "sunshine-base: '/usr/bin/sunshine-tool' sha256sum mismatch (expected 0)"
  exit 1
fi
exit 0
SH
cat > "$T/bin/notify-send" <<'SH'
#!/bin/sh
printf '%s\n' "$*" > "$NOTICE_ARGS"
SH
chmod +x "$T/bin/"*
PACHECK_ARGS=$T/paccheck.args PACHECK_MODE=clean PATH="$T/bin:$PATH" overlay/system/usr/local/bin/sunshine-sanity --package-integrity > "$T/clean.out"
grep -q -- '--files --sha256sum --quiet' "$T/paccheck.args"
! grep -q 'problem' "$T/clean.out"
if PACHECK_ARGS=$T/paccheck.args PACHECK_MODE=damaged PATH="$T/bin:$PATH" overlay/system/usr/local/bin/sunshine-sanity --package-integrity > "$T/damaged.out"; then
  echo 'damaged package files were accepted' >&2
  exit 1
fi
grep -q "'/usr/bin/sunshine-tool' sha256sum mismatch" "$T/damaged.out"
R=$T/root
mkdir -p "$R/var/lib/sunshine"
printf 'The last update did not start. Sunshine OS restored the earlier system.\n' > "$R/var/lib/sunshine/rollback-notice"
printf "#!/bin/sh\n" > "$T/bin/checkupdates"; chmod +x "$T/bin/checkupdates"
notify() { XDG_STATE_HOME=$T/state NOTICE_ARGS=$T/notice.args SUNSHINE_ROOT=$R PATH="$T/bin:$PATH" profile/airootfs/usr/local/bin/sunshine-update-notifier >/dev/null 2>&1 || true; }
notify
grep -q 'System restored after a failed update' "$T/notice.args"
grep -q 'restored the earlier system' "$T/notice.args"
rm "$T/notice.args"; notify; test ! -e "$T/notice.args"   # shown once per user
grep -q 'pacutils' profile/packages.x86_64
grep -q "'pacutils'" pkgs/sunshine-base/PKGBUILD
printf 'selfrepair stage 5: package integrity and rollback notice passed\n'
