import os
import shlex
import shutil
import subprocess
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / "pkgs/calamares/sunshinestars"
HARNESS = ROOT / "test/starmap_filter_ui.cpp"


def test_starmap_filter_state_and_fail_closed_ui(tmp_path):
    moc = shutil.which("qt6-moc") or ("/usr/lib/qt6/moc" if Path("/usr/lib/qt6/moc").exists() else None)
    if not moc or not shutil.which("g++") or not shutil.which("pkg-config"):
        pytest.skip("Qt 6 build tools are unavailable")
    modules = subprocess.run(
        ["pkg-config", "--cflags", "--libs", "Qt6Widgets", "Qt6Test"],
        text=True,
        capture_output=True,
    )
    if modules.returncode:
        pytest.skip("Qt 6 Widgets and Test development files are unavailable")

    generated_moc = tmp_path / "moc_StarMap.cpp"
    executable = tmp_path / "starmap-filter-ui"
    fakebin = tmp_path / "bin"
    fakebin.mkdir()
    fakecurl = fakebin / "curl"
    fakecurl.write_text('#!/bin/sh\nexit "${SUNSHINE_TEST_CURL_EXIT:-7}"\n')
    fakecurl.chmod(0o755)
    subprocess.run(
        [moc, f"-I{ROOT}", str(PLUGIN / "StarMap.h"), "-o", str(generated_moc)],
        check=True,
    )
    subprocess.run(
        [
            "g++",
            "-std=c++17",
            "-fPIC",
            f"-I{PLUGIN}",
            str(HARNESS),
            str(PLUGIN / "StarMap.cpp"),
            str(generated_moc),
            *shlex.split(modules.stdout),
            "-o",
            str(executable),
        ],
        check=True,
    )
    env = os.environ.copy()
    env["QT_QPA_PLATFORM"] = "offscreen"
    env["PATH"] = str(fakebin) + os.pathsep + env.get("PATH", "")
    for curl_exit in ("7", "0"):
        env["SUNSHINE_TEST_CURL_EXIT"] = curl_exit
        env["SUNSHINE_TEST_NETWORK_AVAILABLE"] = "1" if curl_exit == "0" else "0"
        result = subprocess.run([str(executable)], env=env, text=True, capture_output=True, check=True)
        assert "Starmap filter UI regression checks passed" in result.stdout
