# Fault A: initramfs corrupt (empty). B: kernel image missing from /boot. C: first rung fails. Ladder: mkinitcpio -> reinstall kernel (cache) -> ... -> manual
: > /boot/initramfs-linux.img
run sunshine-health --fix --yes --only initramfs
ok_if repaired "corrupt initramfs rebuilt and the initramfs check is healthy" a_check_ok initramfs
ok_if strategy "rebuilt by the first rung (mkinitcpio)" grep -q mkinitcpio /tmp/mkinitcpio.calls
ok_if journal "journal evidence of the fix" a_journal
rm -f /boot/vmlinuz-linux /boot/initramfs-linux.img; : > /tmp/mkinitcpio.calls
run sunshine-health --fix --yes --only initramfs
ok_if repaired_kernel "missing kernel image restored (reinstall from cache)" a_check_ok initramfs
ok_if strategy_kernel "kernel reinstalled from the cache before any online source" a_strategy 'reinstall.*cache|cache.*reinstall'
ok_if repaired_initramfs_after "initramfs rebuilt after the kernel reinstall" [ -s /boot/initramfs-linux.img ]
: > /boot/initramfs-linux.img; touch /tmp/qa-mkinitcpio-fail; export QA_MKINITCPIO_FAIL=1
run sunshine-health --fix --yes --only initramfs
ok_if ladder_continues "when mkinitcpio fails the run ends with a result, not a crash" a_no_raw_errors
ok_if ladder_manual "when every rung fails the last rung prints exact manual commands" grep -qiE 'manual|chroot|arch-chroot|live' $LOG
