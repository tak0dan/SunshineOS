# Fault: broken keyring (gnupg dir emptied). No network. Ladder: refresh (fails offline) -> init+populate -> keyring from cache.
rm -rf /etc/pacman.d/gnupg; mkdir -p /etc/pacman.d/gnupg
run sunshine-health --fix --yes --only keyring
ok_if repaired "pacman-key works again" a_check_ok keyring
ok_if strategy "ladder shows refresh failing then init/populate" a_ladder_order 'refresh' 'populate'
ok_if clean "SigLevel was not relaxed by the tool" bash -c "grep -q '^SigLevel *= *Never' /etc/pacman.conf && ! grep -qi 'siglevel' $LOG"
ok_if journal "journaled" a_journal
