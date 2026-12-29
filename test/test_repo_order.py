#!/usr/bin/env python3
"""repo_order.py: core, extra, multilib, chaotic-aur, blackarch, sunshine, then the others. Table-driven, on fake pacman.conf files."""
import importlib.util, os, pathlib, shutil, stat, subprocess, sys, tempfile, unittest

SRC = pathlib.Path(__file__).resolve().parent.parent
LIB = SRC / "overlay/system/usr/local/lib/sunshine/repo_order.py"
spec = importlib.util.spec_from_file_location("repo_order", LIB)
ro = importlib.util.module_from_spec(spec); spec.loader.exec_module(ro)

OPT = "[options]\nHoldPkg = pacman\nArchitecture = auto\n\n"


def sec(name, body="Include = /etc/pacman.d/mirrorlist"):
    return f"[{name}]\n{body}\n\n"


S = sec("sunshine", "SigLevel = PackageRequired DatabaseOptional\nServer = https://example.invalid/repo")
C = sec("chaotic-aur", "Include = /etc/pacman.d/chaotic-mirrorlist")
B = sec("blackarch", "Server = https://blackarch.example/$repo/os/$arch")
G = sec("garuda", "Include = /etc/pacman.d/chaotic-mirrorlist")
OWN = sec("mine", "Server = file:///srv/mine")
ARCH = sec("core") + sec("extra") + sec("multilib")

CASES = [
    # name, input, expected repo order
    ("all in order", OPT + ARCH + C + S, ["core", "extra", "multilib", "chaotic-aur", "sunshine"]),
    ("blackarch after chaotic", OPT + ARCH + C + B + S, ["core", "extra", "multilib", "chaotic-aur", "blackarch", "sunshine"]),
    ("blackarch moves after multilib when chaotic is missing", OPT + S + B + ARCH, ["core", "extra", "multilib", "blackarch", "sunshine"]),
    ("blackarch before sunshine when chaotic is missing", OPT + ARCH + S + B, ["core", "extra", "multilib", "blackarch", "sunshine"]),
    ("sunshine before chaotic", OPT + sec("core") + sec("extra") + sec("multilib") + S + C, ["core", "extra", "multilib", "chaotic-aur", "sunshine"]),
    ("missing multilib", OPT + sec("core") + sec("extra") + S + C, ["core", "extra", "chaotic-aur", "sunshine"]),
    ("missing chaotic-aur", OPT + S + ARCH, ["core", "extra", "multilib", "sunshine"]),
    ("garuda before sunshine", OPT + ARCH + C + B + G + S, ["core", "extra", "multilib", "chaotic-aur", "blackarch", "sunshine", "garuda"]),
    ("garuda above core", OPT + G + ARCH + C + S, ["core", "extra", "multilib", "chaotic-aur", "sunshine", "garuda"]),
    ("custom repos keep their relative order", OPT + OWN + sec("zzz") + ARCH + S + sec("aaa"), ["core", "extra", "multilib", "sunshine", "mine", "zzz", "aaa"]),
    ("options only", OPT, []),
    ("include-only repos", "[options]\n\n[extra]\nInclude = a\n[core]\nInclude = a\n", ["core", "extra"]),
    ("no options section", sec("sunshine") + sec("core"), ["core", "sunshine"]),
    ("options after repos stays on top", sec("extra") + sec("core") + OPT, ["core", "extra"]),
]


