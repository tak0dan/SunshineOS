#!/usr/bin/env python3
"""sunshine-repo check / order / ensure with a scratch pacman.conf and fake pacman, pacman-key and id (nothing of the real system is touched)."""
import os, pathlib, shutil, stat, subprocess, tempfile, unittest

SRC = pathlib.Path(__file__).resolve().parent.parent
TOOL = SRC / "profile/airootfs/usr/local/bin/sunshine-repo"
ORDER = SRC / "overlay/system/usr/local/lib/sunshine/repo_order.py"
URL = "https://example.invalid/repo"
ARCH = "[core]\nInclude = m\n\n[extra]\nInclude = m\n\n[multilib]\nInclude = m\n\n"
SUN = f"[sunshine]\nSigLevel = PackageRequired DatabaseOptional\nServer = {URL}\n\n"
CHA = "[chaotic-aur]\nInclude = /etc/pacman.d/chaotic-mirrorlist\n\n"
GAR = "[garuda]\nInclude = /etc/pacman.d/chaotic-mirrorlist\n\n"


class Tool(unittest.TestCase):
    def setUp(self):
        self.t = pathlib.Path(tempfile.mkdtemp()); self.addCleanup(shutil.rmtree, self.t)
        (self.t / "bin").mkdir()
        for n, body in {"id": "echo 0", "pacman": "exit 0", "pacman-key": "exit 0"}.items():
            p = self.t / "bin" / n; p.write_text("#!/bin/sh\n" + body + "\n"); p.chmod(0o755)
        (self.t / "channels.conf").write_text(f"SUNSHINE_REPO_URL={URL}\n")
        (self.t / "hook").write_text("#!/bin/sh\nexit 0\n"); (self.t / "hook").chmod(0o755)
        self.conf = self.t / "pacman.conf"
        self.env = dict(os.environ, PATH=f"{self.t}/bin:{os.environ['PATH']}", SUNSHINE_PACMAN_CONF=str(self.conf), SUNSHINE_CHANNELS=str(self.t / "channels.conf"),
                        SUNSHINE_REPO_ORDER=str(ORDER), SUNSHINE_KEY_HOOK=str(self.t / "hook"), SUNSHINE_KEYS_CHECKED="1")

    def run_tool(self, *a):
        return subprocess.run(["bash", str(TOOL), *a], capture_output=True, text=True, env=self.env)

    def repos(self):
        return [l.strip("[]\n") for l in self.conf.read_text().splitlines() if l.startswith("[") and l != "[options]"]

    def test_check_is_false_when_the_order_is_wrong_and_ensure_fixes_it_and_says_so(self):
        self.conf.write_text("[options]\nArchitecture = auto\n\n" + SUN + GAR + CHA + ARCH)
        self.assertEqual(self.run_tool("check", "--quiet").returncode, 1)
        r = self.run_tool("order", "check"); self.assertEqual(r.returncode, 1)
        r = self.run_tool("ensure")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("reordered", r.stdout)
        self.assertEqual(self.repos(), ["core", "extra", "multilib", "chaotic-aur", "sunshine", "garuda"])
        self.assertEqual(self.run_tool("check", "--quiet").returncode, 0)

    def test_ensure_adds_a_missing_sunshine_and_chaotic_in_their_place_and_keeps_others_after(self):
        self.conf.write_text("[options]\n\n" + ARCH + "[mine]\nServer = file:///x\n")
        (self.t / "bin" / "pacman").write_text("#!/bin/sh\nexit 0\n")
        r = self.run_tool("ensure"); self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.repos(), ["core", "extra", "multilib", "chaotic-aur", "sunshine", "mine"])
        self.assertEqual(self.run_tool("ensure", "--quiet").returncode, 0)          # second run: nothing changes
        before = self.conf.read_text(); self.run_tool("ensure", "--quiet"); self.assertEqual(self.conf.read_text(), before)

    def test_missing_multilib_is_enabled_in_place(self):
        self.conf.write_text("[options]\n\n[core]\nInclude = m\n\n[extra]\nInclude = m\n\n" + CHA + SUN)
        self.run_tool("ensure", "--quiet")
        self.assertEqual(self.repos(), ["core", "extra", "multilib", "chaotic-aur", "sunshine"])

    def test_an_enabled_testing_section_after_sunshine_is_in_order_and_survives_ensure(self):
        self.conf.write_text("[options]\n\n" + ARCH + CHA + SUN + "[sunshine-testing]\nServer = https://example.invalid/repo-testing\n\n")
        self.assertEqual(self.run_tool("check", "--quiet").returncode, 0)
        self.assertEqual(self.run_tool("ensure", "--quiet").returncode, 0)
        self.assertEqual(self.repos(), ["core", "extra", "multilib", "chaotic-aur", "sunshine", "sunshine-testing"])
        self.conf.write_text("[options]\n\n" + ARCH + CHA + "[sunshine-testing]\nServer = x\n\n" + SUN)       # testing above sunshine: the order fixer puts it back below
        self.run_tool("ensure", "--quiet")
        self.assertEqual(self.repos(), ["core", "extra", "multilib", "chaotic-aur", "sunshine", "sunshine-testing"])

    def test_testing_words_go_to_sunshine_repos_and_nothing_else_does(self):
        fake = self.t / "bin" / "sunshine-repos"
        fake.write_text('#!/bin/sh\necho "repos $*"\n'); fake.chmod(0o755)
        r = self.run_tool("testing", "enable", "--dry-run")
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "repos testing enable --dry-run"), r.stderr)
        self.assertEqual(self.run_tool("testing", "status").stdout.strip(), "repos testing status")
        self.assertEqual(self.run_tool("testing", "bogus").returncode, 2)
        self.assertEqual(self.run_tool("testing").returncode, 2)


if __name__ == "__main__":
    unittest.main()
