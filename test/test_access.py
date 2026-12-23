"""sunshine-access and the accessibility baseline of the image."""
import os
import pathlib
import subprocess
import tempfile
import unittest

REPO = pathlib.Path(__file__).resolve().parent.parent
TOOL = REPO / "overlay/system/usr/local/bin/sunshine-access"


class Tool(unittest.TestCase):
    def run_tool(self, d, *args, desktop="GNOME"):
        return subprocess.run(["bash", str(TOOL), *args], capture_output=True, text=True, timeout=30,
                              env={"PATH": "/usr/bin:/bin", "HOME": d, "XDG_CONFIG_HOME": d + "/conf", "XDG_CURRENT_DESKTOP": desktop, "SUNSHINE_ACCESS_DRY": "1"})

    def test_status_defaults_to_off_and_remembers(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(self.run_tool(d, "status").stdout.split(), ["screenreader=off", "contrast=off", "largetext=off"])
            self.run_tool(d, "contrast", "on")
            self.run_tool(d, "contrast", "on")
            self.assertIn("contrast=on", self.run_tool(d, "status").stdout)
            self.run_tool(d, "contrast", "off")
            self.assertIn("contrast=off", self.run_tool(d, "status").stdout)

    def test_screen_reader_autostarts_and_stops(self):
        with tempfile.TemporaryDirectory() as d:
            r = self.run_tool(d, "screenreader", "on")
            self.assertIn("orca --replace", r.stdout, r.stderr)
            self.assertIn("Exec=orca", (pathlib.Path(d) / "conf/autostart/sunshine-orca.desktop").read_text())
            r = self.run_tool(d, "screenreader", "off")
            self.assertIn("pkill -x orca", r.stdout)
            self.assertFalse((pathlib.Path(d) / "conf/autostart/sunshine-orca.desktop").exists())

    def test_contrast_and_large_text_per_desktop(self):
        with tempfile.TemporaryDirectory() as d:
            gnome = self.run_tool(d, "contrast", "on").stdout + self.run_tool(d, "largetext", "on").stdout
            self.assertIn("high-contrast true", gnome)
            self.assertIn("text-scaling-factor 1.3", gnome)
            self.assertNotIn("plasma-apply-colorscheme", gnome)
            kde = self.run_tool(d, "contrast", "on", desktop="KDE").stdout + self.run_tool(d, "largetext", "on", desktop="KDE").stdout
            self.assertIn("plasma-apply-colorscheme BreezeHighContrast", kde)
            self.assertIn("forceFontDPI 120", kde)

    def test_bad_arguments(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(self.run_tool(d, "contrast", "maybe").returncode, 2)
            self.assertEqual(self.run_tool(d, "bogus").returncode, 2)


class Image(unittest.TestCase):
    PACKAGES = (REPO / "profile/packages.x86_64").read_text().split()

    def test_speech_packages_are_in_the_image(self):
        for p in ("orca", "espeak-ng", "espeakup", "brltty", "speech-dispatcher"):
            self.assertIn(p, self.PACKAGES)

    def test_every_boot_menu_has_a_speech_entry(self):
        for f in ("profile/syslinux/archiso_sys-linux.cfg", "profile/efiboot/loader/entries/02-archiso-speech-linux.conf", "profile/grub/grub.cfg"):
            text = (REPO / f).read_text()
            self.assertRegex(text.lower(), r"speech|screen reader", f)
            self.assertIn("accessibility=", text, f)

    def test_orca_starts_in_the_live_desktop_when_booted_with_speech(self):
        text = (REPO / "profile/airootfs/etc/xdg/autostart/sunshine-orca-live.desktop").read_text()
        self.assertIn("accessibility=", text)
        self.assertIn("exec orca", text)


if __name__ == "__main__":
    unittest.main()
