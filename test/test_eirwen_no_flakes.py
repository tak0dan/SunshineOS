"""Owner rule: Eirwen is a plain /etc/nixos/configuration.nix system. No flakes, anywhere, ever."""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# Every file that makes up or installs Eirwen (maintained sources and the runtime copies).
EIRWEN_FILES = [
    *sorted(p for p in (ROOT / "nixos/eirwen").rglob("*") if p.is_file() and p.suffix in {".nix", ".py", ".md", ""} and "assets" not in p.parts),
    *sorted((ROOT / "profile/airootfs/usr/local/bin").glob("sunshine-*eirwen*")),
    ROOT / "profile/airootfs/usr/local/bin/sunshine-nix-preflight",
    ROOT / "profile/airootfs/usr/local/lib/sunshine/eirwen-nix-channel.sh",
    ROOT / "overlay/system/usr/local/lib/sunshine/eirwen_target.py",
    ROOT / "pkgs/sunshine-starmap/flavors/eirwen.json",
]
# "Flakes remain disabled" prose and the guard's own words are fine; enabling or using them is not.
FORBIDDEN = [
    r"experimental-features[^\n]*\bflakes\b",
    r"--flake\b",
    r"\bnix\s+flake\b",
    r"\bflake\.(nix|lock)\b",
    r"\bbuiltins\.getFlake\b",
    r"\bnixosConfigurations\b",
    r"\binputs\.nixpkgs\b",
    r"\bnixos-rebuild\b[^\n]*#",
]


def test_no_flake_files_are_tracked_anywhere():
    files = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.splitlines()
    flakes = [f for f in files if Path(f).name in {"flake.nix", "flake.lock"}]
    assert flakes == []


def test_eirwen_sources_never_enable_or_use_flakes():
    assert EIRWEN_FILES
    for path in EIRWEN_FILES:
        if not path.is_file() or path.name == "README.md":
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        for pattern in FORBIDDEN:
            assert not re.search(pattern, text), f"{path.relative_to(ROOT)} matches {pattern}"


def test_generator_never_writes_flakes_even_with_every_option(tmp_path):
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import test_eirwen as base
    selection, catalogue = base.make_eirwen_app_inputs(tmp_path, ["firefox"])
    target = tmp_path / "target"
    (target / "etc/nixos").mkdir(parents=True)
    (target / "etc/nixos/configuration.nix").write_text((ROOT / "nixos/eirwen/configuration.nix").read_text())
    (target / "boot/efi").mkdir(parents=True)
    by_id = tmp_path / "id"
    by_id.mkdir()
    (by_id / "virtio-x").symlink_to("/dev/vda")
    fakebin = tmp_path / "bin"
    fakebin.mkdir()
    base.make_command(fakebin, "findmnt", f'case "$*" in *TARGET*) echo {target};; *OPTIONS*) echo rw;; *SOURCE*boot/efi*) echo /dev/vda1;; *FSTYPE*boot/efi*) echo vfat;; *SOURCE*) echo /dev/vda2;; *FSTYPE*) echo ext4;; esac\n')
    base.make_command(fakebin, "blkid", 'echo "ROOT-UUID"\n')
    base.make_command(fakebin, "cryptsetup", "exit 1\n")
    base.make_command(fakebin, "lsblk", 'echo vda\n')
    result = subprocess.run(
        [sys.executable, str(ROOT / "nixos/eirwen/configure-install.py"), str(target), "demo_user", "allow-unfree,experimental-features",
         str(selection), str(catalogue), f"--test-disk-by-id-dir={by_id}"],
        env=dict(os.environ, PATH=f"{fakebin}:/usr/bin:/bin"), capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    written = "".join(p.read_text() for p in (target / "etc/nixos").glob("*.nix"))
    assert 'experimental-features = [ "nix-command" ]' in written
    assert "flakes" not in written
    assert not list((target / "etc/nixos").glob("flake*"))


def test_starmap_option_text_keeps_flakes_disabled():
    data = json.loads((ROOT / "pkgs/sunshine-starmap/flavors/eirwen.json").read_text())
    experimental = next(o for o in data["options"] if o["id"] == "experimental-features")
    assert "Flakes remain disabled" in experimental["description"]
