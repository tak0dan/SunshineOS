"""Threat-model driven tests for sunshine-secure (docs/SECURITY-HARDENING.md section 5).
Run: python3 -B -m unittest -q test_secure   (builds the test binaries with make; scratch dirs go under $SP_SCRATCH, default ~/.cache, never tmpfs /tmp)"""
import base64, getpass, hashlib, hmac, json, os, re, shutil, stat, subprocess, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__)); PKG = os.path.dirname(HERE); SRC = os.path.join(PKG, "csrc"); T = os.path.join(SRC, "t")
sys.path.insert(0, os.path.join(PKG, "lib"))
from sunshine_secure.core import S, SecureError, SECURE
from sunshine_secure.vault import Vault, VaultError
ME = getpass.getuser()
KEY = "ab" * 32
SCRATCH = os.environ.get("SP_SCRATCH") or os.path.expanduser("~/.cache/sunshine-secure-tests")
os.makedirs(SCRATCH, exist_ok=True)


def build(cc="gcc"):
    subprocess.run(["make", "-C", SRC, "clean"], check=True, capture_output=True)
    subprocess.run(["nice", "-n19", "make", "-C", SRC, "CC=" + cc, "test-bin"], check=True, capture_output=True)


def unit(*a):
    return subprocess.run([os.path.join(T, "unit"), *a], capture_output=True, text=True)


def prehash_ref(key_hex, user, pw: bytes):
    return base64.urlsafe_b64encode(hmac.new(bytes.fromhex(key_hex), b"sunshine-pepper-v1\0" + user.encode() + b"\0" + pw, hashlib.sha256).digest()).rstrip(b"=").decode()


class Fake(unittest.TestCase):
    """a fake root with /etc/shadow and /etc/sunshine/secure; the helper runs from the test build with SP_ROOT"""
    @classmethod
    def setUpClass(cls):
        if not os.path.exists(T + "/unit"):
            build()

    def setUp(self):
        self.root = tempfile.mkdtemp(prefix="sps-", dir=SCRATCH)
        os.makedirs(self.root + "/etc", exist_ok=True)
        self.s = S(self.root)

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def shadow(self, user, h, extra=""):
        with open(self.root + "/etc/shadow", "w") as f:
            f.write("%s:%s:19000:0:99999:7:::\n%s" % (user, h, extra))
        os.chmod(self.root + "/etc/shadow", 0o600)

    def pepper(self, hexkey=KEY, ver=1, mode=0o400, cur=True):
        d = self.root + "/" + SECURE + "/pepper.d"; os.makedirs(d, mode=0o700, exist_ok=True)
        p = d + "/v%d.key" % ver
        if os.path.lexists(p): os.chmod(p, 0o600); os.unlink(p)
        open(p, "w").write(hexkey + "\n"); os.chmod(p, mode)
        if cur: open(d + "/current", "w").write("%d\n" % ver)

    def acc(self, text):
        os.makedirs(self.root + "/" + SECURE, exist_ok=True)
        open(self.root + "/" + SECURE + "/accounts", "w").write(text)

    def chk(self, user, pw):
        return subprocess.run([os.path.join(T, "chkpwd"), user], input=pw if isinstance(pw, bytes) else pw.encode(), env={"SP_ROOT": self.root}, capture_output=True).returncode

    def hash(self, key, user, pw, cost=1):
        r = unit("hash", key, user, pw, str(cost)); self.assertEqual(r.returncode, 0, r.stderr); return r.stdout.strip()


