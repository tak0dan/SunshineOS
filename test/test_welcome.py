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
    # a scratch HOME/XDG_CONFIG_HOME: with an unwritable one KDE's Qt shows a modal kdialog on the real desktop
    with tempfile.TemporaryDirectory() as home:
        return subprocess.run([sys.executable, "-c", LOAD + code], capture_output=True, text=True, timeout=60,
                              env={**os.environ, "HOME": home, "XDG_CONFIG_HOME": home, "XDG_CACHE_HOME": home, "QT_QPA_PLATFORM": "offscreen", **env})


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


class Help(unittest.TestCase):
    def test_first_aid_in_the_users_language_with_english_fallback(self):
        with tempfile.TemporaryDirectory() as d:
            (pathlib.Path(d) / "FIRST-AID.md").write_text("# english\n")
            code = "g['first_aid'].__globals__['language'] = lambda: 'uk'\nprint(g['first_aid']())"
            self.assertIn("english", python(code, SUNSHINE_HELP_DIR=d).stdout)
            (pathlib.Path(d) / "FIRST-AID.uk.md").write_text("# українська\n")
            self.assertIn("українська", python(code, SUNSHINE_HELP_DIR=d).stdout)
            self.assertEqual(python("print(g['first_aid']())", SUNSHINE_HELP_DIR=d + "/missing").stdout.strip(), "None")

    def test_the_window_and_the_help_sheet_render_offline(self):
        r = python("""from PyQt6.QtWidgets import QApplication, QPushButton, QTextBrowser
app = QApplication([])
w = g['Welcome']()
buttons = [b.text() for b in w.findChildren(QPushButton)]
print(any('Support report' in b for b in buttons), any('Drivers' in b for b in buttons))
w.tips()
print('Something is wrong' in w.help.findChild(QTextBrowser).toPlainText())
""", SUNSHINE_HELP_DIR=str(REPO / "docs"), LC_ALL="C.UTF-8")
        self.assertEqual(r.stdout.split(), ["True", "True", "True"], r.stderr)

    def test_a_terminal_other_than_konsole_is_used(self):
        r = python("""import shutil
g['terminal'].__globals__['run'] = print
g['shutil'].which = lambda n: '/usr/bin/xfce4-terminal' if n == 'xfce4-terminal' else None
print(g['terminal']('true'))
""")
        self.assertEqual(r.stdout, "['xfce4-terminal', '-x', 'bash', '-c', 'true']\nTrue\n", r.stderr)

    def test_the_sheets_are_shipped(self):
        for name in ("FIRST-AID.md", "FIRST-AID.uk.md"):
            self.assertEqual((REPO / "profile/airootfs/usr/share/sunshine/help" / name).read_text(), (REPO / "docs" / name).read_text())


