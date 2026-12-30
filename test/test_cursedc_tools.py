"""CursedC rewrites of Temple tool cores: host build equals the golden output, packages match the sources, CLIs work, the translated
HolyC is current (needs the c2holyc binary: CURSEDC_BIN or PATH), the guest run is opt-in (CURSEDC_GUEST=1). See docs/CURSEDC-TOOLS.md."""
import os
import pathlib
import re
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / "temple" / "cursedc"
TOOLS = ["cmd", "undocheck", "updiff"]
pytestmark = pytest.mark.skipif(not __import__("shutil").which("gcc"), reason="gcc missing")


def build(tmp_path, tool, main):
    exe = tmp_path / tool
    subprocess.run(["gcc", "-Wall", "-Wextra", "-Werror", "-I", str(SRC / tool), "-o", str(exe), str(SRC / tool / main)], check=True)
    return exe


@pytest.mark.parametrize("tool", TOOLS)
def test_host_build_matches_golden(tmp_path, tool):
    src = tmp_path / "t.c"
    src.write_text((SRC / tool / f"{tool}.c").read_text() + (SRC / tool / f"{tool}_test.c").read_text())
    exe = tmp_path / "t"
    subprocess.run(["gcc", "-Wall", "-Wextra", "-include", "string.h", "-include", "stdio.h", "-o", str(exe), str(src)], check=True)
    assert subprocess.run([exe], capture_output=True, text=True, check=True).stdout == (SRC / tool / f"{tool}.out").read_text()


@pytest.mark.parametrize("tool", TOOLS)
def test_package_copies_identical(tool):
    pkg = ROOT / "pkgs" / f"sunshine-temple-{tool}-cursedc"
    for f in (f"{tool}.c", f"{tool}_cli.c", f"{tool}.HC"):
        assert (pkg / f).read_bytes() == (SRC / tool / f).read_bytes(), f
    text = (pkg / "PKGBUILD").read_text()
    assert "license=('GPL-3.0-or-later')" in text and f"pkgname=sunshine-temple-{tool}-cursedc" in text
    sums = re.search(r"sha256sums=\(([^)]*)\)", text).group(1).split()
    assert "SKIP" not in sums
    import hashlib
    for f, s in zip((f"{tool}.c", f"{tool}_cli.c", f"{tool}.HC"), sums):
        assert hashlib.sha256((pkg / f).read_bytes()).hexdigest() == s.strip("'"), f


def test_opt_in_not_in_base_or_iso_lists():
    for p in list((ROOT / "pkgs" / "sunshine-base").glob("*")) + list(ROOT.glob("profile/packages*")) + list(ROOT.glob("*.txt")):
        if p.is_file():
            assert "cursedc" not in p.read_text(errors="ignore"), p


def test_cursedc_package():
    """pkgs/cursedc: the C translators, opt-in; nothing in it or in the tool packages needs Python, pycparser or the translators at run time"""
    text = (ROOT / "pkgs" / "cursedc" / "PKGBUILD").read_text()
    assert "pkgname=cursedc" in text and "'GPL-3.0-or-later'" in text and "makedepends=('gcc' 'make')" in text
    sums = re.search(r"sha256sums=\(([^)]*)\)", text).group(1)
    assert "SKIP" not in sums and re.fullmatch(r"'[0-9a-f]{64}'", sums.strip())
    assert not re.search(r"python|pycparser", text.replace("no Python", ""), re.I)
    for tool in TOOLS:
        pkg = (ROOT / "pkgs" / f"sunshine-temple-{tool}-cursedc" / "PKGBUILD").read_text()
        assert not re.search(r"^depends=.*(cursedc|python)", pkg, re.M), tool


def test_cmd_cli(tmp_path):
    exe = build(tmp_path, "cmd", "cmd_cli.c")
    run = lambda *a: subprocess.run([exe, *a], capture_output=True, text=True).stdout  # noqa: E731
    assert run("backup", "restore", "12") == "4 12\n" and run("update", "run") == "6 0\n" and run() == "0 0\n"


