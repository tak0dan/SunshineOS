#!/usr/bin/env bash
# The hooks, boot-menu scripts and login drop-ins of sunshine-base act only where /var/lib/sunshine/flavor exists (see if-sunshine). Systems installed
# before that have no such file: an os-release that says Sunshine OS is the proof they are Sunshine systems. Then the login drop-ins (no longer owned
# by the package, so the update removed them) are put back by the identity step. Also done by the package's own upgrade scriptlet; this is the second net.
[ -n "${SUNSHINE_ROOT:-}" ] && exit 0
[ -s /var/lib/sunshine/flavor ] || {
  [ "$(sed -n 's/^ID=//p' /usr/lib/os-release 2>/dev/null | tr -d '"')" = sunshineos ] || exit 0   # not a Sunshine system: nothing to do
  install -d /var/lib/sunshine && echo sol > /var/lib/sunshine/flavor || exit 1
  echo "marked as a Sunshine system"
}
command -v sunshine-identity >/dev/null && sunshine-identity apply --quiet || exit 75
