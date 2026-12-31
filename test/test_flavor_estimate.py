import importlib.util
from importlib.machinery import SourceFileLoader
from pathlib import Path
from types import SimpleNamespace
from unittest import mock


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "bin/sunshine-flavor"
if not SCRIPT.is_file():
    SCRIPT = ROOT / "pkgs/sunshine-starmap/bin/sunshine-flavor"
LOADER = SourceFileLoader("sunshine_flavor_estimate", str(SCRIPT))
SPEC = importlib.util.spec_from_loader(LOADER.name, LOADER)
FLAVOR = importlib.util.module_from_spec(SPEC)
LOADER.exec_module(FLAVOR)


def test_estimate_counts_selected_package_even_when_live_pacman_would_mark_needed():
    calls = []

    def run(command, **kwargs):
        calls.append(command)
        if command[1:3] == ["-Sy", "--noconfirm"]:
            return SimpleNamespace(returncode=0)
        if command[1] == "-Sp":
            assert "--needed" not in command
            return SimpleNamespace(returncode=0, stdout="base-devel 100\n")
        if command[1:2] == ["-Si"]:
            assert command[2:] == ["base-devel"]
            return SimpleNamespace(returncode=0, stdout="Name : base-devel\nInstalled Size : 200 B\n")
        raise AssertionError(f"unexpected pacman command: {command}")

    with mock.patch.object(FLAVOR, "DIR", "/unused"), mock.patch.object(
        FLAVOR, "flavors", return_value={"sol": {"id": "sol", "available": True, "packages": ["base-devel"]}}
    ), mock.patch.object(FLAVOR, "reachable", return_value=True), mock.patch.object(
        FLAVOR.subprocess, "run", side_effect=run
    ), mock.patch("builtins.print") as output:
        FLAVOR.estimate("sol", [])

    assert output.call_args.args == ("online:375",)
    assert any(command[1] == "-Sp" for command in calls)


def test_estimate_rejects_unknown_moons_before_network_or_package_queries():
    with mock.patch.object(
        FLAVOR, "flavors", return_value={"sol": {"id": "sol", "name": "Sol", "available": True, "packages": [], "moons": []}}
    ), mock.patch.object(FLAVOR, "reachable") as reachable, mock.patch.object(FLAVOR.subprocess, "run") as run:
        try:
            FLAVOR.estimate("sol", ["not-a-moon"])
        except SystemExit as exc:
            assert exc.code == 2
        else:
            raise AssertionError("unknown moon unexpectedly passed estimate validation")
    reachable.assert_not_called()
    run.assert_not_called()


def test_estimate_fails_closed_when_package_size_is_missing():
    def run(command, **kwargs):
        if command[1:3] == ["-Sy", "--noconfirm"]:
            return SimpleNamespace(returncode=0)
        if command[1] == "-Sp":
            return SimpleNamespace(returncode=0, stdout="base-devel 100\n")
        if command[1:2] == ["-Si"]:
            return SimpleNamespace(returncode=0, stdout="Name : base-devel\n")
        raise AssertionError(command)

    with mock.patch.object(
        FLAVOR, "flavors", return_value={"sol": {"id": "sol", "available": True, "packages": ["base-devel"]}}
    ), mock.patch.object(FLAVOR, "reachable", return_value=True), mock.patch.object(
        FLAVOR.subprocess, "run", side_effect=run
    ):
        try:
            FLAVOR.estimate("sol", [])
        except SystemExit as exc:
            assert "size unavailable" in str(exc)
        else:
            raise AssertionError("unknown package size unexpectedly passed preflight")


def test_estimate_uses_one_metadata_query_for_many_selected_packages():
    calls = []

    def run(command, **kwargs):
        calls.append(command)
        if command[1:3] == ["-Sy", "--noconfirm"]:
            return SimpleNamespace(returncode=0)
        if command[1] == "-Sp":
            return SimpleNamespace(returncode=0, stdout="alpha 100\nbeta 300\n")
        if command[1] == "-Si":
            assert command[2:] == ["alpha", "beta"]
            return SimpleNamespace(returncode=0, stdout=(
                "Name : alpha\nInstalled Size : 200 B\n\n"
                "Name : beta\nInstalled Size : 600 B\n"
            ))
        raise AssertionError(f"unexpected pacman command: {command}")

    with mock.patch.object(
        FLAVOR, "flavors", return_value={"sol": {"id": "sol", "available": True, "packages": ["alpha", "beta"]}}
    ), mock.patch.object(FLAVOR, "reachable", return_value=True), mock.patch.object(
        FLAVOR.subprocess, "run", side_effect=run
    ), mock.patch("builtins.print") as output:
        FLAVOR.estimate("sol", [])

    assert output.call_args.args == ("online:1500",)
    assert sum(command[1] == "-Si" for command in calls) == 1


def _sync_run(results, calls):
    def run(command, **kwargs):
        calls.append(command)
        if command[0] == "pacman":
            code, err = results.pop(0)
            return SimpleNamespace(returncode=code, stderr=err)
        return SimpleNamespace(returncode=0)
    return run


def test_sync_retries_failed_download_with_mirror_refresh():
    calls = []
    results = [(1, "error: failed retrieving file 'sunshine.db' from github.com : Connection timed out"), (0, "")]
    with mock.patch.object(FLAVOR.subprocess, "run", side_effect=_sync_run(results, calls)), mock.patch.object(
        FLAVOR.shutil, "which", return_value="/usr/bin/sunshine-mirrors"
    ):
        FLAVOR.sync_databases()
    pacman = [c for c in calls if c[0] == "pacman"]
    assert len(pacman) == 2 and all("--disable-download-timeout" in c for c in pacman)
    assert ["sunshine-mirrors", "refresh", "all", "--now"] in calls


def test_sync_gives_up_after_three_tries_and_does_not_retry_other_errors():
    import pytest
    err = "error: failed to retrieve some files"
    calls = []
    with mock.patch.object(FLAVOR.subprocess, "run", side_effect=_sync_run([(1, err)] * 3, calls)), mock.patch.object(
        FLAVOR.shutil, "which", return_value=None
    ):
        with pytest.raises(SystemExit):
            FLAVOR.sync_databases()
    assert len(calls) == 3
    calls = []
    with mock.patch.object(FLAVOR.subprocess, "run", side_effect=_sync_run([(1, "error: unable to lock database")], calls)):
        with pytest.raises(SystemExit):
            FLAVOR.sync_databases()
    assert len(calls) == 1
