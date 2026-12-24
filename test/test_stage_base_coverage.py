"""Every tool and hook that sunshine-base ships must find what it sources: the libraries under usr/lib/sunshine and the tools hooks call are staged too."""
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[1]
STAGE = (ROOT / "tools/stage-base.sh").read_text()
OVERLAY = ROOT / "overlay/system"
LIBS = OVERLAY / "usr/local/lib/sunshine"
LISTED = set(re.search(r"for s in (.*?); do", STAGE, re.S).group(1).replace("\\\n", " ").split())


def staged_tools():
    return [OVERLAY / f"usr/local/bin/sunshine-{s}" for s in sorted(LISTED) if (OVERLAY / f"usr/local/bin/sunshine-{s}").is_file()]


def test_libraries_used_by_staged_tools_and_libraries_are_staged():
    files = staged_tools() + [p for p in LIBS.iterdir() if p.is_file() and STAGE.count(p.name)]
    wanted = {p.name for p in LIBS.iterdir() if p.is_file()}
    missing = set()
    for f in files:
        text = f.read_text(errors="replace")
        for name in wanted:
            if re.search(r"lib/sunshine/" + re.escape(name) + r"\b", text) or (f.parent == LIBS and name != f.name and re.search(r"(?<![\w.-])" + re.escape(name) + r"(?![\w-])", text)):
                if STAGE.count(name) == 0:
                    missing.add((f.name, name))
    assert not missing, f"sourced but never staged into sunshine-base: {sorted(missing)}"


def test_every_hook_runs_a_staged_tool():
    gaps = []
    for hook in (OVERLAY / "usr/share/libalpm/hooks").glob("*.hook"):
        for tool in re.findall(r"/usr/(?:local/)?bin/sunshine-([\w-]+)", hook.read_text()):
            if tool not in LISTED and not (ROOT / f"pkgs/sunshine-update/sunshine-{tool}").exists() and tool not in STAGE:
                gaps.append((hook.name, tool))
    assert not gaps, f"hooks call tools that sunshine-base does not ship: {gaps}"
