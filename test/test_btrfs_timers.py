import pathlib
import subprocess

TOOL = pathlib.Path(__file__).resolve().parents[1] / "overlay/system/usr/local/bin/sunshine-btrfs-timers"


def run(tmp_path, fstype):
    for name, body in (("findmnt", f"echo {fstype}"), ("systemctl", f'echo "$@" >> {tmp_path}/calls')):
        (tmp_path / name).write_text("#!/bin/sh\n" + body + "\n")
        (tmp_path / name).chmod(0o755)
    subprocess.run(["bash", str(TOOL), "/mnt"], check=True, env={"PATH": f"{tmp_path}:/usr/bin"})
    calls = tmp_path / "calls"
    return calls.read_text() if calls.exists() else ""


def test_btrfs_root_gets_both_timers(tmp_path):
    assert run(tmp_path, "btrfs") == "--root /mnt enable btrfs-scrub@-.timer sunshine-btrfs-balance.timer\n"


def test_other_filesystems_are_left_alone(tmp_path):
    assert run(tmp_path, "ext4") == ""
