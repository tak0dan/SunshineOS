"""sunshine-keyring-ensure: the old keyring stays until a new one is proven to work (stub pacman-key, gpg and gpgconf)."""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BIN = ROOT / "overlay/system/usr/local/bin"
ARCH, SUN = "A" * 40, "B" * 40

# The fake keyring: DIR/pub holds "FPR validity" lines, DIR/sec marks the local master key.
STUBS = {
    "id": "echo 0",
    "sudo": "exit 97",    # a test must never reach the real one
    "pkexec": "exit 97",
    "pgrep": "exit 1",
    "gpgconf": '[ ! -f "$FAKE/kill-parent" ] || case "$*" in *gnupg.new*) rm "$FAKE/kill-parent"; kill -9 $PPID;; esac',
    "pacman-key": '''echo "$*" >> "$FAKE/log"
d=; from=
while [ $# -gt 0 ]; do case $1 in --gpgdir) d=$2; shift;; --populate-from) from=$2; shift;; --init) op=init;; --populate) op=populate;; --list-keys) op=list;; esac; shift; done
case $op in
  init) mkdir -p "$d"; [ ! -f "$FAKE/fail-init" ] || exit 1; touch "$d/sec"; echo "LOCAL u" >> "$d/pub";;
  populate) [ ! -f "$FAKE/fail-populate" ] || exit 1; cut -d: -f1 "$from"/*-trusted | sed 's/$/ f/' >> "$d/pub";;
  list) [ -f "$d/pub" ];;
esac''',
    "gpg": '''d=; secret=0
while [ $# -gt 0 ]; do case $1 in --homedir) d=$2; shift;; --list-secret-keys) secret=1;; esac; shift; done
[ -f "$d/pub" ] || exit 2
if [ $secret = 1 ]; then [ ! -f "$d/sec" ] || echo "sec:u:::::::::"; exit 0; fi
while read -r f v; do echo "pub:$v:::::::::"; echo "fpr:::::::::$f:"; done < "$d/pub"''',
}