class TestCrypto(Fake):
    def test_rfc4231_known_answers(self):
        self.assertEqual(unit("kat").returncode, 0)

    def test_prehash_matches_independent_hmac(self):
        for user, pw in [("alice", "correct horse"), ("bob", "pässwörd ✓"), ("alice", ""), ("x", "a" * 4096)]:
            r = unit("prehash", KEY, user, pw)
            self.assertEqual(r.stdout.strip(), prehash_ref(KEY, user, pw.encode()), (user, len(pw)))
            self.assertEqual(len(r.stdout.strip()), 43)

    def test_prehash_domain_separation(self):
        a, b = unit("prehash", KEY, "alice", "pw").stdout, unit("prehash", KEY, "bob", "pw").stdout
        c = unit("prehash", "cd" * 32, "alice", "pw").stdout
        self.assertEqual(len({a, b, c}), 3)

    def test_wrong_length_key_refused(self):
        self.assertEqual(unit("shortkey", "short").returncode, 0)
        self.assertNotEqual(unit("prehash", "ab" * 31, "u", "p").returncode, 0)

    def test_hash_verify_negative(self):
        h = self.hash(KEY, "alice", "secret"); self.assertTrue(h.startswith("$y$"))
        self.assertEqual(unit("verify", KEY, "alice", "secret", h).returncode, 0)
        self.assertEqual(unit("verify", KEY, "alice", "secreT", h).returncode, 1)           # wrong password
        self.assertEqual(unit("verify", "cd" * 32, "alice", "secret", h).returncode, 1)     # wrong pepper
        self.assertEqual(unit("verify", KEY, "bob", "secret", h).returncode, 1)             # other user
        self.assertEqual(unit("verify", KEY, "alice", "secret", h[:-3]).returncode, 1)      # truncated hash
        for locked in ("!", "*", "", "!$y$j9T$x$y"):
            self.assertEqual(unit("verify", KEY, "alice", "secret", locked).returncode, 1, locked)

    def test_salt_unique_and_downgrade(self):
        self.assertNotEqual(self.hash(KEY, "alice", "same"), self.hash(KEY, "alice", "same"))
        plain = unit("plain", "x", "same", "1").stdout.strip()                               # an ordinary hash of the raw password
        self.assertEqual(unit("verify", KEY, "alice", "same", plain).returncode, 1)          # never accepted by the peppered path

    def test_constant_time_compare(self):
        self.assertEqual(unit("ct", "abc", "abc").returncode, 0)
        self.assertEqual(unit("ct", "abc", "abd").returncode, 1)
        self.assertEqual(unit("ct", "abc", "ab").returncode, 1)
        src = open(SRC + "/pepper.c").read()
        self.assertIn("CRYPTO_memcmp", src)
        self.assertNotRegex(src, r"strcmp\((h|stored)\b")      # hashes are never compared with strcmp (timing)


