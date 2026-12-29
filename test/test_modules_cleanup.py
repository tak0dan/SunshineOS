"""The cleanup service archives only unowned, non-running kernel module trees."""
import os
import pathlib
import subprocess

ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "pkgs/sunshine-base/modules-cleanup/sunshine-modules-cleanup"


def run_cleanup(root: pathlib.Path, running: str, *, rsync: str | None = None):
    bindir = root.parent / "bin"
    bindir.mkdir(exist_ok=True)
    pacman = bindir / "pacman"
    pacman.write_text('#!/bin/bash\n[[ "$1" == -Qqo && "$2" == */6.1-owned/vmlinuz ]]\n')
    pacman.chmod(0o755)
    copy = bindir / "rsync"
    copy.write_text(rsync or '#!/bin/bash\nargs=("$@"); n=${#args[@]}; cp -a "${args[n-2]}" "${args[n-1]}"\n')
    copy.chmod(0o755)
    env = dict(os.environ, PATH=f"{bindir}:{os.environ['PATH']}", SUNSHINE_MODULES_ROOT=str(root))
    return subprocess.run([str(SCRIPT), "--running-kernel", running], text=True, capture_output=True, env=env, timeout=10)


def test_archives_only_unowned_nonrunning_module_tree(tmp_path):
    root = tmp_path / "modules"
    for version in ("6.1-owned", "6.2-running", "6.3-stale"):
        (root / version).mkdir(parents=True)
        (root / version / "pkgbase").write_text("linux")
        (root / version / "modules.order").write_text(version)

    result = run_cleanup(root, "6.2-running")

    assert result.returncode == 0, result.stderr
    assert (root / "6.1-owned/modules.order").is_file()
    assert (root / "6.2-running/modules.order").is_file()
    assert not (root / "6.3-stale").exists()
    assert (root / ".old/6.3-stale/modules.order").read_text() == "6.3-stale"


def test_archive_failure_keeps_original_tree(tmp_path):
    root = tmp_path / "modules"
    stale = root / "6.3-stale"
    stale.mkdir(parents=True)
    (stale / "pkgbase").write_text("linux")
    result = run_cleanup(root, "6.2-running", rsync="#!/bin/bash\nexit 23\n")

    assert result.returncode == 23
    assert (stale / "pkgbase").is_file()
