"""The installer log reaches the installed system and the support report, without personal data."""
import os, pathlib, re, subprocess, tempfile, unittest

REPO = pathlib.Path(__file__).resolve().parent.parent
KEEP = REPO / "profile/airootfs/usr/local/bin/sunshine-keep-install-log"
SUPPORT = (REPO / "overlay/system/usr/local/bin/sunshine-support").read_text()
LOGS = re.search(r"^sunshine_logs\(\) \{.*?^\}", SUPPORT, re.M | re.S).group(0)


class Keep(unittest.TestCase):
    def test_newest_log_is_copied_for_root_only(self):
        with tempfile.TemporaryDirectory() as d:
            d = pathlib.Path(d)
            old, new, target = d / "src/root/.cache/calamares/session.log", d / "src/home/sunshine/.cache/calamares/session.log", d / "target"
            for p, text, when in ((old, "old", 1000), (new, "new", 2000)):
                p.parent.mkdir(parents=True); p.write_text(text); os.utime(p, (when, when))
            (target / "var").mkdir(parents=True)
            subprocess.run(["bash", str(KEEP), str(target)], check=True, env={**os.environ, "SUNSHINE_LOG_ROOT": str(d / "src")}, capture_output=True)
            kept = target / "var/log/sunshine/install.log"
            self.assertEqual(kept.read_text(), "new")
            self.assertEqual(kept.stat().st_mode & 0o777, 0o600)

    def test_no_log_is_not_an_error(self):
        with tempfile.TemporaryDirectory() as d:
            (pathlib.Path(d) / "var").mkdir()
            r = subprocess.run(["bash", str(KEEP), d], env={**os.environ, "SUNSHINE_LOG_ROOT": d}, capture_output=True)
            self.assertEqual(r.returncode, 0)

    def test_both_installers_keep_the_log(self):
        settings = (REPO / "profile/airootfs/etc/calamares/settings.conf").read_text()
        installer = (REPO / "profile/airootfs/usr/local/bin/sunshine-install").read_text()
        self.assertRegex(settings, r"- shellprocess@keeplog\n  - umount\n")
        self.assertIn('install -D -m600 "$LOG" "$MNT/var/log/sunshine/install.log"',
                      installer)

    def test_fresh_cache_and_log_subvolumes_are_initialized_after_copy(self):
        installer = (REPO / "profile/airootfs/usr/local/bin/sunshine-install").read_text()
        copied = installer.index('sun_run "Copying Sunshine OS to disk"')
        initialized = installer.index('mkdir -p "$MNT/var/cache/pacman/pkg" "$MNT/var/log"')
        configured = installer.index('info "Configuring installed system"')
        self.assertLess(copied, initialized)
        self.assertLess(initialized, configured)
        self.assertIn('chown alpm:alpm "$MNT/var/cache/pacman/pkg"', installer)
        self.assertNotIn('sunshine-hyprland-install', installer)


class Report(unittest.TestCase):
    def test_sunshine_logs_are_included_and_missing_ones_skipped(self):
        with tempfile.TemporaryDirectory() as d:
            log = pathlib.Path(d) / "var/log/sunshine"
            log.mkdir(parents=True)
            (log / "install.log").write_text("".join(f"line {i}\n" for i in range(200)))
            (log / "apps.log").write_text("apps failed\n")
            out = subprocess.run(["bash", "-c", f"SUDO=; {LOGS}\nsunshine_logs"], capture_output=True, text=True, check=True,
                                 env={**os.environ, "SUNSHINE_LOG_ROOT": d, "HOME": d}).stdout
            self.assertIn("===== /var/log/sunshine/install.log (last lines) =====", out)
            self.assertIn("apps failed", out)
            self.assertIn("line 199", out)
            self.assertNotIn("line 100\n", out)
            self.assertNotIn("migrations.log", out)


if __name__ == "__main__":
    unittest.main()


class FinishNote(unittest.TestCase):
    """research/360 N3, 390 item 2: the Calamares finish page shows what the installer left out."""
    def run_keep(self, files):
        d = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(__import__("shutil").rmtree, d)
        target = d / "target"
        (target / "var/lib/sunshine").mkdir(parents=True)
        for name, text in files.items():
            (target / "var/lib/sunshine" / name).write_text(text)
        note = d / "run/finish-note"
        note.parent.mkdir()
        r = subprocess.run(["bash", str(KEEP), str(target)], env={**os.environ, "SUNSHINE_LOG_ROOT": str(d), "SUNSHINE_NOTE_FILE": str(note)}, capture_output=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return note

    def test_offline_install_leaves_a_note(self):
        note = self.run_keep({"install-notice": "no internet, Hyprland waits\n"})
        self.assertIn("Hyprland waits", note.read_text())

    def test_failed_packages_leave_a_note(self):
        note = self.run_keep({"hyprland-failed": "foo bar\n"})
        self.assertIn("foo bar", note.read_text())

    def test_a_clean_install_leaves_none(self):
        self.assertFalse(self.run_keep({}).exists())

    def test_the_patch_reads_the_same_file_and_is_wired(self):
        patch = (REPO / "pkgs/calamares/0014-finished-show-installer-note.patch").read_text()
        self.assertIn("/run/sunshine-installer/finish-note", patch)
        self.assertIn("m_widget->retranslate()", patch)
        self.assertIn("/run/sunshine-installer/finish-note", KEEP.read_text())
        pkgbuild = (REPO / "pkgs/calamares/PKGBUILD").read_text()
        for n in ("0014-finished-show-installer-note", "0015-partition-reserve-choice-space"):
            self.assertTrue((REPO / f"pkgs/calamares/{n}.patch").exists())
            self.assertIn('for p in "$srcdir"/sunshine/patches/*.patch; do patch -Np1 -i "$p"; done', pkgbuild)


class CancelNote(unittest.TestCase):
    def test_the_slideshow_says_why_cancel_is_grey(self):
        qml = (REPO / "profile/airootfs/etc/calamares/branding/sunshine/show.qml").read_text()
        self.assertIn("Cancel is off while the installation writes", qml)
        settings = (REPO / "profile/airootfs/etc/calamares/settings.conf").read_text()
        self.assertIn("disable-cancel-during-exec: true", settings)

    def test_the_slideshow_parses(self):
        import shutil
        if not shutil.which("qmllint"):
            self.skipTest("no qmllint")
        qml = REPO / "profile/airootfs/etc/calamares/branding/sunshine/show.qml"
        r = subprocess.run(["qmllint", str(qml)], capture_output=True, text=True)
        self.assertNotIn("Syntax", r.stdout + r.stderr, r.stdout + r.stderr)
