"""The Arch stage leaves its own GRUB on the ESP; the Eirwen hook must drop it and keep every other firmware entry."""
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INSTALLER = (ROOT / "profile/airootfs/usr/local/bin/sunshine-eirwen-install").read_text()


def test_stale_arch_loader_is_removed_only_after_nixos_install_succeeded():
    """A failed nixos-install must leave the ESP and the firmware entries as they were (set -e stops before the removal)."""
    install = INSTALLER.index('"$nixos_tools/bin/nixos-install" --root')
    verified = INSTALLER.index("NixOS system closure was not installed")
    call = INSTALLER.index("\nremove_stale_arch_loader\n")
    assert INSTALLER.index('eirwen_target.py "$target" --clear') < install < verified < call
    assert call < INSTALLER.index('printf \'eirwen\\n\' > "$target/var/lib/sunshine/flavor"')
    assert INSTALLER.count('rm -rf -- "$esp/EFI/SunshineOS"') == 1 and INSTALLER.index('rm -rf -- "$esp/EFI/SunshineOS"') < call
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


def _cleanup_function():
    start = INSTALLER.index("cleanup() {")
    return INSTALLER[start:INSTALLER.index("\n}\n", start) + 3]


def test_cleanup_never_deletes_through_a_mount_that_would_not_unmount(tmp_path):
    """A failed umount must leave the bind mount of the user's target alone: rm -rf through it would delete the installed system."""
    root = tmp_path / "install_root"
    (root / "etc").mkdir(parents=True)
    (root / "etc/keep").write_text("user data")
    bindir = tmp_path / "bin"
    bindir.mkdir()
    for name, body in (("mountpoint", "exit 0"), ("umount", "exit 32")):
        (bindir / name).write_text("#!/bin/sh\n" + body + "\n")
        (bindir / name).chmod(0o755)
    script = f'install_root={root}\n{_cleanup_function()}\ncleanup\n'
    subprocess.run(["bash", "-c", script], env={"PATH": f"{bindir}:/usr/bin:/bin"}, check=True, capture_output=True)
    assert (root / "etc/keep").read_text() == "user data"


def test_cleanup_removes_the_empty_directory_after_a_clean_unmount(tmp_path):
    root = tmp_path / "install_root"
    root.mkdir()
    bindir = tmp_path / "bin"
    bindir.mkdir()
    (bindir / "mountpoint").write_text("#!/bin/sh\nexit 1\n")
    (bindir / "mountpoint").chmod(0o755)
    script = f'install_root={root}\n{_cleanup_function()}\ncleanup\n'
    subprocess.run(["bash", "-c", script], env={"PATH": f"{bindir}:/usr/bin:/bin"}, check=True, capture_output=True)
    assert not root.exists()