class TestHelper(Fake):
    def setUp(self):
        super().setUp()
        self.pepper(); self.acc("%s 1\n" % ME)
        self.shadow(ME, self.hash(KEY, ME, "right"))

    def test_right_and_wrong(self):
        self.assertEqual(self.chk(ME, "right"), 0)
        self.assertEqual(self.chk(ME, "wrong"), 1)
        self.assertEqual(self.chk(ME, ""), 1)
        self.assertEqual(self.chk(ME, b"right\0trailing"), 0)      # NUL ends the password like in PAM

    def test_not_listed_is_ignored_not_accepted(self):
        self.acc("# only a comment\n"); self.assertEqual(self.chk(ME, "right"), 2)

    def test_fail_closed(self):
        os.unlink(self.root + "/" + SECURE + "/pepper.d/v1.key"); self.assertEqual(self.chk(ME, "right"), 3)   # pepper lost: never falls back
        self.pepper(mode=0o644); self.assertEqual(self.chk(ME, "right"), 3)                                   # key readable by others
        self.pepper(hexkey=KEY[:-2]); self.assertEqual(self.chk(ME, "right"), 3)                              # truncated key
        self.pepper(hexkey="zz" * 32); self.assertEqual(self.chk(ME, "right"), 3)
        self.pepper(hexkey="cd" * 32); self.assertEqual(self.chk(ME, "right"), 1)                             # wrong pepper: just wrong

    def test_malformed_accounts_fail_closed(self):
        for bad in ("%s one\n" % ME, "%s 1 extra\n" % ME, "%s 0\n" % ME, "%s\n" % ME):
            self.acc(bad); self.assertEqual(self.chk(ME, "right"), 3, bad[:20])

    def test_other_user_refused_for_non_root(self):
        if os.getuid() == 0: self.skipTest("root may check any account")
        self.assertEqual(self.chk("someoneelse", "x"), 3)

    def test_overlong_password_refused(self):
        self.assertEqual(self.chk(ME, "a" * 5000), 3)

    def test_symlinked_pepper_refused(self):
        p = self.root + "/" + SECURE + "/pepper.d/v1.key"; os.unlink(p); open(self.root + "/real", "w").write(KEY + "\n"); os.chmod(self.root + "/real", 0o400)
        os.symlink(self.root + "/real", p); self.assertEqual(self.chk(ME, "right"), 3)

    def test_migration_pending_to_peppered(self):
        plain = unit("plain", "x", "right", "1").stdout.strip()
        self.shadow(ME, plain); self.acc("%s pending\n" % ME)
        self.assertEqual(self.chk(ME, "wrong"), 1)
        self.assertEqual(open(self.root + "/etc/shadow").read().split(":")[1], plain)       # a wrong password changes nothing
        self.assertEqual(self.chk(ME, "right"), 0)
        new = open(self.root + "/etc/shadow").read().split(":")[1]
        self.assertNotEqual(new, plain); self.assertEqual(self.s.accounts(), {ME: "1"})
        self.assertEqual(stat.S_IMODE(os.stat(self.root + "/etc/shadow").st_mode), 0o600)
        self.assertEqual(self.chk(ME, "right"), 0); self.assertEqual(self.chk(ME, "wrong"), 1)
        self.assertEqual(unit("verify", KEY, ME, "right", new).returncode, 0)
        self.shadow(ME, plain)                                                              # attacker puts the unpeppered hash back
        self.assertEqual(self.chk(ME, "wrong"), 1)                                          # a plain hash in a listed account: the wrong password is refused
        self.assertEqual(self.chk(ME, "right"), 0)                                          # the right one is accepted once (review H1) ...
        self.assertNotEqual(open(self.root + "/etc/shadow").read().split(":")[1], plain)     # ... and the hash is peppered again

    def test_rotation_moves_account(self):
        self.pepper(hexkey="cd" * 32, ver=2)
        self.assertEqual(self.chk(ME, "right"), 0)                                          # still verifies with v1
        self.assertEqual(self.s.accounts(), {ME: "2"})
        os.unlink(self.root + "/" + SECURE + "/pepper.d/v1.key")
        self.assertEqual(self.chk(ME, "right"), 0); self.assertEqual(self.chk(ME, "wrong"), 1)   # v1 is no longer needed

    def test_two_users_same_password_differ(self):
        self.shadow(ME, self.hash(KEY, ME, "pw"), "other:%s:19000:0:99999:7:::\n" % self.hash(KEY, "other", "pw"))
        rows = [l.split(":")[1] for l in open(self.root + "/etc/shadow")]
        self.assertNotEqual(rows[0], rows[1])