@pytest.mark.parametrize("cc", ["gcc", "clang"])
def test_cmd_arg_memory_safe(tmp_path, cc):
    """sun_cmd_arg never reads past a short command ("doctor", "restore") and a long digit string saturates instead of overflowing; ASan+UBSan"""
    if not __import__("shutil").which(cc):
        pytest.skip(cc + " missing")
    exe = tmp_path / "cli"
    subprocess.run([cc, "-g", "-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-I", str(SRC / "cmd"), "-o", str(exe), str(SRC / "cmd" / "cmd_cli.c")], check=True)

    def run(*a):
        r = subprocess.run([exe, *a], capture_output=True, text=True)
        assert r.returncode == 0 and not r.stderr, r.stderr
        return r.stdout
    assert run("doctor") == "1 0\n" and run("restore") == "0 0\n" and run("restore", "12") == "0 0\n"
    assert run("backup", "restore", "12") == "4 12\n" and run("backup", "restore", "-7") == "4 -7\n"
    assert run("backup", "restore", "9" * 30) == "4 2147483647\n" and run("backup", "restore", "-" + "9" * 30) == "4 -2147483647\n"
    assert run("backup", "restore", "2147483647") == "4 2147483647\n" and run("backup", "restore", "2147483648") == "4 2147483647\n"


def test_undocheck_cli(tmp_path):
    exe = build(tmp_path, "undocheck", "undocheck_cli.c")
    f = tmp_path / "Undo.HC"
    f.write_text('TempleRestore("C:/a");\nx\nTempleRestore("C:/b");\n')
    assert subprocess.run([exe, f], capture_output=True, text=True).stdout == "C:/a\nC:/b\n"
    assert subprocess.run([exe, tmp_path / "none"], capture_output=True).returncode == 2


def test_updiff_cli(tmp_path):
    exe = build(tmp_path, "updiff", "updiff_cli.c")
    cd, tgt = tmp_path / "cd", tmp_path / "tgt"
    for d in (cd / "Payload/Sun", tgt / "Sun"):
        d.mkdir(parents=True)
    (cd / "Files.TXT").write_text("/Sun/same\n/Sun/changed\n/Sun/new\n")
    for n, a, b in (("same", "1", "1"), ("changed", "abc", "abd"), ("new", "n", None)):
        (cd / "Payload/Sun" / n).write_text(a)
        if b is not None:
            (tgt / "Sun" / n).write_text(b)
    r = subprocess.run([exe, cd / "Files.TXT", cd, tgt], capture_output=True, text=True)
    assert r.stdout == "changed /Sun/changed\nnew /Sun/new\n" and r.returncode == 1


def c2holyc():
    import shutil
    for d in (os.environ.get("CURSEDC_BIN"), os.path.join(os.environ.get("CURSEDC_SRC", ""), "build")):
        if d and os.access(os.path.join(d, "c2holyc"), os.X_OK):
            return os.path.join(d, "c2holyc")
    return shutil.which("c2holyc")


@pytest.mark.skipif(not c2holyc(), reason="c2holyc not found (CURSEDC_BIN, CURSEDC_SRC/build or PATH)")
@pytest.mark.parametrize("tool", TOOLS)
def test_translated_holyc_is_current(tool, tmp_path):
    """the committed .HC is exactly what the C translator makes of the C core (+ fixtures), no Python translator involved"""
    sys.path.insert(0, str(SRC))
    import run_guest  # noqa: E402
    assert run_guest.translate(tool) == (SRC / tool / f"{tool}.HC").read_text()


@pytest.mark.skipif(not c2holyc(), reason="c2holyc not found")
@pytest.mark.parametrize("tool", TOOLS)
def test_core_conformance_and_cxx(tmp_path, tool):
    """the cores are CursedC-core (docs/CURSEDC-CORE.md in the cursedc repo): checker clean, and the same source builds as C++17 with equal output"""
    src = tmp_path / "t.c"
    src.write_text((SRC / tool / f"{tool}.c").read_text() + (SRC / tool / f"{tool}_test.c").read_text())
    assert subprocess.run([c2holyc(), "--check-core", str(src)], capture_output=True, text=True).returncode == 0
    if __import__("shutil").which("g++"):
        exe = tmp_path / "t"
        subprocess.run(["g++", "-std=c++17", "-Wall", "-Wextra", "-Werror", "-include", "string.h", "-include", "stdio.h", "-x", "c++", str(src), "-o", str(exe)], check=True)
        assert subprocess.run([exe], capture_output=True, text=True, check=True).stdout == (SRC / tool / f"{tool}.out").read_text()


@pytest.mark.skipif(os.environ.get("CURSEDC_GUEST") != "1", reason="guest run is opt-in (QEMU, vm.lock)")
def test_guest_run():
    assert subprocess.run(["nice", "-n19", sys.executable, str(SRC / "run_guest.py")], env=os.environ).returncode == 0
