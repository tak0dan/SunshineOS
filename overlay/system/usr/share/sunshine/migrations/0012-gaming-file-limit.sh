#!/usr/bin/env bash
# sunshine-gaming tune used to raise the SOFT open-file limit of every login to 1048576 (systemd keeps it at 1024 on purpose:
# programs using select() or closing every descriptor break or crawl). Remove that file when it is still exactly ours.
F=${SUNSHINE_ROOT:-}/etc/security/limits.d/90-sunshine-gaming.conf
[ -f "$F" ] || exit 0
[ "$(cat "$F")" = "$(printf '* soft nofile 1048576\n* hard nofile 1048576')" ] || exit 0
rm -f "$F" && echo "open-file limit of new logins is the systemd default again"
