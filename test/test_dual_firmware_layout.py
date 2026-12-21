from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AIROOT = ROOT / "profile/airootfs"


def test_text_installer_always_creates_and_mounts_both_boot_partitions_on_clean_install():
    text = (AIROOT / "usr/local/bin/sunshine-install").read_text()
    assert "-n1:0:+2G -t1:ef00 -c1:SUNSHINE_ESP" in text
    assert "-n3:0:+2M -t3:ef02 -c3:bios_grub" in text
    assert "DUAL_BOOT=1" in text
    assert 'if [ "$DUAL_BOOT" = 1 ]; then mount "$ESP" "$MNT/boot/efi"' in text
    assert "/usr/local/bin/sunshine-grub-sync '$DISK'" in text


def test_calamares_erase_layout_is_gpt_and_hybrid_and_sync_runs_after_native_grub():
    partition = (AIROOT / "etc/calamares/modules/partition.conf").read_text()
    assert "createHybridBootloaderLayout: true" in partition
    assert "defaultPartitionTableType: gpt" in partition
    order = (AIROOT / "etc/calamares/settings.conf").read_text()
    assert order.index("  - bootloader\n") < order.index("  - shellprocess@dualgrub\n")
    config = (AIROOT / "etc/calamares/modules/shellprocess-dualgrub.conf").read_text()
    assert "sunshine-calamares-dual-grub ${ROOT}" in config


def test_dual_sync_checks_both_partition_types_before_touching_grub():
    helper = (AIROOT / "usr/local/bin/sunshine-grub-sync").read_text()
    assert "c12a7328-f81f-11d2-ba4b-00a0c93ec93b" in helper
    assert "21686148-6449-6e6f-744e-656564454649" in helper
    assert "--target=i386-pc" in helper
    assert "--target=x86_64-efi" in helper
    assert "--removable" in helper
    assert "Single-firmware partition layout" in helper
    assert "--require-fallback" in helper
    assert "belongs to another system and was preserved" in helper


def test_grub_updates_refresh_both_targets_without_breaking_single_mode_systems():
    hook = (AIROOT / "usr/share/libalpm/hooks/99-sunshine-dual-grub.hook").read_text()
    helper = (AIROOT / "usr/local/bin/sunshine-grub-sync").read_text()
    assert "Target = grub" in hook
    assert "PostTransaction" in hook
    assert "exit 0" in helper
