"""A support report gets posted in public: nothing personal may survive the filter."""
import os, pathlib, re, subprocess, tempfile, unittest

SCRIPT = (pathlib.Path(__file__).resolve().parent.parent / "overlay/system/usr/local/bin/sunshine-support").read_text()
CLEAN = re.search(r"^clean\(\) \{.*?^\}", SCRIPT, re.M | re.S).group(0)


def clean(text):
    with tempfile.TemporaryDirectory() as stubs:
        for name, output in (("nmcli", "Casa García 5G (2)\\nlo"), ("getent", "jane:x:1000:1000:Jane Q. Doe,,,:/home/jane:/bin/bash")):
            path = pathlib.Path(stubs, name)
            path.write_text(f"#!/bin/sh\nprintf '{output}\\n'\n")
            path.chmod(0o755)
        return subprocess.run(["bash", "-c", f"U=jane; H=janes-pc\n{CLEAN}\nclean"], input=text, capture_output=True,
                              text=True, check=True, env={**os.environ, "PATH": f"{stubs}:{os.environ['PATH']}"}).stdout


class Redaction(unittest.TestCase):
    def test_personal_data_is_removed(self):
        secrets = ["jane", "janes-pc", "Jane Q. Doe", "Casa García 5G (2)", "2a02:9130:ab:1::42", "fe80::1c2b:3cff:fe4d:5e6f",
                   "192.168.1.20", "aa:bb:cc:dd:ee:ff", "jane@example.org", "hunter2", "abcdef123456", "ghp_" + "a" * 36,
                   "3f2504e0-4f89-11d3-9a0c-0305e82c3301"]
        out = clean("""/home/jane/x on janes-pc, Jane Q. Doe joined 'Casa García 5G (2)'
inet6 2a02:9130:ab:1::42/64 and fe80::1c2b:3cff:fe4d:5e6f%wlan0, inet 192.168.1.20 aa:bb:cc:dd:ee:ff jane@example.org
password=hunter2 Authorization: Bearer abcdef123456 GH_TOKEN=ghp_""" + "a" * 36 + """
root=UUID=3f2504e0-4f89-11d3-9a0c-0305e82c3301
""")
        for secret in secrets:
            self.assertNotIn(secret, out)

    def test_what_a_helper_needs_survives(self):
        text = "12:34:56 kernel 6.15.1 pci 00:02.0 [8086:9a49] std::bad_alloc listening on ::1\n"
        self.assertEqual(clean(text), text)


if __name__ == "__main__":
    unittest.main()
