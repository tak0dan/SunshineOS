# Fault: first mirror dead (connection refused), second alive. The update must succeed and record the failover.
printf 'Server = http://127.0.0.1:9/$repo\nServer = file:///repo\n' > /etc/pacman.d/mirrorlist
sed -i 's#^Server = file:///repo#Include = /etc/pacman.d/mirrorlist#' /etc/pacman.conf
run sunshine-update-run --yes
ok_if repaired "update finished although the first mirror is dead" [ "$RC" = 0 ]
ok_if strategy "failover to the second mirror is named (mirrors ladder)" a_strategy 'mirror.*(fail|next|second|fallback)|failover'
ok_if journal "mirror failover recorded" a_journal mirror