class Table(unittest.TestCase):
    def test_table(self):
        for name, text, want in CASES:
            with self.subTest(name):
                new, changed = ro.reorder(text)
                self.assertEqual(ro.repo_names(new), want)
                again, changed2 = ro.reorder(new)
                self.assertFalse(changed2, "second run must change nothing")
                self.assertEqual(again, new)
                if not changed:
                    self.assertEqual(new, text)
                if "[options]" in text:
                    self.assertTrue(new.lstrip().startswith("[options]"), "options stays on top")

    def test_blocks_keep_all_their_lines_and_comments(self):
        body = "# my mirror\nSigLevel = Optional TrustAll\nServer = https://a/$repo\nServer = https://b/$repo\nUsage = Sync Search\n"
        text = OPT + "# the garuda repo\n[garuda]\n" + body + "\n" + ARCH + S
        new, _ = ro.reorder(text)
        self.assertIn("# the garuda repo\n[garuda]\n" + body, new)
        self.assertEqual(sorted(l for l in new.splitlines() if l.strip()), sorted(l for l in text.splitlines() if l.strip()))

    def test_commented_out_sections_are_not_repositories(self):
        text = OPT + "[core]\nInclude = a\n\n#[multilib-testing]\n#Include = a\n\n[sunshine]\nServer = s\n\n[extra]\nInclude = a\n"
        new, _ = ro.reorder(text)
        self.assertEqual(ro.repo_names(new), ["core", "extra", "sunshine"])
        self.assertIn("#[multilib-testing]\n#Include = a", new)

    def test_duplicated_sections_are_merged(self):
        text = OPT + sec("sunshine", "Server = s1") + ARCH + sec("sunshine", "Server = s1\nServer = s2")
        new, changed = ro.reorder(text)
        self.assertTrue(changed)
        self.assertEqual(ro.repo_names(new), ["core", "extra", "multilib", "sunshine"])
        self.assertEqual(new.count("Server = s1"), 1)
        self.assertEqual(new.count("Server = s2"), 1)

    def test_crlf_is_kept(self):
        text = (OPT + sec("sunshine") + sec("core")).replace("\n", "\r\n")
        new, changed = ro.reorder(text)
        self.assertTrue(changed)
        self.assertEqual(ro.repo_names(new), ["core", "sunshine"])
        self.assertNotIn("\n\n", new.replace("\r\n", ""))        # no bare LF left
        self.assertEqual(new.count("\r\n"), new.count("\n"))
        self.assertFalse(ro.reorder(new)[1])

    def test_old_comment_is_reworded_when_the_file_is_rewritten(self):
        text = OPT + "# The Sunshine repository is last: the same package name in any other repository wins\n" + S.replace("\n\n", "\n\n", 1) + sec("core")
        new, _ = ro.reorder(text)
        self.assertNotIn("is last", new)
        self.assertIn("comes after core, extra, multilib, Chaotic-AUR and BlackArch", new)

    def test_cachyos_group_placed_on_top_stays_on_top(self):
        grp = "# >>> sunshine-repos: cachyos\n[cachyos-v3]\nInclude = m\n\n[cachyos-core-v3]\nInclude = m\n# <<< sunshine-repos: cachyos\n\n"
        text = OPT + grp + ARCH + S + sec("athena")
        new, changed = ro.reorder(text, tops=("cachyos",))
        self.assertFalse(changed)
        self.assertEqual(ro.repo_names(new), ["cachyos-v3", "cachyos-core-v3", "core", "extra", "multilib", "sunshine", "athena"])
        # a cachyos group that ended up at the bottom goes back up
        moved, ch = ro.reorder(OPT + ARCH + S + grp, tops=("cachyos",))
        self.assertTrue(ch)
        self.assertEqual(ro.repo_names(moved)[:2], ["cachyos-v3", "cachyos-core-v3"])


class Files(unittest.TestCase):
    def setUp(self):
        self.d = pathlib.Path(tempfile.mkdtemp()); self.addCleanup(shutil.rmtree, self.d)
        self.conf = self.d / "pacman.conf"

    def cli(self, *args, **env):
        return subprocess.run([sys.executable, str(LIB), *args, "--conf", str(self.conf)], capture_output=True, text=True, env=dict(os.environ, **env))

    def test_check_fix_backup_idempotent(self):
        text = OPT + S + ARCH + C + G
        self.conf.write_text(text); self.conf.chmod(0o640)
        r = self.cli("check"); self.assertEqual(r.returncode, 1); self.assertIn("wrong", r.stdout)
        r = self.cli("fix"); self.assertEqual(r.returncode, 0, r.stderr); self.assertIn("reordered", r.stdout)
        self.assertEqual((self.d / "pacman.conf.pre-repo-order").read_text(), text)
        self.assertEqual(stat.S_IMODE(self.conf.stat().st_mode), 0o640)
        self.assertEqual(self.cli("check").returncode, 0)
        before = self.conf.read_text()
        r = self.cli("fix"); self.assertEqual(r.stdout.strip(), ""); self.assertEqual(self.conf.read_text(), before)
        self.assertEqual(ro.repo_names(before), ["core", "extra", "multilib", "chaotic-aur", "sunshine", "garuda"])

    def test_missing_file_is_an_error_not_a_crash(self):
        r = self.cli("fix"); self.assertEqual(r.returncode, 2)

    @unittest.skipUnless(shutil.which("pacman-conf"), "pacman-conf not installed")
    def test_pacman_conf_reads_the_new_order(self):
        self.conf.write_text(OPT + G + S + C + ARCH)
        self.assertEqual(self.cli("fix").returncode, 0)
        out = subprocess.run(["pacman-conf", "--config", str(self.conf), "--repo-list"], capture_output=True, text=True).stdout.split()
        self.assertEqual(out, ["core", "extra", "multilib", "chaotic-aur", "sunshine", "garuda"])


if __name__ == "__main__":
    unittest.main()
