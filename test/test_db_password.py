#!/usr/bin/env python3
"""The database password: only its hash exists, root-only, until the account is made; never in output or on a command line."""
import importlib.util, os, pathlib, pty, select, shutil, stat, subprocess, sys, tempfile, time, unittest
from unittest import mock

SRC = pathlib.Path(__file__).resolve().parent.parent
SETUP = SRC / "profile/airootfs/usr/share/sunshine/apps-setup"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


job = load("sunshineapps", SRC / "profile/airootfs/usr/lib/calamares/modules/sunshineapps/main.py")
secret = load("dbsecret", SETUP / "db-secret.py")
PASSWORD = "Tr0ub4dor & 'quotes' \\ ü"
HASH = secret.native_hash(PASSWORD)


def mode(path):
    return stat.S_IMODE(os.stat(path).st_mode)


class Base(unittest.TestCase):
    def setUp(self):
        self.t = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.t)


class Hash(unittest.TestCase):
    def test_known_value(self):          # SELECT PASSWORD('password') in MariaDB and MySQL
        self.assertEqual(secret.native_hash("password"), "*2470C0C06DEE42FD1618BB99005ADCA2EC9D1E19")

    def test_ask_refuses_empty_and_mismatch(self):
        answers = iter(["", "a", "b", "c", "c"])
        self.assertEqual(secret.ask(prompt=lambda _: next(answers)), "c")
        self.assertIsNone(secret.ask(prompt=lambda _: ""))


class HandOver(Base):
    def live(self, text=HASH + "\n"):
        p = self.t / "live"
        p.write_text(text)
        return str(p)

    def test_moves_into_a_root_only_file_and_removes_the_live_copy(self):
        live = self.live()
        self.assertTrue(job.hand_over_secret(str(self.t / "new"), ["mysql-workbench"], live))
        path = self.t / "new" / job.SECRET
        self.assertEqual((path.read_text(), mode(path), mode(path.parent)), (HASH + "\n", 0o600, 0o700))
        self.assertFalse(os.path.exists(live))

    def test_without_the_app_nothing_is_kept(self):
        live = self.live()
        self.assertFalse(job.hand_over_secret(str(self.t / "new"), ["vlc"], live))
        self.assertFalse(os.path.exists(live))
        self.assertFalse((self.t / "new" / job.SECRET).exists())

    def test_anything_but_a_hash_is_refused(self):
        self.assertFalse(job.hand_over_secret(str(self.t / "new"), ["mysql-workbench"], self.live("plaintext\n")))

    def test_no_page_no_file(self):
        self.assertFalse(job.hand_over_secret(str(self.t / "new"), ["mysql-workbench"], str(self.t / "none")))

    def test_the_app_record_and_log_stay_clean(self):
        warnings = []
        store = {"rootMountPoint": str(self.t / "new"), "packageOperations": [{"try_install": ["mysql-workbench", "mariadb"]}]}
        fake = mock.Mock()
        fake.globalstorage.value = store.get
        fake.utils.warning = warnings.append
        real = job.hand_over_secret
        live = self.live()
        with mock.patch.object(job, "libcalamares", fake), mock.patch.object(job, "read_app_selection", return_value={"platform": "arch", "sun": "sol", "moons": [], "selected": ["mysql-workbench"]}), mock.patch.object(job, "CATALOGUE", str(pathlib.Path(__file__).resolve().parent.parent / "catalogue/apps.toml")), \
             mock.patch.object(job, "prune_unselected_desktops", lambda *a: None), \
             mock.patch.object(job, "hand_over_secret", lambda r, i: real(r, i, live)):
            self.assertIsNone(job.run())
        self.assertNotIn(HASH[1:], (self.t / "new" / job.RECORD).read_text())
        self.assertEqual(warnings, [])


class Terminal(Base):
    def converse(self, answers):
        """db-secret.py on a real pseudo terminal; returns (exit status, everything the terminal showed)."""
        target = str(self.t / "secrets/db")
        pid, fd = pty.fork()
        if pid == 0:
            os.execv(sys.executable, [sys.executable, str(SETUP / "db-secret.py"), "ask", target])
        seen, answers, end = b"", list(answers), time.time() + 20
        prompts = 0
        while time.time() < end:
            if select.select([fd], [], [], 0.2)[0]:
                try:
                    data = os.read(fd, 1024)
                except OSError:
                    break
                if not data:
                    break
                seen += data
            if answers and seen.count(b": ") > prompts:
                prompts += 1
                time.sleep(0.2)
                os.write(fd, answers.pop(0).encode() + b"\n")
        return os.waitpid(pid, 0)[1] >> 8, seen.decode(errors="replace"), target

    def test_asks_without_echo_and_stores_only_the_hash(self):
        code, shown, target = self.converse(["sekret-123", "sekret-123"])
        self.assertEqual(code, 0, shown)
        self.assertNotIn("sekret-123", shown)
        self.assertEqual(pathlib.Path(target).read_text(), secret.native_hash("sekret-123") + "\n")
        self.assertEqual(mode(target), 0o600)

    def test_no_terminal_never_reads_stdin(self):
        r = subprocess.run([sys.executable, str(SETUP / "db-secret.py"), "ask", str(self.t / "s")], input="x\nx\n",
                           capture_output=True, text=True, start_new_session=True, timeout=20)
        self.assertEqual(r.returncode, 75, r.stderr)
        self.assertFalse((self.t / "s").exists())


