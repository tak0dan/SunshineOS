"""The installer shows the version of VERSION."""
import pathlib, re, subprocess, tempfile, unittest

REPO = pathlib.Path(__file__).resolve().parent.parent
BRANDING = REPO / "profile/airootfs/etc/calamares/branding/sunshine/branding.desc"
VERSION = (REPO / "VERSION").read_text().strip()


def versions(text):
    return dict(re.findall(r"^ *(version|shortVersion|versionedName|shortVersionedName): *(.*)$", text, re.M))


EXPECTED = {"version": f'"{VERSION}"', "shortVersion": f'"{VERSION}"',
            "versionedName": f"Sunshine OS {VERSION}", "shortVersionedName": f"Sunshine {VERSION}"}


class Branding(unittest.TestCase):
    def test_the_tracked_branding_is_current(self):
        self.assertEqual(versions(BRANDING.read_text()), EXPECTED)

    def test_stamping_replaces_an_old_number(self):
        with tempfile.NamedTemporaryFile("w+", suffix=".desc") as f:
            f.write(BRANDING.read_text().replace(VERSION, "0.1"))
            f.flush()
            subprocess.run(["bash", str(REPO / "tools/stamp-version.sh"), f.name], check=True)
            self.assertEqual(versions(pathlib.Path(f.name).read_text()), EXPECTED)

    def test_a_branding_without_the_fields_fails_the_build(self):
        with tempfile.NamedTemporaryFile("w", suffix=".desc") as f:
            r = subprocess.run(["bash", str(REPO / "tools/stamp-version.sh"), f.name], capture_output=True)
            self.assertNotEqual(r.returncode, 0)


if __name__ == "__main__":
    unittest.main()


class NoStaleVersion(unittest.TestCase):
    def test_calamares_wording_has_no_old_version_number(self):
        import pathlib
        text = (pathlib.Path(__file__).resolve().parent.parent / "profile/airootfs/etc/calamares/branding/sunshine/branding.desc").read_text()
        for key in ("versionedName", "shortVersionedName"):
            line = next(l for l in text.splitlines() if l.strip().startswith(key + ":"))
            self.assertNotRegex(line, r"\d", line)
