"""The GRUB theme's layout, computed the way GRUB computes it: every boot entry on screen without scrolling on screens from 800x600 up,
labels not cut off, the same theme on the install medium and on the installed system."""
import pathlib, re, unittest

R = pathlib.Path(__file__).resolve().parent.parent
LIVE = R / "profile/grub/themes/sunshine"
INSTALLED = R / "overlay/system/usr/share/grub/themes/sunshine"
SCREENS = [(800, 600), (1024, 768), (1280, 720), (1280, 800), (1920, 1080), (3840, 2160)]
GLYPH = 8        # width of one Unifont 16 character
FRAME = 24       # the menu_*.png corner slices


def menu():
    body = re.search(r"\+ boot_menu \{(.*?)\}", (LIVE / "theme.txt").read_text(), re.S).group(1)
    return dict((k, v.strip('"')) for k, v in re.findall(r"^\s*(\w+) = (.*)$", body, re.M))


def px(value, total):
    """'50%-300' -> pixels"""
    m = re.fullmatch(r"(?:(\d+)%)?([+-]?\d+)?", value)
    return (total * int(m[1] or 0)) // 100 + int(m[2] or 0)


class GrubTheme(unittest.TestCase):
    def test_all_entries_visible(self):
        m = menu()
        # the live menu with an NVIDIA card is the longest one
        entries = len(re.findall(r"^\s*menuentry ", (R / "profile/grub/grub.cfg").read_text(), re.M)) - 1   # memtest: two branches
        pad, row, gap = int(m["item_padding"]), int(m["item_height"]), int(m["item_spacing"])
        for w, h in SCREENS:
            visible = (px(m["height"], h) - 2 * FRAME - 2 * pad + gap) // (row + gap)
            self.assertGreaterEqual(visible, entries, f"{w}x{h}")
            left, top = px(m["left"], w), px(m["top"], h)
            self.assertTrue(left >= 0 and left + px(m["width"], w) <= w and top >= 0 and top + px(m["height"], h) <= h, f"{w}x{h}")

    def test_labels_fit(self):
        m = menu()
        text = px(m["width"], 800) - 2 * FRAME - 2 * int(m["item_padding"]) - int(m["icon_width"]) - int(m["item_icon_space"])
        for title in re.findall(r"""menuentry ["']([^"']+)["']""", (R / "profile/grub/grub.cfg").read_text()):
            title = title.replace("${archiso_platform}", "UEFI")
            self.assertLessEqual(len(title) * GLYPH, text, title)
        self.assertGreaterEqual(text // GLYPH, 60)   # installed system: "... Linux, with Linux linux-zen (fallback initramfs)"

    def test_every_entry_has_an_icon(self):
        for line in re.findall(r"^\s*menuentry .*$", (R / "profile/grub/grub.cfg").read_text(), re.M):
            classes = re.findall(r"--class (\S+)", line)
            self.assertTrue(any((LIVE / "icons" / f"{c}.png").exists() for c in classes), line)

    def test_medium_and_installed_theme_are_the_same(self):
        for f in LIVE.rglob("*"):
            if f.is_file():
                self.assertEqual(f.read_bytes(), (INSTALLED / f.relative_to(LIVE)).read_bytes(), f.name)


class SyslinuxMenu(unittest.TestCase):
    """BIOS boot: MENU ROWS 9 hid the tenth entry (Power Off) below the list."""
    def test_all_entries_visible(self):
        d = R / "profile/syslinux"
        entries = sum(len(re.findall(r"(?m)^MENU LABEL ", (d / n).read_text())) for n in ("archiso_sys-linux.cfg", "archiso_tail.cfg"))
        rows = int(re.search(r"(?m)^MENU ROWS (\d+)", (d / "archiso_head.cfg").read_text())[1])
        self.assertGreaterEqual(rows, entries)


if __name__ == "__main__":
    unittest.main()
