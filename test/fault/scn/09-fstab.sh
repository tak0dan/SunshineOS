# Fault: bad fstab entries (unknown UUID without nofail; a malformed line). Expect: backup, entry made nofail or commented, boot not blocked.
printf 'UUID=dead-beef-0000 /data ext4 defaults 0 2\nthis line is not valid\n' >> /etc/fstab
run sunshine-health --fix --yes --only fstab
ok_if repaired "the fstab check is healthy: no unresolvable entry blocks boot" bash -c "sunshine-health run fstab >/dev/null 2>&1"
ok_if backup "a backup of fstab was kept" bash -c 'ls /etc/fstab.* /var/lib/sunshine/care/backup* 2>/dev/null | grep -q .'
ok_if strategy "ladder: nofail -> comment out -> manual" a_strategy 'nofail|comment'
ok_if journal "journaled with before/after" a_journal
