"""Unit tests for sunshine-polaris. Run: python3 -m unittest discover -s tests   (from the package folder)

Nothing here touches the real system: every path and command is redirected with SUNSHINE_POLARIS_* variables;
nft and systemctl are replaced by small fake scripts, and tor's control port by a fake server on a unix socket.
One test runs the real `nft -c` inside an unprivileged user+network namespace (`unshare -rn`) and is skipped if that is not possible.
"""
import importlib.machinery
import importlib.util
import io
import json
import os
import shutil
import socket
import stat
import subprocess
import sys
import tempfile
import threading
import unittest
from contextlib import redirect_stderr, redirect_stdout

PKG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOL = os.path.join(PKG, "bin", "sunshine-polaris")
GENMON = os.path.join(PKG, "bin", "sunshine-polaris-genmon")

FAKE_NFT = """#!/bin/sh
echo "nft $*" >> "$FAKE_LOG"
state="$FAKE_DIR/nft-table"
case "$1" in
  -c) [ -n "$FAKE_NFT_FAIL_CHECK" ] && { echo "Error: syntax" >&2; exit 1; }; exit 0 ;;
  list) [ -f "$state" ] && { cat "$state"; exit 0; } || exit 1 ;;
  delete) [ -f "$state" ] && { rm -f "$state"; exit 0; } || exit 1 ;;
  -f) cp "$2" "$state"; exit 0 ;;
esac
exit 2
"""

FAKE_SYSTEMCTL = """#!/bin/sh
echo "systemctl $*" >> "$FAKE_LOG"
case "$1" in
  is-active) [ -f "$FAKE_DIR/tor-active" ] ;;
  start) [ "$2" = "--no-block" ] && shift; touch "$FAKE_DIR/tor-active"; exit 0 ;;
  stop) rm -f "$FAKE_DIR/tor-active"; exit 0 ;;
  *) exit 0 ;;
esac
"""


def rd(path):
    with open(path) as f:
        return f.read()


