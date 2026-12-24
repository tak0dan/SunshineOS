# Fault: an update was armed and the next boot never confirmed. Container has no btrfs/ESP, so the guard's own seam SUNSHINE_ROOT is used with a fake ESP;
# the assertions check the decision the guard makes, not a real boot (real boot: QEMU, see FRAMEWORK-TESTS.md).
export SUNSHINE_ROOT=/tmp/fakeroot; mkdir -p $SUNSHINE_ROOT/boot/efi/sunshine $SUNSHINE_ROOT/boot/grub $SUNSHINE_ROOT/etc/sunshine
echo armed > $SUNSHINE_ROOT/boot/efi/sunshine/bootstate
run sunshine-bootguard status
ok_if status_works "bootguard status runs on a fake root" [ "$RC" -le 3 ]
if command -v sunshine-care >/dev/null; then run sunshine-care boot-guard --simulate-unbooted
  ok_if repaired "an update that never booted triggers the boot ladder" grep -qiE 'rollback|previous kernel|fallback' $LOG
  ok_if journal "journaled" a_journal
else res repaired FAIL "no boot-time guard in the framework yet (sunshine-care-boot.service, spec section 10)"; res journal FAIL "no boot-time guard journal"; fi
