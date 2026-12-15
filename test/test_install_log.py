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
        configured = installer.index('sun_run "Installing the Hyprland desktop"')
        self.assertLess(copied, initialized)
        self.assertLess(initialized, configured)
        self.assertIn('chown alpm:alpm "$MNT/var/cache/pacman/pkg"', installer)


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
