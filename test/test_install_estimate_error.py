import pathlib
import re
import subprocess

ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRIPT = (ROOT / "profile/airootfs/usr/local/bin/sunshine-install").read_text()


def run_estimate(tmp_path, flavor_stderr, rc=1):
    body = re.search(r"^estimate_flavor_packages\(\) \{.*?^\}", SCRIPT, re.S | re.M).group(0)
    stub = tmp_path / "sunshine-flavor"
    stub.write_text(f"#!/bin/bash\necho {flavor_stderr!r} >&2\nexit {rc}\n")
    stub.chmod(0o755)
    harness = f'PREPARED=0 CLOCK_BAD=0 AUTO=1 FLAVOR=ferruginea MOONS=none\ndie() {{ echo "DIE: $*"; exit 1; }}\n{body}\nestimate_flavor_packages'
    return subprocess.run(["bash", "-c", harness], capture_output=True, text=True, env={"PATH": f"{tmp_path}:/usr/bin:/bin"})


def test_unknown_sun_is_not_blamed_on_the_network(tmp_path):
    out = run_estimate(tmp_path, "sunshine-flavor: unknown or unreleased Sun 'ferruginea'")
    assert "DIE: The Sun 'ferruginea' is unknown or not released" in out.stdout and "internet" not in out.stdout


def test_other_failures_still_say_check_internet_and_keep_the_cause(tmp_path):
    out = run_estimate(tmp_path, "curl: (6) Could not resolve host")
    assert "Check internet access" in out.stdout and "Could not resolve host" in out.stderr
