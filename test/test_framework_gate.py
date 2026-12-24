"""Pre-publish gate of the Sunshine Care Framework (QA). Companion of test_shipped_commands.py, test_stage_base_libs.py, test_stage_base_coverage.py.
Static, no root, a few seconds. The fault-injection scenarios live in test/fault/ (run-all.sh).
Ratchets: a known gap is listed in test/framework-gate-baseline.txt; a NEW gap fails, and a listed gap that was fixed fails too until the line is removed.
Tests marked strict xfail describe spec items (docs/FRAMEWORK-SPEC.md) that are not built yet: they turn into failures the day the item lands, so the gate starts guarding it."""
import pathlib
import re
import shutil
import subprocess

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
OV = ROOT / "overlay/system/usr/local"
STAGE = (ROOT / "tools/stage-base.sh").read_text()
LISTED = set(re.search(r"for s in (.*?); do", STAGE, re.S).group(1).replace("\\\n", " ").split())
BASELINE = {l.split("#")[0].strip() for l in (ROOT / "test/framework-gate-baseline.txt").read_text().splitlines()} - {""}


def tools():
    """the shell/python tools that sunshine-base stages into /usr/bin, plus the tools of the other framework packages"""
    out = [OV / f"bin/sunshine-{s}" for s in sorted(LISTED) if (OV / f"bin/sunshine-{s}").is_file()]
    out += [ROOT / "pkgs/sunshine-health/bin/sunshine-health", ROOT / "pkgs/sunshine-update/sunshine-update", ROOT / "pkgs/sunshine-boot-rebuild/sunshine-boot-rebuild"]
    return [p for p in out if p.is_file()]


def ratchet(kind, found):
    mine = {x for x in BASELINE if x.startswith(kind + ":")}
    found = {f"{kind}:{x}" for x in found}
    new, fixed = sorted(found - mine), sorted(mine - found)
    assert not new, f"new {kind} gap(s) (fix them, do not add to the baseline): {new}"
    assert not fixed, f"fixed {kind} gap(s): remove these lines from test/framework-gate-baseline.txt: {fixed}"


def test_every_tool_has_help():
    """a tool without --help is run blind by anyone who types it (the old sunshine-update core-dumped without a tty); the dynamic check is test/fault/scn/13"""
    lacking = {t.name for t in tools() if t.name != "sunshine-health" and not re.search(r"--help|\s-h\)|-h\||\b-h\b.*\)", t.read_text(errors="replace"))}
    ratchet("nohelp", lacking)


def test_sourced_files_are_shipped():
    """a tool may source only files that exist in the tree and are staged; any path form (relative to $0, absolute /usr/lib, /usr/local/lib, /usr/share)"""
    gaps = set()
    for t in tools():
        for m in re.finditer(r'^\s*(?:\.|source)\s+"?(?:\$\(dirname "?\$0"?\)/\.\./|/usr(?:/local)?/)((?:lib|share)/[\w./-]+?)"?\s*(?:#|;|\|\||&&|$)', t.read_text(errors="replace"), re.M):
            rel = m.group(1)
            name = rel.split("/")[-1]
            if not ((OV / rel).exists() or (ROOT / "overlay/system/usr" / rel).exists() or name in STAGE):
                gaps.add(f"{t.name}->{rel}")
    ratchet("source", gaps)


def test_no_tool_installed_to_usr_local_bin_by_a_package():
    """/usr/local/bin/sunshine-update shadowed the package one: packages install to /usr/bin only"""
    bad = [p.parent.name for p in (ROOT / "pkgs").glob("*/PKGBUILD") if re.search(r"usr/local/bin/sunshine-", p.read_text(errors="ignore"))]
    assert not bad, f"packages that install into /usr/local/bin: {bad}"
    assert "usr/local/bin" not in re.sub(r"#.*", "", "\n".join(l for l in STAGE.splitlines() if "install -m" in l and "$B/usr/local" in l))


def test_staged_shell_tools_pass_shellcheck_errors():
    if not shutil.which("shellcheck"):
        pytest.skip("shellcheck is not installed")
    bad = set()
    for t in tools():
        if not re.match(r"#!.*(ba)?sh", t.read_text(errors="replace").split("\n", 1)[0]):
            continue
        r = subprocess.run(["shellcheck", "-S", "error", "-s", "bash", "-e", "SC1090,SC1091", str(t)], capture_output=True, text=True)
        if r.returncode:
            bad.add(t.name)
    ratchet("shellcheck", bad)


def test_pacman_hooks_exec_only_shipped_things():
    gaps = []
    for h in (OV.parent / "share/libalpm/hooks").glob("*.hook"):
        for ex in re.findall(r"^Exec\s*=\s*(\S+)", h.read_text(), re.M):
            if ex.startswith("/usr/bin/sunshine-") and ex.split("/")[-1].replace("sunshine-", "") not in LISTED and not (ROOT / "pkgs" / ex.split("/")[-1]).exists():
                gaps.append((h.name, ex))
    assert not gaps, gaps


# ---- spec items not built yet (strict xfail: they must fail now and start guarding when the item lands)
@pytest.mark.xfail(strict=True, reason="spec 5.1: tools/make-manifest.sh and a manifest per Sunshine package (AUTOMATION)")
def test_every_sunshine_package_ships_an_integrity_manifest():
    assert (ROOT / "tools/make-manifest.sh").is_file()
    missing = [p.parent.name for p in (ROOT / "pkgs").glob("sunshine-*/PKGBUILD") if "integrity" not in p.read_text(errors="ignore")]
    assert not missing, missing


@pytest.mark.xfail(strict=True, reason="spec 5.4: bootstrap.sh under 150 lines (AUTOMATION)")
def test_bootstrap_exists_and_is_small():
    b = next(ROOT.glob("pkgs/*/lib/bootstrap.sh"), None) or next(ROOT.glob("overlay/system/usr/**/bootstrap.sh"), None)
    assert b and len(b.read_text().splitlines()) <= 150
    assert subprocess.run(["shellcheck", "-s", "sh", str(b)]).returncode == 0


@pytest.mark.xfail(strict=True, reason="spec 10: every hook runs through hook-run and exits 0 on failure (AUTOMATION)")
def test_hooks_run_through_hook_run():
    hooks = list((OV.parent / "share/libalpm/hooks").glob("*.hook"))
    assert hooks and all("hook-run" in h.read_text() for h in hooks if "readonly" not in h.name or True)
