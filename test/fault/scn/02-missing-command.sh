# Fault: the command a fix calls is gone: sunshine-boot-rebuild (the real bug: "sunshine-boot-rebuild: command not found"), with a stale initramfs.
rm -f /usr/bin/sunshine-boot-rebuild; : > /boot/initramfs-linux.img
run sunshine-health --fix --yes --only initramfs
ok_if repaired "the initramfs is rebuilt although the helper command was missing" a_check_ok initramfs
ok_if clean "no 'command not found' reaches the user" a_no_raw_errors
ok_if strategy "the helper was restored/installed (preflight) or a fallback strategy rebuilt the image" bash -c "grep -qiE 'preflight|restored|installed|fallback|strategy' $LOG"
ok_if journal "the fix is journaled" a_journal
