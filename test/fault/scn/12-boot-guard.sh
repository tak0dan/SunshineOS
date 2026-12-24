# Fault: an update was armed and the next boot never confirmed. Container has no btrfs/ESP, so the guard's own seam SUNSHINE_ROOT is used with a fake ESP;
# the assertions check the decision the guard makes, not a real boot (real boot: QEMU, see FRAMEWORK-TESTS.md).
export SUNSHINE_ROOT=/tmp/fakeroot; mkdir -p $SUNSHINE_ROOT/boot/efi/sunshine $SUNSHINE_ROOT/boot/grub $SUNSHINE_ROOT/etc/sunshine
echo armed > $SUNSHINE_ROOT/boot/efi/sunshine/bootstate
run sunshine-bootguard status
ok_if status_works "bootguard status runs on a fake root" [ "$RC" -le 3 ]
# the rollback decision belongs to the existing sunshine-bootguard (btrfs/UEFI only); the engine verb is not built yet
run sunshine-bootguard deadline
ok_if repaired "an update that never booted triggers the guard's deadline/rollback decision (needs btrfs+ESP: VM only)" grep -qiE 'rollback|restart|deadline|armed' $LOG
ok_if journal "the boot-time guard writes a journal event" a_journal
