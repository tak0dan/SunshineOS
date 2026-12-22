"""sunshine-pacnew review: nano/GUI merge on a real terminal, never vim or the file-list pipe."""
import os
import pty
import select
import shutil
import signal
import tempfile
import time
import unittest
from pathlib import Path

from stubs import BIN, put, stub

SCRIPT = BIN / "sunshine-pacnew"
TEXT = SCRIPT.read_text()


def functions():
    start = TEXT.index("display_vars() {")
    end = TEXT.index("case \"${1:-list}\" in")
    return TEXT[start:end]


def review():
    start = TEXT.index("  review)\n") + len("  review)\n")
    end = TEXT.index("  *) sed -n 2,9p", start)
    body = "\n".join(line[4:] if line.startswith("    ") else line
                    for line in TEXT[start:end].rstrip().removesuffix(" ;;").splitlines())
    return "review() {\n" + body + "\n}\n"


def pty_run(script, env, keys, wait=6.0):
    pid, fd = pty.fork()
    if pid == 0:
        os.execvpe("bash", ["bash", "-c", script], env)
    out = b""
    t0 = time.time()
    key_at = 0.25
    sent = 0
    while time.time() - t0 < wait:
        r, _, _ = select.select([fd], [], [], 0.05)
        if r:
            try:
                chunk = os.read(fd, 4096)
            except OSError:
                break
            if not chunk:
                break
            out += chunk
        if sent < len(keys) and time.time() - t0 > key_at + sent * 0.35:
            os.write(fd, keys[sent].encode())
            sent += 1
    status = None
    for _ in range(20):
        try:
            done, st = os.waitpid(pid, os.WNOHANG)
        except ChildProcessError:
            break
        if done:
            status = st
            break
        time.sleep(0.05)
    if status is None:
        try:
            os.kill(pid, 9)
            _, status = os.waitpid(pid, 0)
        except (ProcessLookupError, ChildProcessError):
            status = -1
    os.close(fd)
    return out.decode(errors="replace"), status


