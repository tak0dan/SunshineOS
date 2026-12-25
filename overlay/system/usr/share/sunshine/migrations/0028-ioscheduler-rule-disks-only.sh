#!/usr/bin/env bash
# /etc/udev/rules.d/60-sunshine-ioschedulers.rules written by an older "sunshine-performance on" matched partitions too (nvme0n1p1, sda1):
# they have no queue/scheduler, so udev logged  ATTR{queue/scheduler}="none"  errors for every partition on every boot.
# Rewritten to the current form (disks only) only when the file is exactly the old text; a file the owner edited stays. Safe to run twice.
[ -d /run/archiso ] && exit 0
ROOT=${SUNSHINE_ROOT:-}
f=$ROOT/etc/udev/rules.d/60-sunshine-ioschedulers.rules
[ -f "$f" ] || { echo "nothing to clean"; exit 0; }
old=$(cat <<'OLD'
ACTION=="add|change", KERNEL=="nvme[0-9]*n[0-9]*", ATTR{queue/scheduler}="none"
ACTION=="add|change", KERNEL=="sd[a-z]*|mmcblk[0-9]*", ATTR{queue/rotational}=="0", ATTR{queue/scheduler}="mq-deadline"
ACTION=="add|change", KERNEL=="sd[a-z]*", ATTR{queue/rotational}=="1", ATTR{queue/scheduler}="bfq"
OLD
)
[ "$(cat "$f")" = "$old" ] || { echo "nothing to clean"; exit 0; }
new=$(sed 's/^ACTION=="add|change", /ACTION=="add|change", SUBSYSTEM=="block", ENV{DEVTYPE}=="disk", /' <<<"$old")
if printf '%s\n' "$new" > "$f.new" && mv -f "$f.new" "$f"; then
  echo "60-sunshine-ioschedulers.rules now matches disks only"
  [ -n "$ROOT" ] || udevadm control --reload >/dev/null 2>&1 || true
else rm -f "$f.new"; echo "could not rewrite $f"; exit 1; fi
