"""Adversarial, offline checks for Midra's shell entry points."""
import pathlib
import sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import subprocess

import pytest

from test_midra import AR, LIB, chroot_env, lib, run_ch, run_install


def test_rollback_rejects_snapshot_traversal(tmp_path):
    script = AR / "usr/local/bin/sunshine-midra-rollback"
    r = subprocess.run(["bash", str(script), str(tmp_path), "midra-pre-../../etc"], capture_output=True, text=True)
    assert r.returncode != 0
    assert "not a Midra snapshot id" in r.stderr


def test_rollback_rejects_empty_and_unset_arguments(tmp_path):
    script = AR / "usr/local/bin/sunshine-midra-rollback"
    for args in ([], [str(tmp_path)], [str(tmp_path), ""]):
        r = subprocess.run(["bash", str(script), *args], capture_output=True, text=True)
        assert r.returncode != 0


def test_user_hash_shell_metacharacters_stay_data(tmp_path):
    h = tmp_path / "hash"
    marker = tmp_path / "injected"
    h.write_text("$6$salt;touch " + str(marker) + "\n")
    env = chroot_env(tmp_path, {
        "getent": "exit 0", "id": "exit 1",
        "useradd": "exit 0", "usermod": f'printf "%s\\n" "$@" > {tmp_path}/args',
        "passwd": "exit 0", "groupadd": "exit 0",
    })
    env.update(MIDRA_USER="alice", MIDRA_HASHFILE=str(h))
    r = run_ch(env, "user")
    assert not marker.exists()
    if r.returncode == 0:
        assert ";touch" in (tmp_path / "args").read_text()


def test_stage3_empty_hashless_inputs_are_refused(tmp_path):
    share = tmp_path / "share"; share.mkdir()
    assert lib(share, "", f"midra_get_stage3 {tmp_path}/work", {}).returncode != 0