class PacnewMerge(unittest.TestCase):
    def no_vim(self):
        self.assertNotIn("vimdiff", TEXT)
        self.assertNotRegex(TEXT, r"(?:^|[^\w-])(?:vim|vi|nvi|elvis)\s+[\"'$]",
                            "sunshine-pacnew still launches a vim-like editor")

    def test_no_vim_and_tty_bound_merge(self):
        self.no_vim()
        self.assertIn('nano -w "$tmp" <&3 >&4 2>&4', TEXT)
        self.assertIn("exec 3</dev/tty && exec 4<>/dev/tty", TEXT)
        self.assertIn("read -r a <&3", TEXT)
        self.assertIn("unset TMOUT", TEXT)

    @unittest.skipUnless(shutil.which("nano"), "nano not installed")
    def test_real_nano_exits_with_ctrl_x_and_ctrl_c_kills_the_question(self):
        with tempfile.TemporaryDirectory() as d:
            pre, env = self.harness(d)
            os.unlink(Path(d, "bin/nano"))
            env["TERM"] = "xterm"
            out, status = pty_run(pre + "\nreview\n", env, ["m\n", "\n", "\x18"], wait=5.0)
            self.assertEqual(os.waitstatus_to_exitcode(status), 0, out[-500:])
            self.assertIn("no changes made", out)
            cur = Path(d, "etc/my.cnf.d/server.cnf")
            self.assertEqual(cur.read_text(), "[mysqld]\nold=1\n")
            self.assertTrue(Path(str(cur) + ".pacnew").exists())
        with tempfile.TemporaryDirectory() as d:
            pre, env = self.harness(d)
            out, status = pty_run(pre + "\nreview\n", env, "\x03", wait=3.0)
            self.assertEqual(os.waitstatus_to_exitcode(status), -signal.SIGINT, out[-300:])
            self.assertTrue(Path(d, "etc/my.cnf.d/server.cnf.pacnew").exists())

    def harness(self, d):
        put(Path(d, "etc/my.cnf.d/server.cnf"), "[mysqld]\nold=1\n")
        put(Path(d, "etc/my.cnf.d/server.cnf.pacnew"), "[mariadb-13.1]\nnew=1\n")
        stub(d, "nano", 'echo "NANO_TTY=$([ -t 0 ] && echo yes || echo no)" >> ' + f"{d}/calls\n"
                       'echo "$*" >> ' + f"{d}/calls\n"
                       '[ -z "${NANO_FAIL:-}" ] || exit 130\n'
                       '[ -n "${NANO_KEEP:-}" ] || sed -i "/^<<<<<<< yours$/d;/^=======$/d;/^>>>>>>> new$/d" "$2"\n'
                       'printf "\\nmerged=yes\\n" >> "$2"\n')
        stub(d, "meld", 'echo "MELD_TTY=$([ -t 0 ] && echo yes || echo no)" >> ' + f"{d}/calls\n"
                        'echo "$*" >> ' + f"{d}/calls\n"
                        'printf "\\n gui-merged\\n" >> "$1"\n')
        stub(d, "kdiff3", "exit 1")
        stub(d, "pgrep", "exit 1")
        never = next(line for line in TEXT.splitlines() if line.startswith("NEVER="))
        pre = (f'files() {{ printf "%s\\n" "{d}/etc/my.cnf.d/server.cnf.pacnew"; }}\n'
               'sec() { echo "SEC $*"; }; ok() { echo "OK $*"; }; bad() { echo "BAD $*"; }\n'
               'loc() { printf "%s" "$*"; }; Y=; G=; R=; B=; N=; REAL_USER=\n'
               + never + "\norig_of() { local f=$1; echo \"${f%.pacnew}\"; }\n" + functions() + "\n" + review())
        env = {k: v for k, v in os.environ.items() if k not in ("DISPLAY", "WAYLAND_DISPLAY")}
        env.update({"PATH": f"{d}/bin:/usr/bin:/bin", "LANG": "C",
                    "TMOUT": "1", "NANO_FAIL": os.environ.get("NANO_FAIL", "")})
        return pre, env

    def test_m_opens_nano_on_a_real_tty_and_applies_the_merge(self):
        with tempfile.TemporaryDirectory() as d:
            pre, env = self.harness(d)
            out, _ = pty_run(pre + "\nreview\n", env, ["m\n", "\n"])
            self.assertIn("NANO_TTY=yes", Path(d, "calls").read_text(), out)
            self.assertNotIn("Input is not from a terminal", out)
            cur = Path(d, "etc/my.cnf.d/server.cnf")
            self.assertIn("merged=yes", cur.read_text())
            self.assertIn("old=1", Path(str(cur) + ".sunshine-old").read_text())
            self.assertFalse(Path(str(cur) + ".pacnew").exists())

    def test_gui_merge_does_not_also_open_nano(self):
        with tempfile.TemporaryDirectory() as d:
            pre, env = self.harness(d)
            env["DISPLAY"] = ":0"
            out, _ = pty_run(pre + "\nreview\n", env, "m\n")
            calls = Path(d, "calls").read_text()
            self.assertIn("MELD_TTY=no", calls, out)
            self.assertNotIn("NANO_TTY=", calls, out)
            cur = Path(d, "etc/my.cnf.d/server.cnf")
            self.assertIn("gui-merged", cur.read_text())
            self.assertFalse(Path(str(cur) + ".pacnew").exists())

    def test_canceled_merge_changes_nothing(self):
        with tempfile.TemporaryDirectory() as d:
            pre, env = self.harness(d)
            env["NANO_FAIL"] = "1"
            out, _ = pty_run(pre + "\nreview\n", env, ["m\n", "\n"])
            self.assertIn("no changes made", out)
            cur = Path(d, "etc/my.cnf.d/server.cnf")
            self.assertEqual(cur.read_text(), "[mysqld]\nold=1\n")
            self.assertTrue(Path(str(cur) + ".pacnew").exists())
            self.assertFalse(Path(str(cur) + ".sunshine-old").exists())

    def test_leftover_markers_are_never_saved(self):
        with tempfile.TemporaryDirectory() as d:
            pre, env = self.harness(d)
            env["NANO_KEEP"] = "1"
            out, _ = pty_run(pre + "\nreview\n", env, ["m\n", "\n"])
            self.assertIn("markers are still in the file", out)
            self.assertEqual(Path(d, "etc/my.cnf.d/server.cnf").read_text(), "[mysqld]\nold=1\n")
            self.assertTrue(Path(d, "etc/my.cnf.d/server.cnf.pacnew").exists())

    def test_keep_and_take_new_still_work(self):
        with tempfile.TemporaryDirectory() as d:
            pre, env = self.harness(d)
            out, _ = pty_run(pre + "\nreview\n", env, "k\n")
            self.assertIn("kept", out)
            self.assertEqual(Path(d, "etc/my.cnf.d/server.cnf").read_text(), "[mysqld]\nold=1\n")
            self.assertFalse(Path(d, "etc/my.cnf.d/server.cnf.pacnew").exists())
        with tempfile.TemporaryDirectory() as d:
            pre, env = self.harness(d)
            out, _ = pty_run(pre + "\nreview\n", env, "n\n")
            self.assertIn("replaced", out)
            self.assertIn("new=1", Path(d, "etc/my.cnf.d/server.cnf").read_text())
            self.assertFalse(Path(d, "etc/my.cnf.d/server.cnf.pacnew").exists())


if __name__ == "__main__":
    unittest.main()
