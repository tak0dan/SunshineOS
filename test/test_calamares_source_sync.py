"""tak0dan/calamares-sunshine is generated from pkgs/calamares: the sync script must reproduce the layout the PKGBUILD builds from."""
import pathlib
import subprocess
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent


def test_sync_then_check_and_a_changed_patch_is_caught():
    with tempfile.TemporaryDirectory() as d:
        script = str(ROOT / "tools/sync-calamares-source.sh")
        subprocess.run(["bash", script, d], check=True)
        assert (pathlib.Path(d) / "PKGBUILD").exists()
        assert sorted(p.name for p in (pathlib.Path(d) / "patches").glob("*.patch")) == sorted(p.name for p in (ROOT / "pkgs/calamares").glob("*.patch"))
        for m in ("sunshinestars", "sunshineappsview", "sunshinedbpass", "sunshineswap"):
            assert (pathlib.Path(d) / "modules" / m / "CMakeLists.txt").exists()
        assert subprocess.run(["bash", script, "--check", d], capture_output=True).returncode == 0
        next((pathlib.Path(d) / "patches").glob("*.patch")).write_text("changed")
        assert subprocess.run(["bash", script, "--check", d], capture_output=True).returncode != 0
