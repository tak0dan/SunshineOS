"""The time per stage must not include the wait for Enter at the end (an update window left open for hours logged '34228s Health check')."""
import pathlib
import re
import subprocess

TOOL = pathlib.Path(__file__).resolve().parents[1] / "overlay/system/usr/local/bin/sunshine-update-run"


def test_the_last_stage_ends_before_the_wait_for_enter(tmp_path):
    text = TOOL.read_text()
    finish = re.search(r"^finish\(\) \{.*$", text, re.M).group(0)
    stage = re.search(r"^_sun_stage\(\) \{.*$", text, re.M).group(0)
    script = f"""
SUN_TIMINGS={tmp_path}/t; SUN_STAGE_NAME="Health check"; SUN_STAGE_START=$((SECONDS - 5))
{stage}
{finish}
read() {{ SECONDS=$((SECONDS + 34000)); }}
finish 0
"""
    subprocess.run(["bash", "-c", script], check=True, capture_output=True)
    seconds = int(re.match(r"\s*(\d+)s", (tmp_path / "t").read_text()).group(1))
    assert seconds < 60
