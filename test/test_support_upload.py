"""sunshine-support --upload / --forum: nothing leaves the computer without a typed yes; redaction runs again before sending."""
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = (Path(__file__).resolve().parent.parent / "overlay/system/usr/local/bin/sunshine-support").read_text()


def block(name):
    return re.search(rf"^{name}\(\) \{{.*?^\}}", SCRIPT, re.M | re.S).group(0)


class Upload(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.d = Path(self.tmp.name)
        (self.d / "bin").mkdir()
        self.report = self.d / "report.txt"
        self.report.write_text("".join(f"line {i}\n" for i in range(60)) + "owner jane at 10.1.2.3\n")
        self.sent = self.d / "sent"
        self.stub("curl", f'cat "${{@: -1}}" >/dev/null; for a; do case $a in @*) cat "${{a#@}}" > {self.sent};; esac; done; echo https://paste.example/abc')
        self.stub("getent", "echo jane:x:1:1:Jane:/home/jane:/bin/sh")
        self.stub("nmcli", "true")
        self.conf = self.d / "tools.conf"

    def stub(self, name, body):
        p = self.d / "bin" / name
        p.write_text("#!/bin/sh\n" + body + "\n")
        p.chmod(0o755)

    def call(self, fn, answer=None, url="https://paste.example/api", extra=""):
        self.conf.write_text(f"support_paste_url={url}\n" if url else "")
        tty = self.d / "tty"
        tty.write_text(f"{answer}\n" if answer is not None else "")
        script = f"""U=jane; H=pc
SUN_CONF_SYS={self.conf}; SUN_CONF_USER=/nonexistent
sun_conf() {{ v=$(sed -n "s/^$1=//p" "$SUN_CONF_SYS" | tail -1); printf '%s' "${{v:-$2}}"; }}
loc() {{ printf '%s' "$*"; }}
{block("clean")}
{block("consent")}
{block("upload")}
{block("forum")}
{fn} {self.report}"""
        return subprocess.run(["bash", "-c", script], capture_output=True, text=True,
                              env={"PATH": f"{self.d}/bin:/usr/bin:/bin", "SUNSHINE_SUPPORT_TTY": str(tty), "HOME": str(self.d)})

    def test_yes_sends_the_cleaned_report_and_prints_the_link(self):
        r = self.call("upload", "y")
        self.assertIn("https://paste.example/abc", r.stdout)
        sent = self.sent.read_text()
        self.assertIn("line 59", sent)
        self.assertNotIn("10.1.2.3", sent)      # cleaned again right before sending
        self.assertNotIn("jane", sent)

    def test_the_default_is_no(self):
        for answer in ("", "n", "yes please", None):
            r = self.call("upload", answer)
            self.assertNotEqual(r.returncode, 0)
            self.assertFalse(self.sent.exists(), answer)

    def test_no_host_configured_uploads_nothing(self):
        r = self.call("upload", "y", url="")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("support_paste_url", r.stdout + r.stderr)
        self.assertFalse(self.sent.exists())

    def test_plain_http_is_refused(self):
        r = self.call("upload", "y", url="http://paste.example/api")
        self.assertNotEqual(r.returncode, 0)
        self.assertFalse(self.sent.exists())

    def test_preview_shows_40_lines_and_the_size(self):
        r = self.call("upload", "n")
        self.assertIn("line 39", r.stdout)
        self.assertNotIn("line 41", r.stdout)
        self.assertRegex(r.stdout, r"\d+ lines")

    def test_curl_failure_is_reported(self):
        self.stub("curl", "exit 22")
        r = self.call("upload", "y")
        self.assertNotEqual(r.returncode, 0)

    def test_forum_mode_is_a_fenced_block_and_sends_nothing(self):
        r = self.call("forum")
        self.assertTrue(r.stdout.startswith("```"))
        self.assertTrue(r.stdout.rstrip().endswith("```"))
        self.assertFalse(self.sent.exists())


if __name__ == "__main__":
    unittest.main()
