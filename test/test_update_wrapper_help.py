import pathlib
import subprocess

ROOT = pathlib.Path(__file__).resolve().parents[1]


def test_help_exits_zero_and_does_not_start_an_update():
    out = subprocess.run(["bash", str(ROOT / "profile/airootfs/usr/local/bin/sunshine-update"), "--help"], capture_output=True, text=True, timeout=20, env={"PATH": "/usr/bin:/bin"})
    assert out.returncode == 0 and "sunshine-update: update Sunshine OS" in out.stdout


def test_detect_location_option_is_not_a_directory(tmp_path):
    out = subprocess.run(["bash", str(ROOT / "profile/airootfs/usr/local/bin/sunshine-detect-location"), "--help"], capture_output=True, text=True, timeout=20, cwd=tmp_path)
    assert out.returncode == 0 and "usage" in out.stdout and not list(tmp_path.iterdir())