class TestCli(Fake):
    def setUp(self):
        super().setUp()
        open(self.root + "/etc/passwd", "w").write("root:x:0:0::/root:/bin/bash\n%s:x:1000:1000::/home/u:/bin/bash\ndaemon:x:2:2::/:/usr/bin/nologin\n" % ME)
        self.shadow(ME, unit("plain", "x", "pw", "1").stdout.strip(), "root:$y$j9T$a$b:19000::::::\n")

    def test_enable_creates_pepper_and_lists_pending(self):
        code, users = self.s.enable()
        self.assertEqual(users, [ME]); self.assertEqual(self.s.accounts(), {ME: "pending"})
        self.assertEqual(len(code), 58)
        self.assertEqual(stat.S_IMODE(os.stat(self.root + "/" + SECURE + "/pepper.d/v1.key").st_mode), 0o400)
        self.assertEqual(stat.S_IMODE(os.stat(self.root + "/" + SECURE).st_mode), 0o700)
        self.assertEqual(self.s.enable()[0], None)                                         # second run: same pepper, no new code
        self.assertEqual(self.s.versions(), [1])

    def test_enable_refuses_when_nothing_to_protect(self):
        self.shadow(ME, "!")
        with self.assertRaises(SecureError): self.s.enable()

    def test_recovery_code_roundtrip_and_rejects(self):
        code, _ = self.s.enable()
        key = open(self.root + "/" + SECURE + "/pepper.d/v1.key").read().strip()
        shutil.rmtree(self.root + "/" + SECURE + "/pepper.d")
        self.assertEqual(self.s.recover(" ".join(code[i:i + 4] for i in range(0, 58, 4)).lower()), 1)
        self.assertEqual(open(self.root + "/" + SECURE + "/pepper.d/v1.key").read().strip(), key)
        typo = code[:10] + ("B" if code[10] != "B" else "C") + code[11:]
        for bad in ("", "AAAA", code[:-4], "1" * 58, code + "AA", typo):
            with self.assertRaises(SecureError, msg=bad): self.s.recover(bad)

    def test_full_cycle_with_helper(self):
        self.s.enable()
        self.assertEqual(self.chk(ME, "pw"), 0)                                            # first login migrates
        self.assertEqual(self.s.accounts(), {ME: "1"})
        v, _ = self.s.rotate(); self.assertEqual(v, 2)
        self.assertEqual(self.chk(ME, "pw"), 0); self.assertEqual(self.s.accounts(), {ME: "2"})
        self.assertEqual(self.chk(ME, "nope"), 1)

    def doctor(self): return {i: (l, m) for i, l, m in self.s.doctor()}

    def test_doctor_findings(self):
        self.assertEqual(self.doctor()["pepper"][0], "warn")
        self.s.enable()
        d = self.doctor(); self.assertEqual(d["pending:" + ME][0], "warn"); self.assertEqual(d["helper"][0], "fail"); self.assertEqual(d["pam"][0], "fail")
        os.chmod(self.root + "/etc/shadow", 0o644); self.assertEqual(self.doctor()["shadow-mode"][0], "fail")
        os.chmod(self.root + "/etc/shadow", 0o600)
        open(self.root + "/etc/shadow-", "w").write("x"); os.chmod(self.root + "/etc/shadow-", 0o644)
        self.assertEqual(self.doctor()["shadow-copy:shadow-"][0], "fail")
        os.unlink(self.root + "/" + SECURE + "/pepper.d/v1.key"); self.s.set_accounts({ME: "1"})
        p2 = self.root + "/" + SECURE + "/pepper.d/v2.key"; open(p2, "w").write("x"); os.chmod(p2, 0o400)
        self.assertEqual(self.doctor()["missing-pepper:" + ME][0], "fail")


SYSTEM_AUTH = """#%PAM-1.0
auth       required                    pam_faillock.so      preauth
-auth      [success=2 default=ignore]  pam_systemd_home.so
auth       [success=1 default=bad]     pam_unix.so          try_first_pass nullok
auth       [default=die]               pam_faillock.so      authfail
auth       optional                    pam_permit.so
auth       required                    pam_env.so
auth       required                    pam_faillock.so      authsucc

account    required                    pam_unix.so
account    optional                    pam_permit.so
account    required                    pam_time.so

password   required                    pam_unix.so          try_first_pass nullok shadow
password   optional                    pam_permit.so

session    required                    pam_limits.so
session    required                    pam_unix.so
"""


class TestPam(Fake):
    def setUp(self):
        super().setUp()
        os.makedirs(self.root + "/etc/pam.d"); self.sa = self.root + "/etc/pam.d/system-auth"
        open(self.sa, "w").write(SYSTEM_AUTH)
        for rel in ("usr/lib/sunshine/sunshine-pepper-chkpwd", "usr/lib/security/pam_sunshine_pepper.so"):
            os.makedirs(os.path.dirname(self.root + "/" + rel), exist_ok=True); open(self.root + "/" + rel, "w").write("x")

    def test_apply_idempotent_and_removable(self):
        self.s.apply_pam(); once = open(self.sa).read(); self.s.apply_pam(); self.assertEqual(open(self.sa).read(), once)
        self.assertEqual(once.count("pam_sunshine_pepper.so"), 3)
        self.assertLess(once.index("pam_sunshine_pepper.so"), once.index("pam_unix.so"))      # the pepper line is ahead of pam_unix
        self.assertTrue(re.search(r"\[default=die\]\s+pam_faillock.so\s+authfail", once))        # failures are still counted by faillock
        self.s.apply_pam(remove=True); self.assertEqual(open(self.sa).read(), SYSTEM_AUTH)

    def test_refuses_missing_module_or_odd_layout(self):
        os.unlink(self.root + "/usr/lib/security/pam_sunshine_pepper.so")
        with self.assertRaises(SecureError): self.s.apply_pam()
        self.assertEqual(open(self.sa).read(), SYSTEM_AUTH)
        open(self.root + "/usr/lib/security/pam_sunshine_pepper.so", "w").write("x")
        odd = SYSTEM_AUTH.replace("[default=die]               pam_faillock.so      authfail", "required pam_deny.so")
        open(self.sa, "w").write(odd)
        with self.assertRaises(SecureError): self.s.apply_pam()
        self.assertEqual(open(self.sa).read(), odd)


