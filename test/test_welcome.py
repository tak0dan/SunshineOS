"""Sunshine Welcome: starts on every desktop, only once, and offers help without a network."""
import os, pathlib, subprocess, sys, tempfile, unittest

REPO = pathlib.Path(__file__).resolve().parent.parent
WELCOME = REPO / "profile/airootfs/usr/local/bin/sunshine-welcome"
AUTOSTART = REPO / "profile/airootfs/etc/xdg/autostart/sunshine-welcome.desktop"
MIGRATION = REPO / "overlay/system/usr/share/sunshine/migrations/0013-welcome-all-desktops.sh"
LOAD = f"""import runpy, sys
g = runpy.run_path({str(WELCOME)!r}, run_name="welcome")
"""


def python(code, **env):
    return subprocess.run([sys.executable, "-c", LOAD + code], capture_output=True, text=True, timeout=60,
                          env={**os.environ, "QT_QPA_PLATFORM": "offscreen", **env})


class Autostart(unittest.TestCase):
    def test_no_desktop_is_excluded(self):
        text = AUTOSTART.read_text()
        self.assertNotIn("OnlyShowIn", text)
        self.assertNotIn("NotShowIn", text)

    def test_a_second_window_is_not_started(self):
        with tempfile.TemporaryDirectory() as d:
            r = python("print(g['first_instance'](), flush=True)\n"
                       f"import subprocess; subprocess.run([sys.executable, '-c', {LOAD!r} + \"print(g['first_instance']())\"], check=True)",
                       XDG_RUNTIME_DIR=d)
            self.assertEqual(r.stdout.split(), ["True", "False"], r.stderr)

    def test_migration_changes_only_the_shipped_file(self):
        old = AUTOSTART.read_text() + "OnlyShowIn=KDE;\n"
        with tempfile.TemporaryDirectory() as d:
            f = pathlib.Path(d) / "etc/xdg/autostart/sunshine-welcome.desktop"
            f.parent.mkdir(parents=True)
            for before, after in ((old, AUTOSTART.read_text()), (old + "Hidden=true\n", old + "Hidden=true\n")):
                f.write_text(before)
                subprocess.run(["bash", str(MIGRATION)], check=True, env={**os.environ, "SUNSHINE_ROOT": d}, capture_output=True)
                self.assertEqual(f.read_text(), after)


if __name__ == "__main__":
    unittest.main()
