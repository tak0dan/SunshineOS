# Fault: an update died mid-way: db.lck left, a half-downloaded .part in the cache, update.state says stage=install. Expect: resume/verify, lock+part removed.
mkdir -p /var/lib/sunshine/care; echo '{"stage":"install","pkgs":["qa-app"],"txn":"t1"}' > /var/lib/sunshine/care/update.state
touch /var/lib/pacman/db.lck; head -c 4096 /dev/zero > /var/cache/pacman/pkg/qa-app-2.0-1-any.pkg.tar.zst.part
run sunshine-update --repair
ok_if repaired "lock and partial download cleaned" bash -c '[ ! -e /var/lib/pacman/db.lck ] && ! ls /var/cache/pacman/pkg/*.part >/dev/null 2>&1'
ok_if strategy "the saved stage was resumed" a_strategy resum
ok_if consistent "pacman -Dk is clean" bash -c 'pacman -Dk >/dev/null 2>&1'
ok_if journal "journaled" a_journal install