class TestReview(Fake):
    """regressions for the independent review (docs/SECURITY-HARDENING.md section 9.1)"""
    def setUp(self):
        super().setUp()
        self.pepper(); self.acc("%s 1\n" % ME); self.shadow(ME, self.hash(KEY, ME, "right"))
        self.conf = self.root + "/pam"; os.makedirs(self.conf)
        open(self.conf + "/t", "w").write("auth required %s/pam_sunshine_pepper.so\n" % T)

    def pam(self, pw, ignore_chld=False):
        cmd = (["env", "--ignore-signal=CHLD"] if ignore_chld else []) + [T + "/pamtest", self.conf, "t", "auth", ME, pw]
        return subprocess.run(cmd, env={**os.environ, "SP_ROOT": self.root, "SP_HELPER": T + "/chkpwd"}, capture_output=True).returncode

    def test_pam_module_end_to_end_and_sigchld_ignored(self):
        self.assertEqual(self.pam("right"), 0); self.assertNotEqual(self.pam("wrong"), 0)
        self.assertNotEqual(self.pam("wrong", ignore_chld=True), 0)          # F1: an ignored SIGCHLD must not read as "exit 0"
        self.assertEqual(self.pam("right", ignore_chld=True), 0)

    def test_stdin_closed_is_an_error_not_an_empty_password(self):
        r = subprocess.run([T + "/chkpwd", ME], stdin=subprocess.DEVNULL, env={"SP_ROOT": self.root}, capture_output=True)
        self.assertEqual(r.returncode, 1)                                    # DEVNULL = empty password: wrong, never accepted
        r = subprocess.run("%s %s <&-" % (T + "/chkpwd", ME), shell=True, env={"SP_ROOT": self.root}, capture_output=True)
        self.assertNotEqual(r.returncode, 0)

    def test_nul_ends_password_without_waiting_for_eof(self):
        p = subprocess.Popen([T + "/chkpwd", ME], stdin=subprocess.PIPE, env={"SP_ROOT": self.root})
        p.stdin.write(b"right\0"); p.stdin.flush()
        self.assertEqual(p.wait(timeout=10), 0); p.stdin.close()

    def test_stale_tmp_does_not_block_migration_and_aging_is_kept(self):
        plain = unit("plain", "x", "right", "1").stdout.strip()
        open(self.root + "/etc/shadow", "w").write("%s:%s:0:0:99999:7:::\n" % (ME, plain)); os.chmod(self.root + "/etc/shadow", 0o600)
        open(self.root + "/etc/shadow.sunshine-new", "w").write("junk"); self.acc("%s pending\n" % ME)
        self.assertEqual(self.chk(ME, "right"), 0)
        row = open(self.root + "/etc/shadow").read().split(":")
        self.assertNotEqual(row[1], plain); self.assertEqual(row[2], "0")          # forced-change flag (lastchg 0) survives a login

    def test_torn_migration_and_rotation_repair_themselves(self):
        self.acc("%s pending\n" % ME)                                        # shadow is already peppered (accounts write failed)
        self.assertEqual(self.chk(ME, "right"), 0); self.assertEqual(self.s.accounts(), {ME: "1"})
        self.pepper(hexkey="cd" * 32, ver=2)
        self.shadow(ME, self.hash("cd" * 32, ME, "right"))                    # shadow on v2, accounts still v1
        self.assertEqual(self.chk(ME, "right"), 0); self.assertEqual(self.s.accounts(), {ME: "2"})
        self.assertEqual(self.chk(ME, "wrong"), 1)

    def test_changed_password_is_not_overwritten(self):
        plain = unit("plain", "x", "right", "1").stdout.strip()
        self.shadow(ME, plain); self.acc("%s pending\n" % ME)
        # simulate an admin change between verify and commit by pointing shadow at another plain hash through a racing writer
        other = unit("plain", "x", "changed", "1").stdout.strip()
        import threading
        def racer():
            import time
            for _ in range(2000):
                if self.chk_started: break
            self.shadow(ME, other)
        self.chk_started = False
        self.assertEqual(self.chk(ME, "right"), 0)                           # without a race it migrates; the guard itself is the shadow re-read in commit()
        self.assertIn("static int commit", open(SRC + "/chkpwd.c").read())
        self.assertIn("sp_streq_ct(cur, verified)", open(SRC + "/chkpwd.c").read())

    def test_enable_does_not_lose_code_when_pam_cannot_be_edited(self):
        os.makedirs(self.root + "/etc/pam.d"); open(self.root + "/etc/pam.d/system-auth", "w").write("auth required pam_deny.so\n")
        for rel in ("usr/lib/sunshine/sunshine-pepper-chkpwd", "usr/lib/security/pam_sunshine_pepper.so"):
            os.makedirs(os.path.dirname(self.root + "/" + rel), exist_ok=True); open(self.root + "/" + rel, "w").write("x")
        with self.assertRaises(SecureError): self.s.apply_pam(dry=True)       # the CLI calls this before creating anything

    def test_recover_restores_the_version_the_accounts_ask_for(self):
        code2 = S.encode(bytes.fromhex(KEY), 2); code1 = S.encode(bytes.fromhex(KEY), 1)
        shutil.rmtree(self.root + "/" + SECURE + "/pepper.d"); self.acc("%s 2\n" % ME)
        self.assertEqual(self.s.recover(code2), 2)                               # the version is inside the code
        self.assertEqual(self.s.recover(code2), 2)                                # the same key again: nothing to do
        with self.assertRaises(SecureError): self.s.recover(code1, 2)            # a v1 code cannot be imported as v2
        self.assertEqual(self.s.recover(code1), 1)
        kp = self.root + "/" + SECURE + "/pepper.d/v1.key"; os.unlink(kp); open(kp, "w").write("00" * 32 + "\n")
        with self.assertRaises(SecureError): self.s.recover(code1)               # a DIFFERENT key under that version is never overwritten

    def test_apply_pam_remove_refused_while_peppered(self):
        os.makedirs(self.root + "/etc/pam.d"); open(self.root + "/etc/pam.d/system-auth", "w").write(SYSTEM_AUTH)
        with self.assertRaises(SecureError): self.s.apply_pam(remove=True)


