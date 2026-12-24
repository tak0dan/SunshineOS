#!/usr/bin/env bash
# the VirtualBox host modules are loaded by sunshine-vbox-modules.service, only when they are built (no error lines at every start otherwise)
[ -n "${SUNSHINE_ROOT:-}" ] && exit 0
[ -f /usr/lib/systemd/system/sunshine-vbox-modules.service ] || exit 0
systemctl enable sunshine-vbox-modules.service >/dev/null 2>&1 || true
exit 0