class Keyring(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.d = Path(self.tmp.name)
        self.fake = self.d / "fake"
        self.r = self.d / "root"
        (self.fake / "bin").mkdir(parents=True)
        for name, body in STUBS.items():
            p = self.fake / "bin" / name
            p.write_text("#!/bin/bash\n" + body + "\n")
            p.chmod(0o755)
        self.keyrings = self.r / "usr/share/pacman/keyrings"
        self.keyrings.mkdir(parents=True)
        for ring, fpr in (("archlinux", ARCH), ("sunshine-2026", SUN)):
            (self.keyrings / f"{ring}.gpg").write_text("keys")
            (self.keyrings / f"{ring}-trusted").write_text(f"{fpr}:4:\n")
        self.g = self.r / "etc/pacman.d/gnupg"
        self.backups = self.r / "var/lib/sunshine/keyring-backup"

    def keyring(self, *pub, secret=True):
        self.g.mkdir(parents=True, exist_ok=True)
        (self.g / "pub").write_text("".join(f"{p}\n" for p in pub))
        if secret:
            (self.g / "sec").touch()

    def run_tool(self, *args):
        env = {"PATH": f"{self.fake}/bin:/usr/bin:/bin", "SUNSHINE_ROOT": str(self.r), "FAKE": str(self.fake)}
        return subprocess.run(["bash", str(BIN / "sunshine-keyring-ensure"), *args], env=env, capture_output=True, text=True)

    def snapshot(self):
        return {p.name: p.read_bytes() for p in sorted(self.g.iterdir())}

    def made(self):
        return sorted(self.backups.glob("*")) if self.backups.is_dir() else []

    def calls(self):
        log = self.fake / "log"
        return log.read_text() if log.exists() else ""

    def good(self):
        self.keyring("LOCAL u", f"{ARCH} f", f"{SUN} f")

    def test_healthy_is_untouched(self):
        self.good()
        before = self.g.stat().st_mtime_ns, self.snapshot()
        r = self.run_tool()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual((self.g.stat().st_mtime_ns, self.snapshot()), before)
        self.assertNotIn("--init", self.calls())
        self.assertEqual(self.made(), [])

    def test_a_trusted_key_without_local_signature_is_unhealthy(self):
        self.keyring("LOCAL u", f"{ARCH} f", f"{SUN} -")
        r = self.run_tool()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn(f"{SUN} f", (self.g / "pub").read_text())

    def test_a_revoked_trusted_key_does_not_force_a_rebuild(self):
        (self.keyrings / "archlinux-revoked").write_text(f"{ARCH}\n")
        self.keyring("LOCAL u", f"{ARCH} -", f"{SUN} f")
        self.assertEqual(self.run_tool().returncode, 0)
        self.assertNotIn("--init", self.calls())

    def check_failed_build(self, flag):
        self.keyring(f"{ARCH} -")
        before = self.snapshot()
        (self.fake / flag).touch()
        r = self.run_tool("--force")   # populating alone would succeed without init
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(self.made(), [])

    def test_failed_init_leaves_the_old_keyring(self):
        self.check_failed_build("fail-init")

    def test_failed_populate_leaves_the_old_keyring(self):
        self.check_failed_build("fail-populate")

    def test_empty_directory_is_built(self):
        self.g.mkdir(parents=True)
        r = self.run_tool()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn(f"{ARCH} f", (self.g / "pub").read_text())
        self.assertEqual(self.g.stat().st_mode & 0o777, 0o755)

    def test_missing_directory_is_built(self):
        r = self.run_tool()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue((self.g / "sec").exists())

    def test_killed_between_build_and_swap_keeps_the_old_one_and_a_rerun_works(self):
        self.keyring(f"{ARCH} -")
        before = self.snapshot()
        (self.fake / "kill-parent").touch()
        self.assertNotEqual(self.run_tool().returncode, 0)
        self.assertEqual(self.snapshot(), before)
        r = self.run_tool()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn(f"{ARCH} f", (self.g / "pub").read_text())

    def test_interrupted_two_step_swap_is_undone_first(self):
        self.good()
        self.g.rename(self.g.with_name("gnupg.old"))
        r = self.run_tool()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertNotIn("--init", self.calls())

    def test_force_keeps_one_private_backup_of_the_old_files(self):
        self.good()
        r = self.run_tool("--force")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(len(self.made()), 1)
        self.assertEqual(self.made()[0].stat().st_mode & 0o777, 0o700)
        self.assertIn("LOCAL u", (self.made()[0] / "pub").read_text())
        self.assertIn(str(self.made()[0]), r.stdout)

    def test_populating_is_enough_and_keeps_the_keys_you_added(self):
        self.keyring("LOCAL u", f"{ARCH} f", f"{SUN} -", "D" * 40 + " f")
        r = self.run_tool()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertNotIn("--init", self.calls())
        pub = (self.g / "pub").read_text()
        self.assertIn("D" * 40, pub)
        self.assertIn(f"{SUN} f", pub)

    def test_a_failed_populate_of_the_copy_falls_back_to_a_rebuild_only_when_it_works(self):
        self.keyring("LOCAL u", f"{ARCH} f", f"{SUN} -", "D" * 40 + " f")
        before = self.snapshot()
        (self.fake / "fail-populate").touch()
        self.assertEqual(self.run_tool().returncode, 1)
        self.assertEqual(self.snapshot(), before)

    def test_the_first_backup_is_never_pruned(self):
        self.good()
        names = []
        for _ in range(6):
            self.assertEqual(self.run_tool("--force").returncode, 0)
            names.append(self.made()[-1].name)
        self.assertEqual([p.name for p in self.made()], [names[0], *names[-3:]])

    def test_a_repaired_keyring_clears_the_login_notice(self):
        notice = self.r / "var/lib/sunshine/keyring-notice"
        notice.parent.mkdir(parents=True)
        notice.write_text("repair it")
        self.good()
        self.assertEqual(self.run_tool().returncode, 0)   # healthy counts
        self.assertFalse(notice.exists())

    def test_keys_that_are_gone_are_named(self):
        third = "C" * 40
        self.keyring("LOCAL u", f"{ARCH} f", f"{SUN} f", f"{third} f")
        r = self.run_tool("--force")
        self.assertIn(third, r.stdout)
        self.assertNotIn(ARCH, r.stdout)

    def test_unwritable_backup_changes_nothing(self):
        self.good()
        before = self.snapshot()
        self.backups.parent.mkdir(parents=True)
        self.backups.write_text("a file where the folder should be")
        self.assertEqual(self.run_tool("--force").returncode, 1)
        self.assertEqual(self.snapshot(), before)
        self.assertNotIn("--init", self.calls())

    def test_no_keyring_files_is_a_refusal(self):
        self.good()
        (self.keyrings / "archlinux.gpg").unlink()
        before = self.snapshot()
        self.assertEqual(self.run_tool("--force").returncode, 1)
        self.assertEqual(self.snapshot(), before)
        self.assertNotIn("--init", self.calls())

    def test_a_held_pacman_lock_is_a_refusal(self):
        self.good()
        lock = self.r / "var/lib/pacman/db.lck"
        lock.parent.mkdir(parents=True)
        with lock.open("w"):
            r = self.run_tool("--force")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertNotIn("--init", self.calls())
        self.assertEqual(self.run_tool("--force").returncode, 0)   # a stale lock file is not a refusal

    def test_usage(self):
        self.assertEqual(self.run_tool("--nonsense").returncode, 2)
        self.assertEqual(self.run_tool("--root").returncode, 2)

    def test_root_option(self):
        env_root, self.r = self.r, self.d / "nothing"
        r = self.run_tool("--root", str(env_root))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue((env_root / "etc/pacman.d/gnupg/sec").exists())


class Notice(unittest.TestCase):
    """A keyring that could not be built after installation is shown once at the first login (the update notifier)."""
    def test_post_install_leaves_the_notice_and_the_notifier_shows_it_once(self):
        post = (ROOT / "profile/airootfs/usr/local/bin/sunshine-post-install").read_text()
        self.assertIn("var/lib/sunshine/keyring-notice", post)
        with tempfile.TemporaryDirectory() as d:
            root = Path(d, "root")
            (root / "var/lib/sunshine").mkdir(parents=True)
            (root / "var/lib/sunshine/keyring-notice").write_text("sudo sunshine-fix-pacman --reset-keys")
            Path(d, "notify-send").write_text(f'#!/bin/sh\necho "$@" >> {d}/shown\n')
            Path(d, "notify-send").chmod(0o755)
            Path(d, "checkupdates").write_text("#!/bin/sh\nexit 2\n"); Path(d, "checkupdates").chmod(0o755)
            env = {"PATH": f"{d}:/usr/bin:/bin", "SUNSHINE_ROOT": str(root), "HOME": d}
            for _ in range(2):
                subprocess.run(["bash", str(ROOT / "profile/airootfs/usr/local/bin/sunshine-update-notifier")], env=env, capture_output=True)
            shown = Path(d, "shown").read_text()
            self.assertEqual(shown.count("reset-keys"), 1)


class Callers(unittest.TestCase):
    def test_no_script_deletes_or_reinitialises_the_live_keyring_itself(self):
        iso = ROOT / "profile/airootfs/usr/local/bin"
        for path in (BIN / "sunshine-fix-pacman", BIN / "sunshine-rescue", iso / "sunshine-install",
                     iso / "sunshine-post-install", iso / "sunshine-doctor"):
            text = path.read_text()
            with self.subTest(path=path.name):
                self.assertIn("sunshine-keyring-ensure", text)
                self.assertNotIn("pacman-key --init", text)
                self.assertNotRegex(text, r"(rm -rf|-delete).*gnupg")

    def test_installed_systems_get_the_tool(self):
        self.assertRegex((ROOT / "tools/stage-base.sh").read_text(), r"for s in [^;]* keyring-ensure ")


if __name__ == "__main__":
    unittest.main()
