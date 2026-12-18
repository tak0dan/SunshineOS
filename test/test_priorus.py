"""Priorus installer steps: every failure must surface, and the sun stays disabled until it is proven on a real install."""
import json
import os
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
BIN = ROOT / "profile/airootfs/usr/local/bin"
CALAMARES = ROOT / "profile/airootfs/etc/calamares"
MARKER = "var/lib/sunshine-portage/setup-complete"


def command(folder, name, body):
    path = folder / name
    path.write_text("#!/usr/bin/env bash\n" + body)
    path.chmod(0o755)


@pytest.fixture
def box(tmp_path):
    target, fake = tmp_path / "target", tmp_path / "bin"
    for folder in (target / "etc", target / "var", fake):
        folder.mkdir(parents=True)
    command(fake, "sunshine-flavor", "exit 0\n")
    command(fake, "chroot", "exit 0\n")
    command(fake, "sunshine-identity", "exit 0\n")
    command(fake, "sunshine-visuals", "exit 0\n")
    command(fake, "arch-chroot", 'shift; echo "$*" >>"$CALLS"; [[ -n "${FAIL:-}" && "$*" == *"$FAIL"* ]] && exit 1; exit 0\n')
    env = dict(os.environ, PATH=f"{fake}:{BIN}:/usr/bin:/bin", CALLS=str(tmp_path / "calls"))
    return target, fake, env


def install(box, **extra):
    target, _, env = box
    return subprocess.run([str(BIN / "sunshine-flavor-install"), str(target), "priorus"], env=dict(env, **extra), capture_output=True, text=True)


def test_priorus_is_disabled_on_the_star_map():
    flavor = json.loads((ROOT / "pkgs/sunshine-starmap/flavors/priorus.json").read_text())
    assert flavor["available"] is False and flavor["network_required"] is True


def test_complete_setup_leaves_the_marker(box):
    result = install(box)
    assert result.returncode == 0, result.stdout + result.stderr
    assert (box[0] / MARKER).is_file()


@pytest.mark.parametrize("step", ["pacman -Q sunshine-portage", "sunshine-portage setup", "sunshine-portage map", "sunshine-portage check"])
def test_each_failed_step_finishes_as_plain_sol_with_a_notice(box, step):
    target = box[0]
    (target / "var/lib/sunshine-portage").mkdir(parents=True)
    (target / MARKER).write_text("left over from an earlier attempt\n")
    (target / "var/lib/sunshine").mkdir(parents=True)
    (target / "var/lib/sunshine/flavor").write_text("priorus\n")
    result = install(box, FAIL=step)
    out = result.stdout + result.stderr
    assert result.returncode == 0, out
    assert not (target / MARKER).exists()
    assert (target / "var/lib/sunshine/flavor").read_text().strip() == "sol"
    assert "plain Sol" in (target / "etc/motd").read_text()
    assert (target / "var/lib/sunshine/priorus-setup-failed").is_file()
    assert "priorus:" in out and "plain Sol" in out


def test_setup_syncs_and_does_not_ask_for_the_unverifiable_binary_host(box):
    install(box)
    calls = Path(box[2]["CALLS"]).read_text()
    assert "sunshine-portage setup --sync" in calls and "--binhost" not in calls


def verify(box, flavor, tmp_path):
    choice = tmp_path / "choice"
    choice.write_text(flavor + "\n")
    return subprocess.run([str(BIN / "sunshine-priorus-setup"), str(box[0]), "--verify"],
                          env=dict(box[2], SUNSHINE_FLAVOR_FILE=str(choice)), capture_output=True, text=True)


def test_verify_step_fails_a_system_recorded_as_priorus_without_the_marker(box, tmp_path):
    assert verify(box, "priorus", tmp_path).returncode != 0
    assert verify(box, "sol", tmp_path).returncode == 0
    install(box)
    assert verify(box, "priorus", tmp_path).returncode == 0


def test_calamares_runs_the_verify_step_and_does_not_ignore_it():
    settings = (CALAMARES / "settings.conf").read_text()
    sequence = settings[settings.index("sequence:"):]
    assert sequence.index("  - bootloader") < sequence.index("shellprocess@priorus-verify") < sequence.index("  - umount")
    conf = (CALAMARES / "modules/shellprocess-priorus-verify.conf").read_text()
    assert "ignoreErrors" not in conf and "sunshine-priorus-setup ${ROOT} --verify" in conf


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
    {"pacman": '[[ "$1" == -Sy ]] && exit 1; exit 0\n'},                                  # databases cannot be refreshed
    {"pacman": '[[ "$*" == *sunshine-portage* ]] && exit 1; exit 0\n'},                   # packages not in any repository
    {"curl": '[[ "$*" == *gpgsig* ]] && exit 22; exit 0\n'},                              # snapshot signature not there
    {"curl": '[[ "$*" == *portage-latest.tar.xz ]] && exit 22; exit 0\n'},                # snapshot not there
])
def test_preflight_stops_before_partitioning(tmp_path, broken):
    result = preflight(tmp_path, **broken)
    assert result.returncode != 0
    assert "disk has not been changed" in result.stderr
