"""The Arch stage leaves its own GRUB on the ESP; the Eirwen hook must drop it and keep every other firmware entry."""
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INSTALLER = (ROOT / "profile/airootfs/usr/local/bin/sunshine-eirwen-install").read_text()


def test_stale_arch_loader_is_removed_after_the_target_is_cleared():
    clear = INSTALLER.index('eirwen_target.py "$target" --clear')
    cleanup = INSTALLER.index('rm -rf -- "$esp/EFI/SunshineOS"')
    assert clear < cleanup < INSTALLER.index('nixos="$target/etc/nixos"')
    assert 'mountpoint -q "$esp"' in INSTALLER
    assert "efibootmgr -q -b" in INSTALLER


def test_only_entries_labelled_exactly_sunshineos_are_selected():
    expression = re.search(r"sed -n '(s/\^Boot.*?/p)'", INSTALLER).group(1)
    listing = (
        "BootCurrent: 0001\nTimeout: 3 seconds\n"
        "Boot0001* SunshineOS\tHD(1,GPT)/File(\\EFI\\SunshineOS\\grubx64.efi)\n"
        "Boot0002* UEFI QEMU\tPciRoot(0x0)\n"
        "Boot0003  SunshineOS-other\n"
        "Boot000A  SunshineOS\n"
        "Boot0004* Windows Boot Manager\n"
    )
    out = subprocess.run(["sed", "-n", expression], input=listing, capture_output=True, text=True, check=True).stdout.split()
    assert out == ["0001", "000A"]


def test_nix_sandbox_stays_off_for_calamares_but_a_live_system_that_can_use_it_may_opt_in():
    channel = (ROOT / "profile/airootfs/usr/local/lib/sunshine/eirwen-nix-channel.sh").read_text()
    assert "sandbox = ${SUNSHINE_EIRWEN_NIX_SANDBOX:-false}" in channel
