"""Every Sunshine script ranks mirrors through sunshine-mirrors, and a failed refresh never stops an update."""
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BIN = ROOT / "overlay/system/usr/local/bin"


class Callers(unittest.TestCase):
    def test_no_script_ranks_or_installs_a_mirror_list_itself(self):
        files = [p for d in ("overlay/system/usr/local/bin", "profile/airootfs/usr/local/bin", "pkgs/sunshine-health/lib")
                 for p in (ROOT / d).rglob("*") if p.is_file() and p.suffix != ".pyc"]
        ranking = re.compile(r"(rate-mirrors|reflector)[\"', ]+--")
        self.assertEqual([p.name for p in files if ranking.search(p.read_text(errors="replace"))], [])

    def refresh(self, script, tool_exit):
        with tempfile.TemporaryDirectory() as d:
            for name in ("rate-mirrors", "reflector", "sudo", "pkexec"):   # never the host's: ranking takes minutes
                Path(d, name).write_text("#!/bin/sh\nexit 1\n")
                Path(d, name).chmod(0o755)
            tool = Path(d, "sunshine-mirrors")
            if tool_exit is not None:
                tool.write_text(f'#!/bin/sh\necho "$@" >> {d}/args\necho TOOL SAYS\nexit {tool_exit}\n')
                tool.chmod(0o755)
            code = ('bad() { echo "BAD $*"; }; ok() { echo "+ $*"; }; loc() { printf %s "$*"; }\n'
                    'sun_wait() { local o=$2; shift 2; "$@" >"$o" 2>&1; }\n' + script)
            path = d if tool_exit is None else f"{d}:/usr/bin:/bin"
            r = subprocess.run(["/bin/bash", "-c", code + "\nrefresh_mirrors; echo rc=$?"],
                               capture_output=True, text=True, env={"PATH": path})
            args = Path(d, "args")
            return r.stdout, args.read_text() if args.exists() else ""

    def function(self):
        text = (BIN / "sunshine-update-run").read_text()
        return re.search(r"^refresh_mirrors\(\) \{.*?^\}$", text, re.M | re.S).group(0)

    def test_update_refreshes_through_the_tool(self):
        out, args = self.refresh(self.function(), 0)
        self.assertEqual(args, "refresh all\n")
        self.assertIn("TOOL SAYS", out)
        self.assertNotIn("BAD", out)

    def test_a_failed_refresh_warns_and_goes_on(self):
        out, _ = self.refresh(self.function(), 1)
        self.assertIn("BAD", out)
        self.assertIn("rc=0", out)

    def test_the_retry_after_a_failed_download_ranks_again(self):
        _, args = self.refresh(self.function() + "\nrefresh_mirrors --now", 0)
        self.assertEqual(args.splitlines()[0], "refresh all --now")
        script = (BIN / "sunshine-update-run").read_text()
        self.assertEqual(script.count("refresh_mirrors --now"), 2)

    def test_fix_pacman_uses_the_tool(self):
        text = (BIN / "sunshine-fix-pacman").read_text()
        self.assertIn("sunshine-mirrors refresh all --now", text)
        self.assertNotIn("mirrorlist.sunshine-backup", text)


if __name__ == "__main__":
    unittest.main()