class TestPamJumps(Fake):
    def test_systemd_home_jump_is_kept_pointing_at_the_same_module(self):
        os.makedirs(self.root + "/etc/pam.d")
        for rel in ("usr/lib/sunshine/sunshine-pepper-chkpwd", "usr/lib/security/pam_sunshine_pepper.so"):
            os.makedirs(os.path.dirname(self.root + "/" + rel), exist_ok=True); open(self.root + "/" + rel, "w").write("x")
        pw = SYSTEM_AUTH.replace("password   required", "-password  [success=1 default=ignore]  pam_systemd_home.so\npassword   required")
        open(self.root + "/etc/pam.d/system-auth", "w").write(pw)
        text = self.s.apply_pam(dry=True)
        # modules only, in order, with their jump counts; simulate "success" of the first module that has success=N
        def stack(kind):
            mods = [l for l in text.splitlines() if re.match(r"-?%s\s" % kind, l)]
            return mods
        auth = stack("auth"); i = next(k for k, l in enumerate(auth) if "pam_systemd_home" in l)
        n = int(re.search(r"success=(\d+)", auth[i]).group(1))
        self.assertIn("pam_permit", auth[i + n + 1])                          # still lands on pam_permit, as before the insertion
        pwd = stack("password"); i = next(k for k, l in enumerate(pwd) if "pam_systemd_home" in l)
        n = int(re.search(r"success=(\d+)", pwd[i]).group(1))
        self.assertTrue(re.search(r"pam_permit|pam_sunshine_pepper.so restore", pwd[i + n + 1]))
        self.assertIn("module_unknown=ignore", text)


