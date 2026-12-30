"""The Betelgeuse first-boot setup must not hold the boot: found by the VM matrix (s2-04c: multi-user.target waited 8+ minutes for it)."""
import configparser
import pathlib
import shutil
import subprocess
import tempfile

import pytest

UNIT = pathlib.Path(__file__).resolve().parent.parent / "pkgs/sunshine-edition-betelgeuse/sunshine-betelgeuse-firstboot.service"


def parsed():
    cp = configparser.ConfigParser(strict=False, interpolation=None)
    cp.optionxform = str
    cp.read_string(UNIT.read_text())
    return cp


def test_start_job_ends_at_once_and_the_work_has_a_limit():
    service = parsed()["Service"]
    assert service["Type"] == "simple"            # oneshot would block multi-user.target / graphical.target / sunshine-care-boot-ok
    assert int(service["RuntimeMaxSec"]) <= 3600
    assert service["IOSchedulingClass"] == "idle" and int(service["Nice"]) > 0


def test_it_never_orders_itself_before_the_boot_targets():
    unit = parsed()["Unit"]
    for key in ("Before", "RequiredBy"):
        assert not any(t in unit.get(key, "") for t in ("multi-user.target", "graphical.target", "sunshine-care-boot-ok"))


@pytest.mark.skipif(not shutil.which("systemd-analyze"), reason="systemd-analyze not installed")
def test_systemd_accepts_the_unit():
    with tempfile.TemporaryDirectory() as d:
        copy = pathlib.Path(d) / UNIT.name
        copy.write_text(UNIT.read_text().replace("/usr/lib/sunshine/betelgeuse-firstboot", "/bin/true"))
        out = subprocess.run(["systemd-analyze", "verify", str(copy)], capture_output=True, text=True)
        assert "Unknown key" not in out.stderr and "Invalid" not in out.stderr, out.stderr