def load_tool():
    loader = importlib.machinery.SourceFileLoader("sunshine_polaris", TOOL)
    spec = importlib.util.spec_from_loader("sunshine_polaris", loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


class FakeTor(threading.Thread):
    """Fake control port. progress is a list of bootstrap values answered in turn (last one repeats)."""

    def __init__(self, path, cookie, progress):
        super().__init__(daemon=True)
        self.path, self.cookie, self.progress, self.received = path, cookie, list(progress), []
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.bind(path)
        self.sock.listen(5)
        self.stop = False

    def run(self):
        self.sock.settimeout(0.2)
        while not self.stop:
            try:
                conn, _ = self.sock.accept()
            except socket.timeout:
                continue
            except OSError:
                return
            threading.Thread(target=self.handle, args=(conn,), daemon=True).start()

    def handle(self, conn):
        f = conn.makefile("rw", newline="\r\n")
        authed = False
        for line in f:
            line = line.rstrip("\r\n")
            self.received.append(line)
            if line.startswith("AUTHENTICATE"):
                authed = line.split()[1] == self.cookie.hex()
                f.write("250 OK\r\n" if authed else "515 Authentication failed\r\n")
            elif not authed:
                f.write("514 Authentication required\r\n")
            elif line.startswith("GETINFO status/bootstrap-phase"):
                p = self.progress.pop(0) if len(self.progress) > 1 else self.progress[0]
                f.write('250-status/bootstrap-phase=NOTICE BOOTSTRAP PROGRESS=%d TAG=x SUMMARY="s"\r\n250 OK\r\n' % p)
            elif line.startswith("SIGNAL"):
                f.write("250 OK\r\n")
            elif line == "QUIT":
                f.write("250 closing connection\r\n")
                f.flush()
                break
            else:
                f.write("510 Unrecognized command\r\n")
            f.flush()
        conn.close()

    def close(self):
        self.stop = True
        self.sock.close()


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="polaris-test-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        t = self.tmp
        self.share = os.path.join(t, "share")
        os.makedirs(os.path.join(self.share, "bridges"))
        shutil.copy(os.path.join(PKG, "data", "ruleset.nft.in"), self.share)
        shutil.copy(os.path.join(PKG, "data", "snowflake-bridges.txt"), os.path.join(self.share, "bridges", "snowflake.txt"))
        self.fake = os.path.join(t, "fake")
        os.makedirs(self.fake)
        for name, body in (("nft", FAKE_NFT), ("systemctl", FAKE_SYSTEMCTL)):
            p = os.path.join(self.fake, name)
            with open(p, "w") as f:
                f.write(body)
            os.chmod(p, 0o755)
        self.log = os.path.join(self.fake, "log")
        self.pt = os.path.join(t, "ptbin")
        os.makedirs(self.pt)
        self.conf = os.path.join(t, "conf")
        self.cookie = os.urandom(32)
        self.cookie_path = os.path.join(t, "cookie")
        with open(self.cookie_path, "wb") as f:
            f.write(self.cookie)
        self.sock_path = os.path.join(t, "ctl.sock")
        self.env = {
            "SUNSHINE_POLARIS_CONF_DIR": self.conf,
            "SUNSHINE_POLARIS_STATE_DIR": os.path.join(t, "run"),
            "SUNSHINE_POLARIS_VARLIB": os.path.join(t, "varlib"),
            "SUNSHINE_POLARIS_SHARE": self.share,
            "SUNSHINE_POLARIS_SKEL": os.path.join(t, "skel"),
            "SUNSHINE_POLARIS_CONTROL_SOCKET": self.sock_path,
            "SUNSHINE_POLARIS_COOKIE": self.cookie_path,
            "SUNSHINE_POLARIS_NFT": os.path.join(self.fake, "nft"),
            "SUNSHINE_POLARIS_SYSTEMCTL": os.path.join(self.fake, "systemctl"),
            "SUNSHINE_POLARIS_PT_PATH": self.pt,
            "SUNSHINE_POLARIS_POLL": "0.02",
            "SUNSHINE_POLARIS_NO_ROOT_CHECK": "1",
            "FAKE_LOG": self.log,
            "FAKE_DIR": self.fake,
        }
        saved = {k: os.environ.get(k) for k in self.env}
        os.environ.update(self.env)
        self.addCleanup(self._restore, saved)
        self.mod = load_tool()
        self.fakes = []

    def _restore(self, saved):
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        for f in self.fakes:
            f.close()

    def tor(self, progress):
        ft = FakeTor(self.sock_path, self.cookie, progress)
        ft.start()
        self.fakes.append(ft)
        return ft

    def call(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            rc = self.mod.main(list(argv))
        return rc, out.getvalue(), err.getvalue()

    def calls(self):
        try:
            return rd(self.log).splitlines()
        except FileNotFoundError:
            return []

    def pt_binary(self, name):
        p = os.path.join(self.pt, name)
        with open(p, "w") as f:
            f.write("#!/bin/sh\n")
        os.chmod(p, 0o755)
        return p


class RulesetTests(Base):
    def paths(self):
        return self.mod.Paths(), self.mod.Settings()

    def test_private_mode_rules(self):
        p, s = self.paths()
        r = self.mod.render_ruleset(p, s, "off")
        self.assertIn('meta skuid "tor" accept', r)
        self.assertIn("redirect to :9040", r)
        self.assertIn("redirect to :5353", r)
        self.assertIn("type filter hook output priority 0; policy drop;", r)
        self.assertIn("type filter hook input priority 0; policy drop;", r)
        self.assertIn("meta nfproto ipv6 drop", r)
        self.assertNotRegex("\n".join(l for l in r.splitlines() if not l.startswith("#")), r"@[A-Z_]+@")
        self.assertNotIn("192.168.0.0/16", r)
        self.assertIn("lab=off", r)

    def test_lab_lan_and_open(self):
        p, s = self.paths()
        lan = self.mod.render_ruleset(p, s, "lan")
        self.assertIn("ip daddr { 10.0.0.0/8, 172.16.0.0/12, 192.168.0.0/16, 169.254.0.0/16 } accept", lan)
        self.assertIn("ip saddr {", lan)
        self.assertIn("redirect to :9040", lan)
        # DNS redirect comes before the lan "return" so names are not leaked in lab mode
        self.assertLess(lan.index("redirect to :5353"), lan.index("ip daddr { 10.0.0.0/8"))
        op = self.mod.render_ruleset(p, s, "open")
        self.assertNotIn("redirect to :9040", op)
        self.assertIn("meta nfproto ipv4 accept", op)
        self.assertIn("meta nfproto ipv6 drop", op)

    def test_custom_lan_ranges(self):
        p, s = self.paths()
        os.makedirs(self.conf)
        with open(p.lan, "w") as f:
            f.write("# mine\n192.168.56.0/24\n10.10.0.0/16\n")
        self.assertIn("{ 192.168.56.0/24, 10.10.0.0/16 }", self.mod.render_ruleset(p, s, "lan"))
        for bad in ("8.8.8.0/24", "0.0.0.0/0", "fd00::/8", "nonsense", "172.0.0.0/4"):
            with open(p.lan, "w") as f:
                f.write(bad + "\n")
            with self.assertRaises(self.mod.Error, msg=bad):
                self.mod.render_ruleset(p, s, "lan")

    def test_tor_user_validated(self):
        os.environ["SUNSHINE_POLARIS_TOR_USER"] = 'tor"; drop #'
        self.addCleanup(os.environ.pop, "SUNSHINE_POLARIS_TOR_USER", None)
        with self.assertRaises(self.mod.Error):
            self.mod.Settings()

    @unittest.skipUnless(shutil.which("nft") and shutil.which("unshare"), "nft or unshare missing")
    def test_real_nft_check_in_user_namespace(self):
        p, s = self.paths()
        probe = subprocess.run(["unshare", "-rn", "true"], capture_output=True)
        if probe.returncode != 0:
            self.skipTest("unprivileged user+network namespaces are not available")
        for lab in ("off", "lan", "open"):
            path = os.path.join(self.tmp, "r-%s.nft" % lab)
            with open(path, "w") as f:
                f.write(self.mod.render_ruleset(p, s, lab))
            # "meta skuid tor" needs the user to exist for name resolution; use the current user's name via env would change the ruleset,
            # so substitute only for this check
            txt = rd(path).replace('"tor"', '"%s"' % os.environ.get("USER", "root"))
            with open(path, "w") as f:
                f.write(txt)
            r = subprocess.run(["unshare", "-rn", "nft", "-c", "-f", path], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, "lab=%s: %s" % (lab, r.stderr))


class CommandTests(Base):
    def test_help_and_version(self):
        r = subprocess.run([sys.executable, TOOL, "--help"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0)
        for word in ("status", "on", "off", "lab", "bridges", "newnym", "check"):
            self.assertIn(word, r.stdout)
        r = subprocess.run([sys.executable, TOOL, "bridges", "--help"], capture_output=True, text=True)
        self.assertIn("custom", r.stdout)

    def test_status_when_nothing_configured(self):
        rc, out, _ = self.call("status")
        self.assertEqual(rc, 0)
        self.assertIn("privacy-hardened, not anonymous", out)
        self.assertIn("mode (boot):  off", out)
        rc, out, _ = self.call("status", "--short")
        self.assertEqual(out.strip(), "off")

    def test_on_success(self):
        self.tor([50, 100])
        rc, out, err = self.call("on", "--timeout", "5")
        self.assertEqual(rc, 0, err)
        self.assertEqual(rd(os.path.join(self.conf, "mode")).strip(), "on")
        log = self.calls()
        self.assertTrue(any(l.startswith("nft -c -f") for l in log), log)
        self.assertLess([i for i, l in enumerate(log) if l.startswith("nft -c")][0], [i for i, l in enumerate(log) if l.startswith("nft -f")][0])
        self.assertIn("systemctl start tor.service", log)
        self.assertIn("systemctl enable sunshine-polaris.service", log)
        self.assertTrue(os.path.exists(os.path.join(self.fake, "nft-table")))
        self.assertIn("not anonymous", out)
        rc, out, _ = self.call("status", "--short")
        self.assertEqual(out.strip(), "on")

    def test_on_session_does_not_persist(self):
        self.tor([100])
        rc, _, err = self.call("on", "--session", "--timeout", "5")
        self.assertEqual(rc, 0, err)
        self.assertFalse(os.path.exists(os.path.join(self.conf, "mode")))
        self.assertFalse(any("enable" in l for l in self.calls()))

    def test_on_rolls_back_when_tor_never_ready(self):
        self.tor([10])
        rc, _, err = self.call("on", "--timeout", "1")
        self.assertEqual(rc, 1)
        self.assertIn("restored", err)
        self.assertFalse(os.path.exists(os.path.join(self.fake, "nft-table")), "table must be gone again")
        self.assertFalse(os.path.exists(os.path.join(self.conf, "mode")), "mode must not be persisted")
        rc, out, _ = self.call("status", "--short")
        self.assertEqual(out.strip(), "off")

    def test_rollback_restores_previous_table(self):
        with open(os.path.join(self.fake, "nft-table"), "w") as f:
            f.write("table inet sunshine_polaris { # previous }\n")
        self.tor([0])
        rc, _, _ = self.call("on", "--timeout", "1")
        self.assertEqual(rc, 1)
        self.assertIn("previous", rd(os.path.join(self.fake, "nft-table")))

    def test_no_rollback_keeps_kill_switch(self):
        self.tor([0])
        rc, _, err = self.call("on", "--timeout", "1", "--no-rollback")
        self.assertEqual(rc, 1)
        self.assertIn("kill switch closed", err)
        self.assertTrue(os.path.exists(os.path.join(self.fake, "nft-table")))

    def test_on_without_control_socket_rolls_back(self):
        rc, _, err = self.call("on", "--timeout", "1")
        self.assertEqual(rc, 1)
        self.assertFalse(os.path.exists(os.path.join(self.fake, "nft-table")))

    def test_invalid_ruleset_is_never_applied(self):
        os.environ["FAKE_NFT_FAIL_CHECK"] = "1"
        self.addCleanup(os.environ.pop, "FAKE_NFT_FAIL_CHECK", None)
        rc, _, err = self.call("on", "--timeout", "1")
        self.assertEqual(rc, 1)
        self.assertIn("rejected", err)
        self.assertFalse(any(l.startswith("nft -f") for l in self.calls()))

    def test_off(self):
        self.tor([100])
        self.call("on", "--timeout", "5")
        rc, out, _ = self.call("off")
        self.assertEqual(rc, 0)
        self.assertFalse(os.path.exists(os.path.join(self.fake, "nft-table")))
        self.assertEqual(rd(os.path.join(self.conf, "mode")).strip(), "off")
        self.assertIn("systemctl disable sunshine-polaris.service", self.calls())
        self.assertIn("systemctl stop tor.service", self.calls())

    def test_lab_records_when_off_and_warns(self):
        rc, out, _ = self.call("lab", "on")
        self.assertEqual(rc, 0)
        self.assertIn("LAB MODE", out)
        self.assertIn("192.168.0.0/16", out)
        self.assertEqual(rd(os.path.join(self.conf, "lab")).strip(), "lan")
        rc, out, _ = self.call("lab", "on", "--open")
        self.assertIn("without Tor", out)
        self.assertEqual(rd(os.path.join(self.conf, "lab")).strip(), "open")
        rc, out, _ = self.call("lab", "off")
        self.assertEqual(rd(os.path.join(self.conf, "lab")).strip(), "off")

    def test_lab_reapplies_when_on(self):
        self.tor([100])
        self.call("on", "--timeout", "5")
        rc, out, err = self.call("lab", "on")
        self.assertEqual(rc, 0, err)
        self.assertIn("192.168.0.0/16", rd(os.path.join(self.fake, "nft-table")))
        rc, out, _ = self.call("status", "--short")
        self.assertEqual(out.strip(), "lab")
        self.call("lab", "off")
        self.assertNotIn("192.168.0.0/16", rd(os.path.join(self.fake, "nft-table")))

    def table(self):
        return rd(os.path.join(self.fake, "nft-table"))

    def test_lab_off_closes_the_live_table_of_a_session(self):
        self.tor([100])
        self.call("on", "--session", "--timeout", "5")
        self.call("lab", "on", "--open")
        self.assertIn("meta nfproto ipv4 accept", self.table())
        rc, _, err = self.call("lab", "off", "--timeout", "5")
        self.assertEqual(rc, 0, err)
        self.assertNotIn("meta nfproto ipv4 accept", self.table())

    def test_lab_off_never_rolls_back_to_the_open_table(self):
        self.call("lab", "on", "--open")
        self.call("on", "--timeout", "1")            # open lab: tor is not started
        self.tor([10])                               # and cannot bootstrap
        rc, _, err = self.call("lab", "off", "--timeout", "1")
        self.assertEqual(rc, 1)
        self.assertIn("systemctl start tor.service", self.calls())
        self.assertNotIn("meta nfproto ipv4 accept", self.table())
        self.assertEqual(rd(os.path.join(self.conf, "lab")).strip(), "off")

    def test_lab_open_flag_only_with_on(self):
        rc, _, err = self.call("lab", "off", "--open")
        self.assertEqual(rc, 1)

    def test_blocked_state_when_tor_inactive(self):
        self.tor([100])
        self.call("on", "--timeout", "5")
        os.unlink(os.path.join(self.fake, "tor-active"))
        rc, out, _ = self.call("status", "--short")
        self.assertEqual(out.strip(), "blocked")

    def test_boot_applies_only_when_mode_on(self):
        rc, out, _ = self.call("boot")
        self.assertEqual(rc, 0)
        self.assertFalse(any(l.startswith("nft -f") for l in self.calls()))
        os.makedirs(self.conf, exist_ok=True)
        with open(os.path.join(self.conf, "mode"), "w") as f:
            f.write("on\n")
        rc, out, _ = self.call("boot")
        self.assertEqual(rc, 0)
        self.assertTrue(os.path.exists(os.path.join(self.fake, "nft-table")))
        self.assertIn("systemctl start --no-block tor.service", self.calls())

    def test_newnym(self):
        ft = self.tor([100])
        rc, out, err = self.call("newnym")
        self.assertEqual(rc, 0, err)
        self.assertIn("SIGNAL NEWNYM", ft.received)
        self.assertTrue(ft.received[0].startswith("AUTHENTICATE " + self.cookie.hex()))

    def test_newnym_without_tor(self):
        rc, _, err = self.call("newnym")
        self.assertEqual(rc, 1)
        self.assertIn("control socket", err)

    def test_requires_root_without_override(self):
        del os.environ["SUNSHINE_POLARIS_NO_ROOT_CHECK"]
        self.addCleanup(os.environ.__setitem__, "SUNSHINE_POLARIS_NO_ROOT_CHECK", "1")
        if os.geteuid() == 0:
            self.skipTest("running as root")
        rc, _, err = self.call("on")
        self.assertEqual(rc, 1)
        self.assertIn("needs root", err)

    def test_ruleset_subcommand_validates(self):
        rc, out, err = self.call("ruleset", "--lab", "lan", "--validate")
        self.assertEqual(rc, 0)
        self.assertIn("table inet sunshine_polaris", out)
        self.assertTrue(any(l.startswith("nft -c -f") for l in self.calls()))


class BridgeTests(Base):
    OBFS4 = "obfs4 192.0.2.10:443 0123456789ABCDEF0123456789ABCDEF01234567 cert=AAAA iat-mode=0\n"

    def write(self, name, text):
        p = os.path.join(self.tmp, name)
        with open(p, "w") as f:
            f.write(text)
        return p

    def dropin(self):
        return rd(os.path.join(self.conf, "torrc.d", "20-bridges.conf"))

    def test_obfs4_from_file_prefers_lyrebird(self):
        ly = self.pt_binary("lyrebird")
        self.pt_binary("obfs4proxy")
        rc, out, err = self.call("bridges", "obfs4", self.write("b.txt", "# c\nBridge " + self.OBFS4 + self.OBFS4))
        self.assertEqual(rc, 0, err)
        d = self.dropin()
        self.assertIn("UseBridges 1\n", d)
        self.assertIn("ClientTransportPlugin obfs4 exec " + ly + "\n", d)
        self.assertEqual(d.count("\nBridge obfs4 192.0.2.10:443"), 2)
        rc, out, _ = self.call("bridges")
        self.assertIn("obfs4", out)

    def test_obfs4_falls_back_to_obfs4proxy(self):
        op = self.pt_binary("obfs4proxy")
        self.call("bridges", "obfs4", self.write("b.txt", self.OBFS4))
        self.assertIn("exec " + op, self.dropin())

    def test_missing_client_names_packages(self):
        rc, _, err = self.call("bridges", "obfs4", self.write("b.txt", self.OBFS4))
        self.assertEqual(rc, 1)
        self.assertIn("lyrebird-proxy", err)
        self.assertFalse(os.path.exists(os.path.join(self.conf, "torrc.d", "20-bridges.conf")))

    def test_obfs4_without_lines_explains(self):
        self.pt_binary("lyrebird")
        rc, _, err = self.call("bridges", "obfs4")
        self.assertEqual(rc, 1)
        self.assertIn("bridges.torproject.org", err)

    def test_snowflake_uses_shipped_default_and_user_override(self):
        sf = self.pt_binary("snowflake-pt-client")
        rc, _, err = self.call("bridges", "snowflake")
        self.assertEqual(rc, 0, err)
        self.assertIn("ClientTransportPlugin snowflake exec " + sf, self.dropin())
        self.assertIn("Bridge snowflake 192.0.2.3:80", self.dropin())
        os.makedirs(os.path.join(self.conf, "bridges.d"))
        with open(os.path.join(self.conf, "bridges.d", "snowflake.txt"), "w") as f:
            f.write("snowflake 192.0.2.99:80 2B280B23E1107BB62ABFC40DDCC8824814F80A72\n")
        self.call("bridges", "snowflake")
        self.assertIn("192.0.2.99:80", self.dropin())
        self.assertNotIn("192.0.2.3", self.dropin())

    def test_webtunnel_needs_user_lines(self):
        self.pt_binary("webtunnel-client")
        rc, _, err = self.call("bridges", "webtunnel")
        self.assertEqual(rc, 1)
        rc, _, err = self.call("bridges", "webtunnel", self.write("w.txt", "webtunnel [2001:db8::1]:443 0123456789ABCDEF0123456789ABCDEF01234567 url=https://example.invalid/x ver=0.0.1\n"))
        self.assertEqual(rc, 0, err)
        self.assertIn("ClientTransportPlugin webtunnel exec", self.dropin())

    def test_wrong_transport_rejected(self):
        self.pt_binary("lyrebird")
        rc, _, err = self.call("bridges", "obfs4", self.write("w.txt", "snowflake 192.0.2.3:80 AAAA\n"))
        self.assertEqual(rc, 1)
        self.assertIn("expected a obfs4 bridge", err)

    def test_custom_mixed_and_vanilla(self):
        self.pt_binary("lyrebird")
        text = self.OBFS4 + "198.51.100.7:9001 0123456789ABCDEF0123456789ABCDEF01234567\n"
        rc, _, err = self.call("bridges", "custom", self.write("c.txt", text))
        self.assertEqual(rc, 0, err)
        d = self.dropin()
        self.assertEqual(d.count("ClientTransportPlugin"), 1)
        self.assertIn("Bridge 198.51.100.7:9001", d)

    def test_custom_rejects_injection_and_garbage(self):
        self.pt_binary("lyrebird")
        for bad in ("%include /etc/shadow\n", "SocksPort 0\n", "obfs4 notanaddress\n", "unknown 192.0.2.1:1 AA\n"):
            rc, _, err = self.call("bridges", "custom", self.write("c.txt", bad))
            self.assertEqual(rc, 1, bad)
            self.assertFalse(os.path.exists(os.path.join(self.conf, "torrc.d", "20-bridges.conf")), bad)

    def test_custom_needs_file(self):
        rc, _, err = self.call("bridges", "custom")
        self.assertEqual(rc, 1)

    def test_none_removes_dropin_and_restarts_active_tor(self):
        self.pt_binary("lyrebird")
        self.call("bridges", "obfs4", self.write("b.txt", self.OBFS4))
        with open(os.path.join(self.fake, "tor-active"), "w"):
            pass
        rc, out, _ = self.call("bridges", "none")
        self.assertEqual(rc, 0)
        self.assertFalse(os.path.exists(os.path.join(self.conf, "torrc.d", "20-bridges.conf")))
        self.assertIn("systemctl restart tor.service", self.calls())
        rc, out, _ = self.call("bridges")
        self.assertIn("bridges: none", out)

    def test_no_restart_flag(self):
        self.pt_binary("lyrebird")
        with open(os.path.join(self.fake, "tor-active"), "w"):
            pass
        self.call("bridges", "obfs4", self.write("b.txt", self.OBFS4), "--no-restart")
        self.assertNotIn("systemctl restart tor.service", self.calls())


class ShippedFileTests(Base):
    def test_genmon_output(self):
        env = dict(os.environ)
        bindir = os.path.join(self.tmp, "bin")
        os.makedirs(bindir)
        for state in ("on", "blocked", "off", "lab", "lab-open"):
            stub = os.path.join(bindir, "sunshine-polaris")
            with open(stub, "w") as f:
                f.write("#!/bin/sh\necho %s\n" % state)
            os.chmod(stub, 0o755)
            env["PATH"] = bindir + ":" + os.environ["PATH"]
            out = subprocess.run(["sh", GENMON], capture_output=True, text=True, env=env).stdout
            self.assertIn("<txt>", out)
            self.assertIn("<tool>", out)
            plain = subprocess.run(["sh", GENMON, "--text"], capture_output=True, text=True, env=env).stdout
            self.assertTrue(plain.strip())

    def test_xml_and_units_parse(self):
        import xml.dom.minidom as md
        for root, _, files in os.walk(PKG):
            for f in files:
                if f.endswith((".xml", ".menu")):
                    md.parse(os.path.join(root, f))
        unit = rd(os.path.join(PKG, "systemd", "sunshine-polaris.service"))
        self.assertIn("ExecStart=/usr/bin/sunshine-polaris boot", unit)
        self.assertNotIn("ExecStop", unit.replace("# deliberately no ExecStop", ""))

    def test_template_has_no_sunshine_secrets_and_all_placeholders_known(self):
        import re
        t = rd(os.path.join(PKG, "data", "ruleset.nft.in"))
        known = {"@TABLE@", "@TOR_USER@", "@TRANS_PORT@", "@DNS_PORT@", "@LAB@", "@NAT_LAN@", "@NAT_REDIRECT@", "@OUT_LAN@", "@OUT_OPEN@", "@IN_LAN@"}
        self.assertTrue(set(re.findall(r"@[A-Z_]+@", t)) <= known)

    def test_desktop_command_copies_skel(self):
        skel = os.path.join(self.tmp, "skel", ".config", "xfce4")
        os.makedirs(skel)
        with open(os.path.join(skel, "x.rc"), "w") as f:
            f.write("a")
        home = os.path.join(self.tmp, "home")
        os.makedirs(home)
        os.environ["HOME"] = home
        rc, out, err = self.call("desktop")
        self.assertEqual(rc, 0, err)
        self.assertTrue(os.path.exists(os.path.join(home, ".config", "xfce4", "x.rc")))
        rc, out, _ = self.call("desktop")
        self.assertIn("kept existing", out)


class HardenTests(Base):
    """`harden`: AppArmor and auditd on, a strict-capable post-quantum profile. Everything is redirected into the temp root."""

    LSM = "lsm=landlock,lockdown,yama,integrity,apparmor,bpf"

    def setUp(self):
        super().setUp()
        self.root = os.path.join(self.tmp, "root")
        os.makedirs(os.path.join(self.root, "etc/default"))
        os.makedirs(os.path.join(self.root, "boot/grub"))
        self.grub = os.path.join(self.root, "etc/default/grub")
        with open(self.grub, "w") as f:
            f.write('GRUB_TIMEOUT=5\nGRUB_CMDLINE_LINUX_DEFAULT="loglevel=6 panic=30"\nGRUB_CMDLINE_LINUX=""\n')
        with open(os.path.join(self.root, "boot/grub/grub.cfg"), "w") as f:
            f.write("old")
        for name in ("grub-mkconfig", "sunshine-crypto"):
            path = os.path.join(self.fake, name)
            with open(path, "w") as f:
                f.write('#!/bin/sh\necho "%s $*" >> "$FAKE_LOG"\n' % name)
            os.chmod(path, 0o755)
        os.environ.update({"SUNSHINE_POLARIS_ROOT": self.root, "SUNSHINE_POLARIS_CONF_DIR": os.path.join(self.root, "etc/sunshine/polaris"),
                           "SUNSHINE_POLARIS_GRUB_MKCONFIG": os.path.join(self.fake, "grub-mkconfig"),
                           "SUNSHINE_POLARIS_CRYPTO": os.path.join(self.fake, "sunshine-crypto")})
        self.addCleanup(lambda: [os.environ.pop(k, None) for k in ("SUNSHINE_POLARIS_ROOT", "SUNSHINE_POLARIS_GRUB_MKCONFIG", "SUNSHINE_POLARIS_CRYPTO")])

    def test_on_enables_apparmor_audit_and_the_crypto_profile(self):
        rc, out, err = self.call("harden", "on")
        self.assertEqual(rc, 0, err)
        self.assertIn(self.LSM, rd(self.grub))
        self.assertIn("loglevel=6 panic=30", rd(self.grub))                           # what was there stays
        calls = self.calls()
        self.assertIn("systemctl enable auditd.service apparmor.service", calls)
        self.assertIn("grub-mkconfig -o /boot/grub/grub.cfg", calls)
        self.assertIn("sunshine-crypto set strict-client", calls)
        rules = rd(os.path.join(self.root, "etc/audit/rules.d/60-sunshine-polaris.rules"))
        self.assertIn("-w /etc/shadow -p wa", rules)
        self.assertEqual(rd(os.path.join(self.root, "etc/sunshine/polaris/harden")).strip(), "on")

    def test_on_twice_changes_nothing_the_second_time(self):
        self.call("harden", "on")
        before = rd(self.grub)
        open(self.log, "w").close()
        rc, _, err = self.call("harden", "on")
        self.assertEqual(rc, 0, err)
        self.assertEqual(rd(self.grub), before)
        self.assertNotIn("grub-mkconfig -o /boot/grub/grub.cfg", self.calls())          # nothing changed: no regeneration

    def test_an_lsm_line_that_already_names_apparmor_is_left_alone(self):
        with open(self.grub, "w") as f:
            f.write('GRUB_CMDLINE_LINUX_DEFAULT="quiet lsm=landlock,apparmor"\n')
        self.call("harden", "on")
        self.assertEqual(rd(self.grub).count("lsm="), 1)
        self.assertIn("lsm=landlock,apparmor", rd(self.grub))

    def test_crypto_profile_can_be_strict_or_left_alone(self):
        self.assertEqual(self.call("harden", "on", "--crypto", "strict")[0], 0)
        self.assertIn("sunshine-crypto set strict --yes", self.calls())
        open(self.log, "w").close()
        self.call("harden", "on", "--crypto", "keep")
        self.assertFalse([c for c in self.calls() if c.startswith("sunshine-crypto")])

    def test_off_removes_the_marker_and_the_rules_and_disables_the_services(self):
        self.call("harden", "on")
        rc, _, err = self.call("harden", "off")
        self.assertEqual(rc, 0, err)
        self.assertFalse(os.path.exists(os.path.join(self.root, "etc/audit/rules.d/60-sunshine-polaris.rules")))
        self.assertFalse(os.path.exists(os.path.join(self.root, "etc/sunshine/polaris/harden")))
        self.assertIn("systemctl disable auditd.service apparmor.service", self.calls())

    def test_a_missing_grub_file_is_not_an_error(self):
        os.unlink(self.grub)
        rc, _, err = self.call("harden", "on")
        self.assertEqual(rc, 0, err)
        self.assertIn("systemctl enable auditd.service apparmor.service", self.calls())

    def test_status_reports_the_three_parts(self):
        self.call("harden", "on")
        rc, out, _ = self.call("harden", "status")
        self.assertEqual(rc, 0)
        for word in ("AppArmor", "audit", "post-quantum"):
            self.assertIn(word, out)

    def test_the_boot_unit_and_package_hook_exist(self):
        unit = rd(os.path.join(PKG, "systemd", "sunshine-polaris-harden.service"))
        self.assertIn("ConditionPathExists=/etc/sunshine/polaris/harden", unit)
        self.assertIn("harden on --crypto keep --quiet", unit)


if __name__ == "__main__":
    unittest.main()