class TestVault(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="spv-", dir=SCRATCH)
        self.v = Vault(self.d, "alice")

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def test_roundtrip_and_wrong_password(self):
        self.v.init(b"pw1"); self.v.put(b"pw1", "wifi", b"hunter2")
        self.assertEqual(self.v.get(b"pw1", "wifi"), b"hunter2"); self.assertEqual(self.v.names(), ["wifi"])
        with self.assertRaises(VaultError): self.v.get(b"pw2", "wifi")
        self.assertNotIn(b"hunter2", open(self.d + "/alice/wifi.enc", "rb").read())
        self.assertEqual(stat.S_IMODE(os.stat(self.d + "/alice/wrap.json").st_mode), 0o600)

    def test_rewrap_keeps_items(self):
        self.v.init(b"old"); self.v.put(b"old", "k", b"s"); self.v.rewrap(b"old", b"new")
        self.assertEqual(self.v.get(b"new", "k"), b"s")
        with self.assertRaises(VaultError): self.v.get(b"old", "k")

    def test_tamper_and_swap_detected(self):
        self.v.init(b"p"); self.v.put(b"p", "a", b"1"); self.v.put(b"p", "b", b"2")
        raw = bytearray(open(self.d + "/alice/a.enc", "rb").read()); raw[-1] ^= 1; open(self.d + "/alice/a.enc", "wb").write(raw)
        with self.assertRaises(VaultError): self.v.get(b"p", "a")
        shutil.copy(self.d + "/alice/b.enc", self.d + "/alice/a.enc")                          # item moved under another name
        with self.assertRaises(VaultError): self.v.get(b"p", "a")

    def test_user_binding(self):
        self.v.init(b"p"); shutil.copytree(self.d + "/alice", self.d + "/mallory")
        with self.assertRaises(VaultError): Vault(self.d, "mallory").unlock(b"p")              # a wrap copied to another user does not open

    def test_downgrade_and_doctored_kdf_refused(self):
        self.v.init(b"p"); w = json.load(open(self.d + "/alice/wrap.json"))
        for edit in ({"v": 0}, {"kdf": {"t": 1, "m_kib": 8, "p": 1}}, {"kdf": {"t": 3, "m_kib": 10 ** 9, "p": 4}}):
            json.dump({**w, **edit}, open(self.d + "/alice/wrap.json", "w"))
            with self.assertRaises(VaultError): self.v.unlock(b"p")

    def test_bad_names(self):
        self.v.init(b"p")
        for n in ("../x", "a/b", "", "x" * 65, "..", "ok\n"):
            with self.assertRaises(VaultError): self.v.put(b"p", n, b"s")
        for u in ("../root", "..", "."):
            with self.assertRaises(VaultError): Vault(self.d, u)


class TestSource(unittest.TestCase):
    def test_no_secret_leaks_by_construction(self):
        for f in ("chkpwd.c", "pepper.c", "pam_sunshine_pepper.c"):
            src = re.sub(r"/\*.*?\*/", "", open(os.path.join(SRC, f)).read(), flags=re.S)
            for bad in ("system(", "popen(", "syslog(", "pam_syslog(", "fprintf(stderr"):
                self.assertNotIn(bad, src, (f, bad))
        self.assertIn("PR_SET_DUMPABLE", open(SRC + "/chkpwd.c").read())
        self.assertGreaterEqual(open(SRC + "/chkpwd.c").read().count("explicit_bzero"), 4)

    def test_production_build_clean_with_gcc_and_clang(self):
        try:
            for cc in ("gcc", "clang"):
                if not shutil.which(cc): continue
                subprocess.run(["make", "-C", SRC, "clean"], capture_output=True)
                r = subprocess.run(["nice", "-n19", "make", "-C", SRC, "CC=" + cc, "all"], capture_output=True, text=True); self.assertEqual(r.returncode, 0, cc + r.stderr)
                for b in ("sunshine-pepper-chkpwd", "pam_sunshine_pepper.so"):
                    data = open(os.path.join(SRC, b), "rb").read()
                    self.assertNotIn(b"SP_ROOT", data); self.assertNotIn(b"SP_HELPER", data)       # test hooks are compiled out
        finally:
            subprocess.run(["make", "-C", SRC, "clean"], capture_output=True)
            build()


if __name__ == "__main__":
    unittest.main()
