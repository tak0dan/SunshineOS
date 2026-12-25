import os
import pathlib
import subprocess

ROOT = pathlib.Path(__file__).resolve().parents[1]


def test_old_versions_are_replaced_and_installer_packages_staged(tmp_path):
    (tmp_path / "src").mkdir()
    root = tmp_path / "root"
    (root / "repo").mkdir(parents=True)
    (root / "profile/airootfs/usr/share/sunshine/pkgs").mkdir(parents=True)
    (root / "repo/sunshine-base-0.9-1-any.pkg.tar.zst").write_text("old")
    (root / "repo/sunshine-update-1-1-any.pkg.tar.zst").write_text("u")      # unchanged installer packages come from repo/
    (root / "repo/sunshine-crypto-profile-1-1-any.pkg.tar.zst").write_text("c")
    for n in ("sunshine-base-0.9-2-any", "sunshine-health-2.0.0-1-any"):
        (tmp_path / "src" / f"{n}.pkg.tar.zst").write_text(n)
    subprocess.run(["bash", str(ROOT / "tools/test-channel.sh"), str(tmp_path / "src")], check=True,
                   env={**os.environ, "SUNSHINE_ROOT": str(root)}, capture_output=True)
    assert sorted(p.name for p in (root / "repo").iterdir()) == ["sunshine-base-0.9-2-any.pkg.tar.zst", "sunshine-crypto-profile-1-1-any.pkg.tar.zst", "sunshine-health-2.0.0-1-any.pkg.tar.zst", "sunshine-update-1-1-any.pkg.tar.zst"]
    assert sorted(p.name for p in (root / "profile/airootfs/usr/share/sunshine/pkgs").iterdir()) == ["sunshine-base-0.9-2-any.pkg.tar.zst", "sunshine-crypto-profile-1-1-any.pkg.tar.zst", "sunshine-update-1-1-any.pkg.tar.zst"]
