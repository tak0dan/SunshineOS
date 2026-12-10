"""sunshine-gaming tune: a bigger shader cache only where there is room, never over an existing choice."""
import pathlib, re, subprocess, tempfile, unittest

SCRIPT = (pathlib.Path(__file__).resolve().parent.parent / "overlay/system/usr/local/bin/sunshine-gaming").read_text()
FUNCTION = re.search(r"^shader_cache\(\) \{.*?^\}", SCRIPT, re.M | re.S).group(0)


def run(path, free):
    script = 'loc() { printf %s "$*"; }; ok() { :; }\n' + FUNCTION + '\nshader_cache "$1" "$2"'
    subprocess.run(["bash", "-c", script, "-", str(path), str(free)], check=True, capture_output=True)


class ShaderCache(unittest.TestCase):
    def test_room_decides_and_an_existing_file_stays(self):
        with tempfile.TemporaryDirectory() as d:
            f = pathlib.Path(d) / "environment.d/60.conf"
            run(f, 59)
            self.assertFalse(f.exists())
            run(f, 60)
            self.assertIn("MESA_SHADER_CACHE_MAX_SIZE=10G\n", f.read_text())
            f.write_text("MESA_SHADER_CACHE_MAX_SIZE=2G\n")
            run(f, 500)
            self.assertEqual(f.read_text(), "MESA_SHADER_CACHE_MAX_SIZE=2G\n")


if __name__ == "__main__":
    unittest.main()