class Setup(Base):
    def setUp(self):
        super().setUp()
        for d in ("bin", "run/systemd/system", "var/lib/mysql/mysql", "var/lib/sunshine/secrets"):
            (self.t / d).mkdir(parents=True)
        for name, body in (("systemctl", "exit 0"), ("mariadb-admin", "exit 0"), ("systemd-detect-virt", "exit 1"),
                           ("mariadb", 'echo "$#" >"$T/argc"; env >"$T/env"; cat >"$T/sql"; if [ -e "$T/fail" ]; then echo "ERROR 1064 near $(grep -o "\'\\*[0-9A-F]*\'" "$T/sql" | head -1)" >&2; exit 1; fi')):
            p = self.t / "bin" / name
            p.write_text(f"#!/bin/sh\n{body}\n")
            p.chmod(0o755)
        self.file = self.t / "var/lib/sunshine/secrets/mariadb-user"

    def run_setup(self, user="neo"):
        env = dict(os.environ, SUNSHINE_APPS_ROOT=str(self.t), T=str(self.t), PATH=f"{self.t}/bin:{os.environ['PATH']}")
        return subprocess.run(["bash", str(SETUP / "mariadb-user.sh"), "mysql-workbench", user, "/home/neo"], env=env,
                              capture_output=True, text=True, start_new_session=True, timeout=60)

    def test_uses_the_stored_hash_through_stdin_and_deletes_it(self):
        self.file.write_text(HASH + "\n")
        r = self.run_setup()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        sql = (self.t / "sql").read_text()
        self.assertIn(f"ALTER USER 'neo'@'localhost' IDENTIFIED BY PASSWORD '{HASH}';", sql)
        self.assertNotIn("unix_socket", sql)
        self.assertEqual((self.t / "argc").read_text(), "0\n")
        self.assertNotIn(HASH[1:], (self.t / "env").read_text())
        self.assertNotIn(HASH[1:], r.stdout + r.stderr)
        self.assertFalse(self.file.exists())

    def test_sql_error_keeps_the_hash_for_retry_and_hides_it(self):
        self.file.write_text(HASH + "\n")
        (self.t / "fail").touch()
        r = self.run_setup()
        self.assertEqual(r.returncode, 1)
        self.assertIn("<hidden>", r.stdout)
        self.assertNotIn(HASH[1:9], r.stdout + r.stderr)
        self.assertTrue(self.file.exists())

    def test_no_password_and_nobody_to_ask_waits_without_touching_the_database(self):
        r = self.run_setup()
        self.assertEqual(r.returncode, 75, r.stdout + r.stderr)
        self.assertFalse((self.t / "sql").exists())

    def test_during_installation_waits_and_keeps_the_hash(self):
        self.file.write_text(HASH + "\n")
        shutil.rmtree(self.t / "run")
        self.assertEqual(self.run_setup().returncode, 75)
        self.assertTrue(self.file.exists())

    def test_damaged_file_and_bad_user_name(self):
        self.file.write_text("'; DROP\n")
        self.assertEqual(self.run_setup().returncode, 75)
        self.assertFalse(self.file.exists())
        self.assertEqual(self.run_setup("a'b").returncode, 1)
        self.assertFalse((self.t / "sql").exists())


if __name__ == "__main__":
    unittest.main()


class SkipPage(unittest.TestCase):
    """research/390 item 3: with nothing to set the page is passed over in the direction of travel, and never when the direction is unknown."""
    SRC = (SRC / "pkgs/calamares/sunshinedbpass/DbPassViewStep.cpp").read_text()

    def test_direction_comes_from_the_page_shown_before(self):
        self.assertIn("m_lastStep < mine", self.SRC)
        self.assertIn("&Calamares::ViewManager::currentStepChanged", self.SRC)

    def test_unknown_direction_never_skips(self):
        self.assertIn("m_lastStep < 0 || m_lastStep == mine", self.SRC)
        self.assertIn("if ( !views )", self.SRC)

    def test_back_goes_back_and_next_goes_on_only_if_nobody_moved(self):
        self.assertIn("forward ? guard->next() : guard->back()", self.SRC)
        self.assertIn("guard->currentStepIndex() == mine", self.SRC)

    def test_only_when_nothing_is_to_be_set(self):
        self.assertRegex(self.SRC, r"if \( !m_page->needed\(\) \)\s*\{\s*skipIfNothingToSet\(\);")
