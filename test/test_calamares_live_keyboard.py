"""The layout picked in the installer must reach KWin of the live user, or passwords get typed in another layout."""
import os
import pathlib
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
PATCH = ROOT / "pkgs/calamares/0006-keyboard-apply-layout-as-live-user.patch"
CONF = ROOT / "profile/airootfs/etc/calamares/modules/keyboard.conf"

PRELUDE = """
#include <QtCore>
#define cWarning() qWarning()
struct BasicLayoutInfo { QString selectedLayout, selectedModel, selectedVariant; };
struct AdditionalLayoutInfo { QString additionalLayout, additionalVariant, vconsoleKeymap, groupSwitcher; };
"""
MAIN = """
int main( int argc, char** argv )
{
    const QStringList a { argv + 1, argv + argc };
    BasicLayoutInfo settings { a[ 0 ], QStringLiteral( "pc105" ), a[ 1 ] };
    AdditionalLayoutInfo extra { a[ 2 ], QString(), QString(), a[ 3 ] };
    applyKWin( settings, extra );
}
"""
SUDO = """#!/bin/sh
[ "$1 $2 $3" = "-H -u #1000" ] || exit 1
shift 3
printf '%s\\n' "$1" "$2" >>"$LOG.env"
export "$1" "$2"
shift 2
exec "$@"
"""
# kwriteconfig6 --file kxkbrc --group Layout --key <key> --notify <value>
KWRITECONFIG = """#!/bin/sh
[ "$1 $2 $3 $4 $5 $7" = "--file kxkbrc --group Layout --key --notify" ] || exit 1
[ "$XDG_RUNTIME_DIR" = /run/user/1000 ] || exit 1
printf '%s=%s\\n' "$6" "$8" >>"$LOG"
"""


def patched_code():
    """The new functions of Config.cpp, as the new side of the patch spells them."""
    new = "".join(line[1:] for line in PATCH.read_text().splitlines(True) if line[:1] in (" ", "+"))
    return re.search(r"static void\nrunAsLiveUser\(.*?\napplyKWin\(.*?\n}\n", new, re.S).group(0)


@unittest.skipUnless(shutil.which("g++") and subprocess.run(["pkg-config", "--exists", "Qt6Core"]).returncode == 0,
                     "needs g++ and Qt6Core")
class AppliesToTheLiveSession(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.dir = pathlib.Path(cls.tmp.name)
        (cls.dir / "main.cpp").write_text(PRELUDE + patched_code() + MAIN)
        for name, body in (("sudo", SUDO), ("kwriteconfig6", KWRITECONFIG)):
            (cls.dir / name).write_text(body)
            (cls.dir / name).chmod(0o755)
        flags = subprocess.check_output(["pkg-config", "--cflags", "--libs", "Qt6Core"], text=True).split()
        subprocess.run(["g++", "-std=c++20", "-fPIC", "main.cpp", "-o", "apply", *flags], cwd=cls.dir, check=True)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def apply(self, *args):
        log = self.dir / "log"
        log.unlink(missing_ok=True)
        env = dict(os.environ, PATH=f"{self.dir}:{os.environ['PATH']}", LOG=str(log), QT_FORCE_STDERR_LOGGING="1")
        run = subprocess.run([self.dir / "apply", *args], env=env, capture_output=True, text=True, check=True)
        lines = log.read_text().splitlines() if log.exists() else []
        return dict(line.split("=", 1) for line in lines), lines, run.stderr

    def test_non_latin_layout_keeps_latin_first_with_a_switch(self):
        keys, lines, _ = self.apply("ua", "", "us", "grp:alt_shift_toggle")
        self.assertEqual(keys["LayoutList"], "us,ua")
        self.assertEqual(keys["VariantList"], ",")
        self.assertEqual(keys["Options"], "grp:alt_shift_toggle")
        self.assertEqual((keys["Use"], keys["ResetOldOptions"], keys["Model"]), ("true", "true", "pc105"))
        self.assertTrue(lines[-1].startswith("LayoutList="), "layouts change last")
        self.assertIn("DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus", (self.dir / "log.env").read_text())

    def test_latin_layout_stands_alone_and_drops_the_old_switch(self):
        keys, _, _ = self.apply("es", "cat", "", "")
        self.assertEqual((keys["LayoutList"], keys["VariantList"], keys["Options"]), ("es", "cat", ""))

    def test_nothing_is_written_without_a_layout(self):
        self.assertEqual(self.apply("", "", "", "")[1], [])

    def test_unreachable_session_is_logged_not_fatal(self):
        (self.dir / "kwriteconfig6").rename(self.dir / "kwriteconfig6.off")
        try:
            (self.dir / "kwriteconfig6").write_text("#!/bin/sh\nexit 1\n")
            (self.dir / "kwriteconfig6").chmod(0o755)
            _, _, err = self.apply("es", "", "", "")
            self.assertIn("Live session keyboard not changed", err)
        finally:
            (self.dir / "kwriteconfig6.off").replace(self.dir / "kwriteconfig6")


class Configured(unittest.TestCase):
    def test_installer_enables_kwin_and_keeps_the_stock_settings(self):
        text = CONF.read_text()
        self.assertRegex(text, r"(?m)^configure:\n +kwin: true$")
        # this file replaces the stock one as a whole, so the values the install job needs must stay
        self.assertIn('xOrgConfFileName: "/etc/X11/xorg.conf.d/00-keyboard.conf"', text)
        self.assertIn('convertedKeymapPath: "/lib/kbd/keymaps/xkb"', text)


if __name__ == "__main__":
    unittest.main()
