"""The time per stage must not include the wait for Enter at the end (an update window left open for hours logged '34228s Health check')."""
import pathlib
import re
import subprocess

TOOL = pathlib.Path(__file__).resolve().parents[1] / "overlay/system/usr/local/bin/sunshine-update-run"


def test_the_last_stage_ends_before_the_wait_for_enter(tmp_path):
    text = TOOL.read_text()
    finish = re.search(r"^finish\(\) \{.*$", text, re.M).group(0)
    stage = re.search(r"^_sun_stage\(\) \{.*?^\}$", text, re.M | re.S).group(0)
    script = f"""
ul_journal() {{ :; }}; ul_stage_of() {{ echo health; }}; ul_state_set() {{ :; }}; SUN_WAIT=0
SUN_TIMINGS={tmp_path}/t; SUN_STAGE_NAME="Health check"; SUN_STAGE_START=$((SECONDS - 5))
{stage}
{finish}
read() {{ SECONDS=$((SECONDS + 34000)); }}
finish 0
"""
    subprocess.run(["bash", "-c", script], check=True, capture_output=True)
    seconds = int(re.match(r"\s*(\d+)s", (tmp_path / "t").read_text()).group(1))
    assert seconds < 60


def test_waiting_for_a_person_is_not_stage_time(tmp_path):
    text = TOOL.read_text()
    stage = re.search(r"^_sun_stage\(\) \{.*?^\}$", text, re.M | re.S).group(0)
    script = f"""
ul_journal() {{ :; }}; ul_stage_of() {{ echo x; }}; ul_state_set() {{ :; }}
SUN_TIMINGS={tmp_path}/t; SUN_STAGE_NAME="Pacnew"; SUN_STAGE_START=$((SECONDS - 400)); SUN_WAIT=395
{stage}
_sun_stage ""
"""
    subprocess.run(["bash", "-c", script], check=True, capture_output=True)
    assert int(re.match(r"\s*(\d+)s", (tmp_path / "t").read_text()).group(1)) <= 5


def _block(stage_name):
    text = TOOL.read_text()
    return text[text.index(stage_name[0]):text.index(stage_name[1])]


def _run_cancel(tmp_path, signal, unfin="", txn_open=1):
    block = _block(("_sun_stage() {", "if declare -f say >/dev/null")).replace("/var/log/sunshine", str(tmp_path / "log"))
    d = tmp_path
    script = f"""
ul_journal() {{ printf '%s|%s|%s|%s\\n' "$1" "$2" "$3" "$4" >> "{d}/journal"; }}
ul_stage_of() {{ echo install; }}
ul_state_set() {{ printf '%s\\n' "$1" >> "{d}/state"; }}
ul_unfinished_pkgs() {{ printf '%s' "{unfin}"; }}
ul_txn_open() {{ return {txn_open}; }}
report_skipped() {{ :; }}
progress() {{ printf '%s|%s\\n' "$1" "$2" >> "{d}/progress"; }}
bad() {{ echo "BAD $*"; }}
loc() {{ printf '%s' "$*"; }}
SUN_TIMINGS="{d}/timings"; SUN_STAGE_NAME=; SUN_STAGE_START=$SECONDS; SUN_WAIT=0; SUN_ABORTED=
{block}
say() {{ _sun_stage "$*"; }}
say "Updating system packages"
kill -s {signal} $$
echo NOT-REACHED
"""
    import subprocess
    r = subprocess.run(["bash", "-c", script], capture_output=True, text=True, timeout=20)
    return r


def test_signal_cancels_cleanly_and_marks_the_previous_stage_failed(tmp_path):
    for sig, code in (("INT", 130), ("TERM", 143), ("HUP", 129)):
        d = tmp_path / sig
        d.mkdir()
        r = _run_cancel(d, sig)
        assert r.returncode == code, (sig, r.stdout, r.stderr)
        assert "NOT-REACHED" not in r.stdout
        assert "BAD Update canceled." in r.stdout
        journal = (d / "journal").read_text().splitlines()
        assert any(line.startswith("install|running|Updating system packages|") for line in journal)
        assert any(line.startswith("install|failed|Updating system packages (canceled)|") for line in journal)
        assert not any("|succeeded|" in line for line in journal)
        assert (d / "state").read_text().splitlines()[-1] == "done"
        assert (d / "progress").read_text().splitlines()[-1] == f"RESULT|{code}"


def test_signal_leaves_the_state_pending_when_pacman_was_in_a_transaction(tmp_path):
    d = tmp_path / "open-txn"; d.mkdir()
    r = _run_cancel(d, "INT", txn_open=0)
    assert r.returncode == 130
    assert "done" not in (d / "state").read_text().splitlines()
    d = tmp_path / "unfinished"; d.mkdir()
    r = _run_cancel(d, "INT", unfin="glibc", txn_open=1)
    assert r.returncode == 130
    assert "done" not in (d / "state").read_text().splitlines()


def test_signal_works_with_a_minimal_update_lib_without_the_helpers(tmp_path):
    block = _block(("_sun_stage() {", "if declare -f say >/dev/null")).replace("/var/log/sunshine", str(tmp_path / "log"))
    d = tmp_path
    script = f"""
ul_journal() {{ printf '%s|%s|%s|%s\\n' "$1" "$2" "$3" "$4" >> "{d}/journal"; }}
ul_stage_of() {{ echo install; }}
ul_state_set() {{ printf '%s\\n' "$1" >> "{d}/state"; }}
report_skipped() {{ :; }}
progress() {{ printf '%s|%s\\n' "$1" "$2" >> "{d}/progress"; }}
bad() {{ echo "BAD $*"; }}
loc() {{ printf '%s' "$*"; }}
SUN_TIMINGS="{d}/timings"; SUN_STAGE_NAME=; SUN_STAGE_START=$SECONDS; SUN_WAIT=0; SUN_ABORTED=
{block}
say() {{ _sun_stage "$*"; }}
say "Updating system packages"
kill -s TERM $$
"""
    import subprocess
    r = subprocess.run(["bash", "-c", script], capture_output=True, text=True, timeout=20)
    assert r.returncode == 143
    assert "BAD Update canceled." in r.stdout
    assert (d / "state").read_text().splitlines()[-1] == "done"
    assert (d / "progress").read_text().splitlines()[-1] == "RESULT|143"
