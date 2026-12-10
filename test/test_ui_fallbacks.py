#!/usr/bin/env python3
"""Shell tools load /usr/local/lib/sunshine/ui.sh and carry their own stand-ins for when it is missing (a broken system is exactly
when a repair tool runs). Every ui.sh function a tool calls must exist without the library."""
import pathlib
import re
import subprocess
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
LIB = "/usr/local/lib/sunshine/ui.sh"
UI = (ROOT / "overlay/system/usr/local/lib/sunshine/ui.sh").read_text()
FUNCTIONS = set(re.findall(r"^\s*([a-z]\w*)\s*\(\)", UI, re.M))
LOADER = re.compile(rf"^(\[ -r {LIB} \] && )?\. {LIB}")

# What is still missing today; remove an entry together with the fix.
KNOWN = {
    "overlay/system/usr/local/bin/sunshine-restore-visuals": ["bad", "cozy_done", "ok", "sec", "sun_success_anim", "sun_wait"],
    "overlay/system/usr/local/bin/sunshine-update-run": ["sun_conf", "sun_net_explain", "sun_online"],
    "profile/airootfs/usr/local/bin/sunshine-boot-repair": ["sec"],      # boot repair belongs to the self-repair work
    "profile/airootfs/usr/local/bin/sunshine-cleanup": ["sec"],
}


def tools():
    for name in subprocess.check_output(["git", "-C", str(ROOT), "ls-files", "overlay", "profile/airootfs", "pkgs"], text=True).split():
        path = ROOT / name
        if path.is_symlink() or not path.is_file():
            continue
        text = path.read_bytes()
        if text.startswith(b"#!") and b"sh" in text.split(b"\n", 1)[0] and LIB.encode() in text:
            lines = text.decode().splitlines()
            loader = [line for line in lines if LOADER.match(line)]
            if loader:
                body = "\n".join(line for line in lines if line not in loader and not line.lstrip().startswith("#"))
                yield name, loader[0], body


def calls(body, function):
    """True when `function` is used as a command somewhere in body."""
    return re.search(rf"(?:^\s*|[;&|{{(]\s*|!\s+|\b(?:if|while|then|do|else)\s+){function}(?=\s*$|\s*;|\)|\s+(?![=(\s]))", body, re.M) is not None


def missing(loader, body):
    used = sorted(f for f in FUNCTIONS if calls(body, f))
    own = set(re.findall(r"(?:^|[;{|&])\s*(\w+)\s*\(\)\s*\{", body, re.M))
    script = loader.replace(LIB, "/nonexistent/ui.sh") + '\nfor f; do declare -F "$f" >/dev/null || echo "$f"; done'
    r = subprocess.run(["bash", "-c", script, "sh", *(f for f in used if f not in own)], capture_output=True, text=True,
                       env={"PATH": "/usr/bin:/bin"}, timeout=20)
    return r.stdout.split()


class Fallbacks(unittest.TestCase):
    maxDiff = None

    def test_every_used_function_has_a_stand_in(self):
        found = {name: gone for name, loader, body in tools() if (gone := missing(loader, body))}
        self.assertEqual(found, KNOWN)

    def test_the_scan_sees_the_tools(self):
        names = [name for name, _, _ in tools()]
        self.assertIn("overlay/system/usr/local/bin/sunshine-rescue", names)
        self.assertGreater(len(names), 20)


if __name__ == "__main__":
    unittest.main()
