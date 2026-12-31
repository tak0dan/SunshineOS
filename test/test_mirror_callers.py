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
        self.assertEqual(script.count("refresh_mirrors --now"), 2)   # the retry after a failed download, in the self-update and in the main upgrade (the other former caller was dropped)

    def test_fix_pacman_uses_the_tool(self):
        text = (BIN / "sunshine-fix-pacman").read_text()
        self.assertIn("sunshine-mirrors refresh all --now", text)
        self.assertNotIn("mirrorlist.sunshine-backup", text)

    def test_every_call_names_the_list_first_so_the_released_tool_ignores_newer_flags(self):
        """sunshine-mirrors 0.1.0 reads only 'refresh KIND' and ignores what follows: flags must come after the kind."""
        files = [p for d in ("overlay/system/usr/local/bin", "profile/airootfs/usr/local/bin", "pkgs/sunshine-health/lib")
                 for p in (ROOT / d).rglob("*") if p.is_file() and p.suffix != ".pyc"]
        calls = [m for p in files for m in re.findall(r"sunshine-mirrors[\"', ]+refresh[^\n]*", p.read_text(errors="replace"))]
        self.assertTrue(calls)
        for c in calls:
            self.assertRegex(c, r"refresh[\"', ]+(all|arch|chaotic)\b", c)


class FixPacmanMirrors(unittest.TestCase):
    """Without sunshine-mirrors, a list of dead servers (or none) still gets a working one."""
    def run_section(self, listtext, reachable):
        text = (BIN / "sunshine-fix-pacman").read_text()
        sec = re.search(r"^sec \"\$\(t repair_mirrors.*?(?=^sec \"Sunshine repository\")", text, re.M | re.S).group(0)
        with tempfile.TemporaryDirectory() as d:
            ml = Path(d, "mirrorlist")
            ml.write_text(listtext)
            for name in ("sudo", "pkexec", "su", "rate-mirrors", "pacman-key"):
                Path(d, name).write_text("#!/bin/sh\nexit 97\n")
                Path(d, name).chmod(0o755)
            Path(d, "curl").write_text("#!/bin/sh\nfor u; do :; done\ncase $u in *%s*) exit 0;; esac\nexit 22\n" % reachable)
            Path(d, "curl").chmod(0o755)
            code = ('sec() { :; }; t() { printf %s "${2:-$1}"; }; loc() { printf %s "$*"; }; bad() { echo "BAD $*"; }; fail() { echo "FAIL $*"; }\n'
                    + sec.replace("/etc/pacman.d/mirrorlist", str(ml)))
            subprocess.run(["setpriv", "--no-new-privs", "/bin/bash", "-c", code], capture_output=True, text=True,
                           env={"PATH": f"{d}:/usr/bin:/bin"})
            return ml.read_text()

    def test_a_list_without_a_final_newline_gets_the_fallback_on_its_own_line(self):
        out = self.run_section("#Server = https://x.example/$repo", "geo.mirror")
        self.assertTrue(out.startswith("Server = https://geo.mirror.pkgbuild.com/"))
        self.assertIn("#Server = https://x.example/$repo", out.splitlines())

    def test_a_list_of_dead_servers_gets_the_fallback_first(self):
        out = self.run_section("Server = https://dead.example/$repo/os/$arch\n", "geo.mirror")
        self.assertTrue(out.startswith("Server = https://geo.mirror.pkgbuild.com/"), out)
        self.assertIn("dead.example", out)

    def test_a_working_list_is_left_alone(self):
        text = "Server = https://ok.example/$repo/os/$arch\n"
        self.assertEqual(self.run_section(text, "ok.example"), text)


if __name__ == "__main__":
    unittest.main()
