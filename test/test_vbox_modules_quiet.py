import pathlib
import re
import subprocess

ROOT = pathlib.Path(__file__).resolve().parents[1]
OV = ROOT / "overlay/system"


def test_the_package_list_is_masked_and_the_loader_is_conditional_and_enabled():
    assert not [l for l in (OV / "etc/modules-load.d/virtualbox-host-dkms.conf").read_text().splitlines() if l.strip() and not l.startswith("#")]
    unit = (OV / "usr/lib/systemd/system/sunshine-vbox-modules.service").read_text()
    assert "ExecCondition=" in unit and "modprobe -a vboxdrv" in unit
    assert "sunshine-vbox-modules.service" in (ROOT / "profile/airootfs/usr/local/bin/sunshine-install").read_text()
    assert "modules-load.d/virtualbox-host-dkms.conf" in (ROOT / "tools/stage-base.sh").read_text()


def test_the_condition_fails_quietly_without_the_modules(tmp_path):
    cond = re.search(r"ExecCondition=(.*)", (OV / "usr/lib/systemd/system/sunshine-vbox-modules.service").read_text()).group(1)
    sh = cond.split("-c ", 1)[1].strip("'").replace("/usr/lib/modules", str(tmp_path)).replace("%v", subprocess.run(["uname", "-r"], capture_output=True, text=True).stdout.strip())
    r = subprocess.run(["sh", "-c", sh], capture_output=True, text=True)
    assert 1 <= r.returncode <= 254 and (r.stdout, r.stderr) == ("", "")   # systemd: 1..254 from ExecCondition = skip quietly
    d = tmp_path / subprocess.run(["uname", "-r"], capture_output=True, text=True).stdout.strip() / "updates/dkms"
    d.mkdir(parents=True); (d / "vboxdrv.ko.zst").write_bytes(b"x")
    assert subprocess.run(["sh", "-c", sh], capture_output=True).returncode == 0
