#!/usr/bin/env bash
set -euo pipefail
R=${SUNSHINE_ROOT:-}
GRUB=$R/etc/default/grub
WATCHDOG=$R/etc/systemd/system.conf.d/50-sunshine-watchdog.conf
if [ -f "$GRUB" ] && grep -q '^GRUB_CMDLINE_LINUX_DEFAULT=' "$GRUB"; then
  if ! grep '^GRUB_CMDLINE_LINUX_DEFAULT=' "$GRUB" | grep -qE '(^|[ =])panic=[0-9]+'; then
    sed -i '/^GRUB_CMDLINE_LINUX_DEFAULT=/ s/"$/ panic=30"/' "$GRUB"
  fi
  mkdir -p "$(dirname "$WATCHDOG")"
  cat > "$WATCHDOG" <<'EOF'
[Manager]
RuntimeWatchdogSec=30s
RebootWatchdogSec=5min
EOF
  rm -f "$R/etc/modprobe.d/sunshine-no-watchdog.conf"
  if command -v grub-mkconfig >/dev/null 2>&1 && [ -d "$R/boot/grub" ]; then
    grub-mkconfig -o "$R/boot/grub/grub.cfg"
  fi
fi