class Features(unittest.TestCase):
    """Language button, What's new and accessibility (libraries from the overlay, no network)."""
    LIBENV = dict(SUNSHINE_LIB=str(REPO / "overlay/system/usr/local/lib/sunshine"), SUNSHINE_I18N=str(REPO / "overlay/system/usr/share/sunshine/i18n"),
                  SUNSHINE_NEWS_URL="file:///nonexistent", SUNSHINE_ARCH_NEWS_URL="file:///nonexistent",
                  SUNSHINE_NEWS_FILE=str(REPO / "overlay/system/usr/share/sunshine/news.json"), LC_ALL="C.UTF-8")

    def test_language_menu_lists_every_language_and_marks_machine_translations(self):
        with tempfile.TemporaryDirectory() as d:
            r = python("""from PyQt6.QtWidgets import QApplication
app = QApplication([])
w = g['Welcome']()
print([a.text() for a in w.language_menu_button.menu().actions()])
""", HOME=d, XDG_CONFIG_HOME=d, XDG_CACHE_HOME=d, **self.LIBENV)
            self.assertIn("Deutsch *", r.stdout, r.stderr)
            self.assertIn("'Українська'", r.stdout)
            self.assertIn("'English'", r.stdout)

    def test_the_window_speaks_the_chosen_language_with_a_notice(self):
        with tempfile.TemporaryDirectory() as d:
            pathlib.Path(d, "sunshine").mkdir()
            pathlib.Path(d, "sunshine/tools.conf").write_text("language=de\n")
            r = python("""from PyQt6.QtWidgets import QApplication
app = QApplication([])
w = g['Welcome']()
print(w.windowTitle(), '|', w.language_note.text())
""", HOME=d, XDG_CONFIG_HOME=d, XDG_CACHE_HOME=d, SUNSHINE_USER_CONF=d + "/sunshine/tools.conf", **self.LIBENV)
            self.assertNotIn("Welcome to Sunshine OS |", r.stdout, r.stderr)
            self.assertIn("Maschinelle", r.stdout)

    def test_whats_new_and_accessibility_dialogs_render_offline(self):
        with tempfile.TemporaryDirectory() as d:
            r = python("""from PyQt6.QtWidgets import QApplication, QTextBrowser
app = QApplication([])
w = g['Welcome']()
buttons = [b.text() for b in w.findChildren(__import__('PyQt6.QtWidgets', fromlist=['QPushButton']).QPushButton)]
print(any("What's new" in b for b in buttons), any('Accessibility' in b for b in buttons))
n = g['News'](w)
print('Sunshine OS' in n.findChild(QTextBrowser).toPlainText())
a = g['Accessibility'](w)
print(sorted(a.boxes))
""", HOME=d, XDG_CONFIG_HOME=d, XDG_CACHE_HOME=d, **self.LIBENV)
            self.assertEqual(r.stdout.split("\n")[:2], ["True True", "True"], r.stderr)
            self.assertIn("screenreader", r.stdout)


if __name__ == "__main__":
    unittest.main()


class RollbackNotice(unittest.TestCase):
    """research/330: after a boot-guard rollback the Welcome window said nothing."""
    def test_the_window_shows_the_rollback_and_where_the_old_system_is(self):
        with tempfile.TemporaryDirectory() as d:
            f = pathlib.Path(d, "rollback-notice")
            f.write_text("The last update did not start. Sunshine OS restored the earlier system.\n")
            r = python("import PyQt6.QtWidgets as W\n"
                       "app = W.QApplication.instance() or W.QApplication([])\n"
                       "w = g['Welcome']()\n"
                       "l = w.findChild(W.QLabel, 'rollback')\n"
                       "print(l is not None and 'restored the earlier system' in l.text() and '@sunshine-failed' in l.text())",
                       SUNSHINE_ROLLBACK_NOTICE=str(f), SUNSHINE_INSTALL_NOTICE=str(pathlib.Path(d, "none")))
            if "No module named" in r.stderr:
                self.skipTest("no Qt binding here")
            self.assertEqual(r.stdout.split(), ["True"], r.stderr)


class InstallNotice(unittest.TestCase):
    """M1 of research/270: an install that had no internet says so in the first Welcome window and offers the way to finish it."""
    def test_the_notice_is_read_from_the_file_the_installer_wrote(self):
        with tempfile.TemporaryDirectory() as d:
            f = pathlib.Path(d, "install-notice")
            f.write_text("The installer had no internet.\nConnect, then run sudo sunshine-update.\n")
            r = python(f"print(g['install_notice']({str(f)!r}))")
            self.assertIn("The installer had no internet.", r.stdout, r.stderr)
            r = python(f"print(repr(g['install_notice']({str(f.with_name('none'))!r})))")
            self.assertEqual(r.stdout.strip(), "''", r.stderr)

    def test_the_window_shows_a_banner_and_a_finish_button_when_there_is_a_notice(self):
        with tempfile.TemporaryDirectory() as d:
            f = pathlib.Path(d, "install-notice")
            f.write_text("The installer had no internet.\n")
            r = python("import PyQt6.QtWidgets as W\n"
                       "app = W.QApplication.instance() or W.QApplication([])\n"
                       "w = g['Welcome']()\n"
                       "print(w.findChild(W.QLabel, 'notice') is not None, w.findChild(W.QPushButton, 'finish') is not None)",
                       SUNSHINE_INSTALL_NOTICE=str(f))
            if "No module named" in r.stderr:
                self.skipTest("no Qt binding here")
            self.assertEqual(r.stdout.split(), ["True", "True"], r.stderr)
