"""Priorus preflight: the network, the packages and the signed Gentoo snapshot are checked before Calamares partitions the disk."""
import os
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
BIN = ROOT / "profile/airootfs/usr/local/bin"
CALAMARES = ROOT / "profile/airootfs/etc/calamares"


def command(folder, name, body):
    path = folder / name
    path.write_text("#!/usr/bin/env bash\n" + body)
    path.chmod(0o755)


def preflight(tmp_path, sun="priorus", pacman="exit 0\n", curl="exit 0\n"):
    fake = tmp_path / "pf"
    fake.mkdir(exist_ok=True)
    command(fake, "pacman", pacman)
    command(fake, "curl", curl)
    choice = tmp_path / "choice"
    choice.write_text(sun + "\n")
    return subprocess.run([str(BIN / "sunshine-priorus-preflight")], capture_output=True, text=True,
                          env=dict(os.environ, PATH=f"{fake}:/usr/bin:/bin", SUNSHINE_FLAVOR_FILE=str(choice)))


def test_preflight_passes_only_when_everything_is_there(tmp_path):
    assert preflight(tmp_path).returncode == 0
    assert preflight(tmp_path, sun="sol", pacman="exit 1\n", curl="exit 1\n").returncode == 0


@pytest.mark.parametrize("broken", [
    {"pacman": '[[ "$*" == *" -Sy "* ]] && exit 1; exit 0\n'},                                  # databases cannot be refreshed
    {"pacman": '[[ "$*" == *sunshine-portage* ]] && exit 1; exit 0\n'},                   # packages not in any repository
    {"curl": '[[ "$*" == *gpgsig* ]] && exit 22; exit 0\n'},                              # snapshot signature not there
    {"curl": '[[ "$*" == *portage-latest.tar.xz ]] && exit 22; exit 0\n'},                # snapshot not there
])
def test_preflight_stops_before_partitioning(tmp_path, broken):
    result = preflight(tmp_path, **broken)
    assert result.returncode != 0
    assert "disk has not been changed" in result.stderr


def test_preflight_never_touches_the_live_package_database(tmp_path):
    """-Sy on the live database followed by an install is a partial upgrade; every pacman call must use a throw-away --dbpath."""
    log = tmp_path / "calls"
    result = preflight(tmp_path, pacman=f'echo "$@" >> {log}; exit 0\n')
    assert result.returncode == 0
    calls = log.read_text().splitlines()
    assert len(calls) == 2 and all(c.startswith("--dbpath ") for c in calls)
    dbs = {c.split()[1] for c in calls}
    assert len(dbs) == 1 and not Path(dbs.pop()).exists()          # cleaned up
    assert any(" -Sy " in c for c in calls) and any(" -Sp " in c for c in calls)
    assert not any(c.split()[1] == "/var/lib/pacman" for c in calls)


def test_calamares_runs_the_preflight_before_partitioning():
    settings = (CALAMARES / "settings.conf").read_text()
    sequence = settings[settings.index("sequence:"):]
    assert sequence.index("shellprocess@priorus-preflight") < sequence.rindex("  - partition")
