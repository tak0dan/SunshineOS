# Fault A: stale db.lck (no holder). Fault B: db.lck held by a live pacman: the tool must wait/refuse and must NOT delete it.
touch /var/lib/pacman/db.lck
run sunshine-fix-pacman
ok_if stale_removed "stale lock removed" [ ! -e /var/lib/pacman/db.lck ]
ok_if stale_strategy "ladder: holder check -> remove stale lock" a_strategy 'stale|holder|lock'
cp /bin/sleep /tmp/pacman; touch /var/lib/pacman/db.lck
( exec 9>/var/lib/pacman/db.lck; exec -a pacman /tmp/pacman 30 ) & sp=$!
sleep 1; RUN_TIMEOUT=20 run sunshine-update-run --yes
ok_if live_kept "a live holder's lock is not removed" [ -e /var/lib/pacman/db.lck ]
ok_if live_waits "the tool names the lock holder / waits" grep -qiE 'pacman.*(running|holds|holder)|waiting' $LOG
kill $sp 2>/dev/null
ok_if journal "journaled" a_journal
