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
COMMON = 'sc_need common.sh'   # (the bootstrap stub: a bootstrap.sh line, then this one)  # tools that source the shared start (common.sh) instead of carrying their own stand-ins
COMMON_LOADER = f'SUN_UI=/nonexistent/ui.sh . "{ROOT / "overlay/system/usr/local/lib/sunshine/common.sh"}"'


# What is still missing today; remove an entry together with the fix.
KNOWN = {}


def tools():
    for name in subprocess.check_output(["git", "-C", str(ROOT), "ls-files", "overlay", "profile/airootfs", "pkgs"], text=True).split():
        path = ROOT / name
        if path.is_symlink() or not path.is_file():
            continue
        text = path.read_bytes()
        if text.startswith(b"#!") and b"sh" in text.split(b"\n", 1)[0] and COMMON.encode() in text:
            lines = text.decode().splitlines()
            common = [line for line in lines if line.startswith(". ") and 'lib/sunshine/bootstrap.sh"' in line or line.startswith(COMMON)]
            if common:
                body = "\n".join(line for line in lines if line not in common and not line.lstrip().startswith("#"))
                yield name, COMMON_LOADER, body
        elif text.startswith(b"#!") and b"sh" in text.split(b"\n", 1)[0] and LIB.encode() in text:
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

    def test_ui_can_load_in_nounset_recovery_shell_without_home(self):
        script = f"set -u; . {ROOT / 'overlay/system/usr/local/lib/sunshine/ui.sh'}; declare -F sun_run >/dev/null"
        result = subprocess.run(["bash", "-c", script], env={"PATH": "/usr/bin:/bin"}, capture_output=True, text=True)
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, "", ""))

    def test_every_used_function_has_a_stand_in(self):
        found = {name: gone for name, loader, body in tools() if (gone := missing(loader, body))}
        self.assertEqual(found, KNOWN)

    def test_the_updater_gets_past_its_network_check_without_the_library(self):
        loader = next(l for name, l, _ in tools() if name.endswith("/sunshine-update-run"))
        script = ("set -uo pipefail\ncurl() { return 0; }\n" + loader.replace(LIB, "/nonexistent/ui.sh")
                  + '\nsun_online || exit 1\necho "$SUN_NIGHT:$SUN_NET_METHOD:$(sun_conf visuals_on_update off)"')
        r = subprocess.run(["bash", "-c", script], capture_output=True, text=True, env={"PATH": "/usr/bin:/bin"}, timeout=20)
        self.assertEqual((r.returncode, r.stdout, r.stderr), (0, "0::off\n", ""))

    def test_the_scan_sees_the_tools(self):
        names = [name for name, _, _ in tools()]
        self.assertIn("overlay/system/usr/local/bin/sunshine-rescue", names)
        self.assertGreater(len(names), 20)


if __name__ == "__main__":
    unittest.main()
