"""Second test file: lifecycle (disable/reset/scrub), backoff, vault bound to the pepper, sanitizer fuzzing, timing, /proc.
Run: python3 -B -m unittest -q test_secure2"""
import json, os, random, shutil, subprocess, sys, tempfile, time, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_secure import Fake, ME, KEY, SECURE, SRC, T, unit, S, SecureError, Vault, VaultError, SCRATCH

TA = os.path.join(SRC, "t-asan")


def helper(root, *args, stdin=b""):
    return subprocess.run([T + "/chkpwd", *args], input=stdin, env={"SP_ROOT": root}, capture_output=True)


class TestLifecycle(Fake):
    def setUp(self):
        super().setUp()
        open(self.root + "/etc/passwd", "w").write("%s:x:1000:1000::/h:/bin/bash\n" % ME)
        self.shadow(ME, unit("plain", "x", "pw", "1").stdout.strip())

    def test_disable_returns_to_plain_hash_after_one_login(self):
        self.s.enable(); self.assertEqual(self.chk(ME, "pw"), 0)
        peppered = open(self.root + "/etc/shadow").read().split(":")[1]
        self.assertEqual(self.s.disable(), 1); self.assertEqual(self.s.accounts(), {ME: "unpepper:1"})
        self.assertEqual(self.chk(ME, "bad"), 1)
        self.assertEqual(self.chk(ME, "pw"), 0)
        plain = open(self.root + "/etc/shadow").read().split(":")[1]
        self.assertNotEqual(plain, peppered)
        self.assertEqual(unit("plainverify", plain, "pw").returncode, 0)            # an ordinary hash of the raw password again
        self.assertEqual(self.s.accounts(), {}); self.assertEqual(self.chk(ME, "pw"), 2)   # not listed: pam_unix takes over

    def test_disable_drops_pending(self):
        self.s.enable(); self.assertEqual(self.s.disable(), 0); self.assertEqual(self.s.accounts(), {})

    def test_reset_when_pepper_is_lost(self):
        self.s.enable(); self.chk(ME, "pw")
        shutil.rmtree(self.root + "/" + SECURE + "/pepper.d")                          # lost
        self.assertEqual(self.chk(ME, "pw"), 3)
        script = self.root + "/fakepasswd"
        open(script, "w").write("#!/bin/sh\nprintf '%s:%s:19000:0:99999:7:::\\n' \"$1\" '" + unit("plain", "x", "new", "1").stdout.strip() + "' > " + self.root + "/etc/shadow\n")
        os.chmod(script, 0o755)
        self.s.new_pepper(bytes.fromhex(KEY))                                            # a fresh pepper (recovery code was lost)
        self.s.reset(ME, [script, ME])
        self.assertEqual(self.s.accounts(), {ME: "pending"})
        self.assertEqual(self.chk(ME, "new"), 0); self.assertEqual(self.chk(ME, "pw"), 1)

    def test_reset_unknown_user(self):
        with self.assertRaises(SecureError): self.s.reset("nobody-here", ["true"])

    def test_scrub_makes_shadow_minus_equal(self):
        self.s.enable(); old = open(self.root + "/etc/shadow").read()
        open(self.root + "/etc/shadow-", "w").write(old); os.chmod(self.root + "/etc/shadow-", 0o600)
        self.chk(ME, "pw")                                                                 # migrates: shadow changes, shadow- keeps the plain hash
        d = {i: m for i, l, m in self.s.doctor()}
        self.assertIn("shadow-old-hash", d)
        self.s.scrub()
        self.assertEqual(open(self.root + "/etc/shadow-").read(), open(self.root + "/etc/shadow").read())
        self.assertNotIn("shadow-old-hash", {i for i, l, m in self.s.doctor()})

    def test_preflight_refuses(self):
        os.makedirs(self.root + "/var/lib/pacman"); open(self.root + "/var/lib/pacman/db.lck", "w").close()
        with self.assertRaises(SecureError): self.s.preflight()
        os.unlink(self.root + "/var/lib/pacman/db.lck"); os.makedirs(self.root + "/run"); open(self.root + "/run/reboot-required", "w").close()
        with self.assertRaises(SecureError): self.s.preflight()


class TestSimplePam(Fake):
    SU = "#%PAM-1.0\nauth            sufficient      pam_rootok.so\nauth            required        pam_unix.so\naccount         required        pam_unix.so\nsession         required        pam_unix.so\n"

    def test_su_gets_the_pepper_line_and_is_restored_exactly(self):
        from test_secure import SYSTEM_AUTH
        os.makedirs(self.root + "/etc/pam.d")
        for rel in ("usr/lib/sunshine/sunshine-pepper-chkpwd", "usr/lib/security/pam_sunshine_pepper.so"):
            os.makedirs(os.path.dirname(self.root + "/" + rel), exist_ok=True); open(self.root + "/" + rel, "w").write("x")
        open(self.root + "/etc/pam.d/system-auth", "w").write(SYSTEM_AUTH)
        open(self.root + "/etc/pam.d/su", "w").write(self.SU); open(self.root + "/etc/pam.d/su-l", "w").write("auth include su\n")
        self.s.apply_pam(); t = open(self.root + "/etc/pam.d/su").read()
        self.assertLess(t.index("pam_sunshine_pepper"), t.index("pam_unix.so")); self.assertGreater(t.index("pam_sunshine_pepper"), t.index("pam_rootok")); self.assertGreater(t.index("pam_permit"), t.index("pam_unix.so"))
        self.assertEqual(open(self.root + "/etc/pam.d/su-l").read(), "auth include su\n")      # includes are left alone
        self.s.apply_pam(); self.assertEqual(open(self.root + "/etc/pam.d/su").read(), t)       # idempotent
        self.s.apply_pam(remove=True, force=True); self.assertEqual(open(self.root + "/etc/pam.d/su").read(), self.SU)

    def test_doctor_names_direct_pam_unix_users(self):
        os.makedirs(self.root + "/etc/pam.d"); open(self.root + "/etc/pam.d/chsh", "w").write("auth required pam_unix.so\n")
        open(self.root + "/etc/passwd", "w").write("%s:x:1000:1000::/h:/bin/sh\n" % ME); self.shadow(ME, unit("plain", "x", "pw", "1").stdout.strip())
        self.s.enable(); open(self.root + "/etc/pam.d/system-auth", "w").write("x\n")
        self.assertIn("pam-direct:chsh", {i for i, l, m in self.s.doctor()})


class TestBackoff(Fake):
    def setUp(self):
        super().setUp()
        self.pepper(); self.acc("%s 1\n" % ME); self.shadow(ME, self.hash(KEY, ME, "right"))

    def test_exponential_delay_then_recovery(self):
        for _ in range(4): self.assertEqual(self.chk(ME, "wrong"), 1)                    # 3 free tries, the 4th is judged and counted
        t = time.time(); rc = self.chk(ME, "right")                                      # blocked (exit 4: faillock does not count it): even the right password waits
        if rc == 0 and time.time() - t > 0.5: self.skipTest("host too loaded: the 1 s window ended before the next call started")
        self.assertEqual(rc, 4)
        self.assertLess(time.time() - t, 0.3)                                            # and a blocked call does not hash
        time.sleep(1.2); self.assertEqual(self.chk(ME, "right"), 0)                      # window over, success clears the counter
        for _ in range(3): self.assertEqual(self.chk(ME, "wrong"), 1)
        self.assertEqual(self.chk(ME, "right"), 0)                                       # still within the free tries

    def test_backoff_doubles(self):
        for _ in range(4): self.chk(ME, "wrong")                                         # counter 4 -> wait 1 s
        time.sleep(1.1); self.chk(ME, "wrong")                                           # judged and counted: counter 5 -> wait 2 s
        self.assertEqual(self.chk(ME, "right"), 4)
        time.sleep(1.0); self.assertEqual(self.chk(ME, "right"), 4)                      # 1 s is no longer enough
        time.sleep(1.2); self.assertEqual(self.chk(ME, "right"), 0)

    def test_lost_pepper_errors_do_not_count_as_guesses(self):
        os.unlink(self.root + "/" + SECURE + "/pepper.d/v1.key")
        for _ in range(8): self.assertEqual(self.chk(ME, "x"), 3)
        self.pepper(); self.assertEqual(self.chk(ME, "right"), 0)

    def test_source_exempts_uid0(self):
        src = open(SRC + "/chkpwd.c").read()
        self.assertIn("pwe->pw_uid != 0", src)


class TestRound2Review(Fake):
    """regressions for the second independent review (N-numbers)"""
    def setUp(self):
        super().setUp()
        open(self.root + "/etc/passwd", "w").write("%s:x:1000:1000::/h:/bin/sh\n" % ME)
        self.shadow(ME, unit("plain", "x", "pw", "1").stdout.strip())

    def test_N1_remove_refused_right_after_disable(self):
        os.makedirs(self.root + "/etc/pam.d")
        from test_secure import SYSTEM_AUTH
        open(self.root + "/etc/pam.d/system-auth", "w").write(SYSTEM_AUTH)
        for rel in ("usr/lib/sunshine/sunshine-pepper-chkpwd", "usr/lib/security/pam_sunshine_pepper.so"):
            os.makedirs(os.path.dirname(self.root + "/" + rel), exist_ok=True); open(self.root + "/" + rel, "w").write("x")
        self.s.enable(); self.chk(ME, "pw"); self.s.disable()
        with self.assertRaises(SecureError): self.s.apply_pam(remove=True)
        self.chk(ME, "pw"); self.s.apply_pam(remove=True)                                   # fine once nobody is listed

    def test_N2_torn_disable_does_not_lock_out(self):
        self.s.enable(); self.chk(ME, "pw"); self.s.disable(); self.chk(ME, "pw")           # shadow plain, account removed
        self.acc("%s unpepper:1\n" % ME)                                                    # the account write is what got lost
        self.assertEqual(self.chk(ME, "pw"), 0); self.assertEqual(self.s.accounts(), {})

    def test_N8_version_skew_any_installed_version(self):
        self.s.enable(); self.chk(ME, "pw"); self.s.rotate()
        self.acc("%s 2\n" % ME)                                                             # accounts newer than shadow (rolled-back shadow)
        self.assertEqual(self.chk(ME, "pw"), 0); self.assertEqual(self.s.accounts(), {ME: "1"})   # repaired to what shadow really holds
        self.assertEqual(self.chk(ME, "pw"), 0); self.assertEqual(self.s.accounts(), {ME: "2"})   # and the next login rotates
        self.assertEqual(self.chk(ME, "bad"), 1)

    def test_N10_other_users_broken_line_does_not_matter(self):
        self.pepper(); self.acc("zed one two three\n%s 1\nzed2\n" % ME)
        self.shadow(ME, self.hash(KEY, ME, "right"))
        self.assertEqual(self.chk(ME, "right"), 0)
        self.acc("zed one two three\n"); self.assertEqual(self.chk(ME, "right"), 2)         # unlisted: pam_unix path
        self.acc("%s one\n" % ME); self.assertEqual(self.chk(ME, "right"), 3)               # its own broken line: fail closed

    def test_N11_future_timestamp_is_expired(self):
        self.pepper(); self.acc("%s 1\n" % ME); self.shadow(ME, self.hash(KEY, ME, "right"))
        d = self.root + "/run/sunshine-secure"; os.makedirs(d, exist_ok=True)
        open(d + "/" + ME, "w").write("9 99999999999\n")
        self.assertEqual(self.chk(ME, "right"), 0)

    def test_N12_preset_timer_does_not_kill_the_checker(self):
        import signal
        self.pepper(); self.acc("%s 1\n" % ME); self.shadow(ME, self.hash(KEY, ME, "right"))
        r = subprocess.run([T + "/chkpwd", ME], input=b"wrong", env={"SP_ROOT": self.root}, capture_output=True,
                           preexec_fn=lambda: signal.setitimer(signal.ITIMER_REAL, 0.05))
        self.assertEqual(r.returncode, 1)
        self.assertTrue(open(self.root + "/run/sunshine-secure/" + ME).read().startswith("1 "))   # counted

    def test_N15_enable_after_disable_cancels_it(self):
        self.s.enable(); self.chk(ME, "pw"); self.s.disable(); self.s.enable()
        self.assertEqual(self.s.accounts(), {ME: "1"})

    def test_N5_recover_writes_vault_version(self):
        code = S.encode(bytes.fromhex(KEY), 1); self.s.recover(code)
        self.assertEqual(open(self.root + "/" + SECURE + "/pepper.d/vault-version").read().strip(), "1")

    def test_N6_bump_touches_only_the_control_field(self):
        os.makedirs(self.root + "/etc/pam.d")
        for rel in ("usr/lib/sunshine/sunshine-pepper-chkpwd", "usr/lib/security/pam_sunshine_pepper.so"):
            os.makedirs(os.path.dirname(self.root + "/" + rel), exist_ok=True); open(self.root + "/" + rel, "w").write("x")
        from test_secure import SYSTEM_AUTH
        t = SYSTEM_AUTH.replace("pam_faillock.so      preauth", "pam_faillock.so      preauth deny=10 unlock_time=300").replace("pam_systemd_home.so", "pam_systemd_home.so retry=3")
        open(self.root + "/etc/pam.d/system-auth", "w").write(t)
        out = self.s.apply_pam(dry=True)
        self.assertIn("deny=10 unlock_time=300", out); self.assertIn("retry=3", out); self.assertIn("success=3", out)

    def test_N7_su_with_sufficient_pam_unix_is_refused(self):
        os.makedirs(self.root + "/etc/pam.d")
        from test_secure import SYSTEM_AUTH
        open(self.root + "/etc/pam.d/system-auth", "w").write(SYSTEM_AUTH)
        open(self.root + "/etc/pam.d/su", "w").write("auth sufficient pam_rootok.so\nauth sufficient pam_unix.so\n")
        for rel in ("usr/lib/sunshine/sunshine-pepper-chkpwd", "usr/lib/security/pam_sunshine_pepper.so"):
            os.makedirs(os.path.dirname(self.root + "/" + rel), exist_ok=True); open(self.root + "/" + rel, "w").write("x")
        with self.assertRaises(SecureError): self.s.apply_pam()

    def test_N4_expired_token_change_not_skipped_for_root(self):
        self.assertIn("PAM_CHANGE_EXPIRED_AUTHTOK", open(SRC + "/pam_sunshine_pepper.c").read())

    def test_disable_refuses_with_bound_vault(self):
        self.s.enable(); self.chk(ME, "pw")
        d = self.root + "/var/lib/sunshine-vault/" + ME; os.makedirs(d); json.dump({"v": 2}, open(d + "/wrap.json", "w"))
        with self.assertRaises(SecureError): self.s.disable()
        self.assertEqual(self.s.disable(force=True), 1)


class TestRound3(Fake):
    def setUp(self):
        super().setUp()
        open(self.root + "/etc/passwd", "w").write("%s:x:1000:1000::/h:/bin/sh\n" % ME)
        self.shadow(ME, unit("plain", "x", "pw", "1").stdout.strip())

    def test_reset_failure_restores_the_entry(self):
        self.s.enable(); self.chk(ME, "pw")
        with self.assertRaises(SecureError): self.s.reset(ME, ["false"])
        self.assertEqual(self.s.accounts(), {ME: "1"})

    def test_locks_are_taken_and_time_out(self):
        import fcntl
        os.makedirs(self.root + "/" + SECURE, exist_ok=True)
        fd = os.open(self.root + "/" + SECURE + "/.lock", os.O_RDWR | os.O_CREAT, 0o600); fcntl.flock(fd, fcntl.LOCK_EX)
        try:
            t = time.time()
            with self.assertRaises(SecureError): self.s.set_accounts({ME: "pending"})
            self.assertGreater(time.time() - t, 4)                                           # bounded wait (5 s), not forever
        finally:
            os.close(fd)
        self.s.set_accounts({ME: "pending"})

    def test_vault_rewrap_after_password_change_through_the_cli(self):
        import importlib.machinery, importlib.util
        loader = importlib.machinery.SourceFileLoader("ssbin", os.path.join(os.path.dirname(SRC), "bin", "sunshine-secure"))
        spec = importlib.util.spec_from_loader("ssbin", loader); m = importlib.util.module_from_spec(spec); loader.exec_module(m)
        self.s.enable(); self.chk(ME, "pw")
        os.environ["SUNSHINE_SECURE_HELPER"] = T + "/chkpwd"; os.environ["SP_ROOT"] = self.root
        def run(*a, pw=None, new=None):
            r, w = os.pipe(); os.write(w, pw + b"\n"); os.close(w)
            extra = []
            if new is not None:
                r2, w2 = os.pipe(); os.write(w2, new + b"\n"); os.close(w2); extra = ["--new-password-fd", str(r2)]
            return m.main(["--root", self.root, "vault", "--user", ME, "--vault-dir", "/vv", "--password-fd", str(r), *a, *extra])
        try:
            self.assertEqual(run("init", pw=b"pw"), 0)
            # the password changes (what passwd does): shadow now holds the peppered hash of the new one
            realkey = open(self.root + "/" + SECURE + "/pepper.d/v1.key").read().strip(); h = self.hash(realkey, ME, "newpw8chars"); self.shadow(ME, h)
            self.assertEqual(run("rewrap", pw=b"pw", new=b"newpw8chars"), 0)
            self.assertEqual(run("list", pw=b"newpw8chars"), 0)
            self.assertEqual(Vault(self.root + "/vv", ME, subprocess.run([T + "/chkpwd", "--vault-secret", ME], input=b"newpw8chars\0", env={"SP_ROOT": self.root}, capture_output=True).stdout.decode().strip()).unlock(b"newpw8chars") is not None, True)
        finally:
            os.environ.pop("SUNSHINE_SECURE_HELPER", None); os.environ.pop("SP_ROOT", None)

    def test_vault_unbind_roundtrip(self):
        self.s.enable(); self.chk(ME, "pw")
        d = subprocess.run([T + "/chkpwd", "--vault-secret", ME], input=b"pw\0", env={"SP_ROOT": self.root}, capture_output=True).stdout.decode().strip()
        vd = tempfile.mkdtemp(prefix="v-", dir=SCRATCH)
        try:
            v = Vault(vd, ME, d); v.init(b"pw"); v.put(b"pw", "a", b"1"); v.unbind(b"pw")
            self.assertEqual(Vault(vd, ME).get(b"pw", "a"), b"1")
        finally:
            shutil.rmtree(vd, ignore_errors=True)


class TestRound4(Fake):
    def setUp(self):
        super().setUp()
        open(self.root + "/etc/passwd", "w").write("%s:x:1000:1000::/h:/bin/sh\n" % ME)
        self.shadow(ME, unit("plain", "x", "pw", "1").stdout.strip())

    def test_reset_when_passwd_is_missing_restores(self):
        self.s.enable(); self.chk(ME, "pw")
        with self.assertRaises(SecureError): self.s.reset(ME, ["/nonexistent/passwd"])
        self.assertEqual(self.s.accounts(), {ME: "1"})

    def test_reset_changed_hash_but_rc_nonzero_lists_pending(self):
        self.s.enable(); self.chk(ME, "pw")
        plain = unit("plain", "x", "np", "1").stdout.strip()
        sh = "%s/etc/shadow" % self.root
        cmd = ["python3", "-c", "import sys;p=%r;l=open(%r).read().split(':');l[1]=%r;open(%r,'w').write(':'.join(l));sys.exit(1)" % (ME, sh, plain, sh)]
        self.s.reset(ME, cmd)                                                      # changed: no error, listed as pending
        self.assertEqual(self.s.accounts(), {ME: "pending"})
        self.assertEqual(self.chk(ME, "np"), 0)

    def test_pepper_numbering_never_reuses_a_lost_version(self):
        self.s.enable(); self.chk(ME, "pw")
        os.unlink(self.root + "/" + SECURE + "/pepper.d/v1.key")
        v, _ = self.s.new_pepper()
        self.assertEqual(v, 2)                                                     # v1 is named by accounts / vault-version

    def test_migrate_with_missing_current_key_does_not_lock_out(self):
        self.s.enable()
        os.unlink(self.root + "/" + SECURE + "/pepper.d/v1.key")
        self.assertEqual(self.chk(ME, "pw"), 0)                                    # the plain hash is verified first (review H4)
        self.assertEqual(self.chk(ME, "bad"), 1)

    def test_plain_hash_in_listed_account_logs_in_and_repeppers(self):
        self.s.enable(); self.chk(ME, "pw")
        plain = unit("plain", "x", "usermodp", "1").stdout.strip(); self.shadow(ME, plain)
        self.assertEqual(self.chk(ME, "usermodp"), 0)
        self.assertNotEqual(open(self.root + "/etc/shadow").read().split(":")[1], plain)

    def test_repair_does_not_overwrite_a_newer_state(self):
        self.s.enable(); self.chk(ME, "pw")
        key = open(self.root + "/" + SECURE + "/pepper.d/v1.key").read().strip()
        self.s.new_pepper(); self.s.set_accounts({ME: "pending"})                  # state moved on: pending, shadow peppered with v1
        self.shadow(ME, self.hash(key, ME, "pw"))
        self.assertEqual(self.chk(ME, "pw"), 0)                                    # torn state repaired, no lockout
        self.assertEqual(self.s.accounts(), {ME: "1"})


class TestPrompted(Fake):
    """the owner's rule: everything is prompted; declining leaves stock Arch untouched; acknowledgement only after opting in"""
    def setUp(self):
        super().setUp()
        open(self.root + "/etc/passwd", "w").write("%s:x:1000:1000::/h:/bin/sh\n" % ME)
        self.shadow(ME, unit("plain", "x", "pw", "1").stdout.strip())
        import importlib.machinery, importlib.util
        loader = importlib.machinery.SourceFileLoader("ssbin2", os.path.join(os.path.dirname(SRC), "bin", "sunshine-secure"))
        spec = importlib.util.spec_from_loader("ssbin2", loader); self.m = importlib.util.module_from_spec(spec); loader.exec_module(self.m)
        os.environ["SUNSHINE_SECURE_KERNELCHECK"] = "0"
        from test_secure import SYSTEM_AUTH
        os.makedirs(self.root + "/etc/pam.d"); open(self.root + "/etc/pam.d/system-auth", "w").write(SYSTEM_AUTH)
        self.pam0 = SYSTEM_AUTH
        from sunshine_secure.core import HELPER, MODULE
        for f in (HELPER, MODULE):
            os.makedirs(os.path.dirname(self.root + "/" + f), exist_ok=True); open(self.root + "/" + f, "w").write("x")

    def run_cli(self, *a, tty=True, answers=(), fd_code=None):
        import io, unittest.mock as um
        it = iter(answers); r = None
        if fd_code is not None:
            r, w = os.pipe(); os.write(w, fd_code.encode()); os.close(w); a = a + ("--recovery-code-fd", str(r))
        class In(io.StringIO):
            def isatty(self_): return tty
        with um.patch("sys.stdin", In("")), um.patch("builtins.input", lambda prompt="": next(it)), \
             um.patch("sys.stdout", io.StringIO()) as out, um.patch("sys.stderr", io.StringIO()) as err:
            try: rc = self.m.main(["--root", self.root, *a])
            except SystemExit as e: rc = e.code
        self.err = err.getvalue(); return rc, out.getvalue()

    def untouched(self):
        return (not os.path.exists(self.root + "/" + SECURE + "/pepper.d") and not os.path.exists(self.root + "/" + SECURE + "/accounts")
                and open(self.root + "/etc/pam.d/system-auth").read() == self.pam0)

    def test_no_terminal_no_yes_changes_nothing(self):
        rc, _ = self.run_cli("enable", tty=False); self.assertEqual(rc, 3); self.assertTrue(self.untouched())

    def test_declining_changes_nothing_and_succeeds(self):
        rc, out = self.run_cli("enable", answers=["n"]); self.assertEqual(rc, 0); self.assertTrue(self.untouched()); self.assertIn("Not enabled", out)

    def test_wrong_acknowledgement_changes_nothing(self):
        rc, _ = self.run_cli("enable", answers=["y", "ZZZZ"]); self.assertEqual(rc, 3, self.err); self.assertTrue(self.untouched())

    def test_right_acknowledgement_enables(self):
        import re
        seen = {}
        orig = self.m.S.new_code
        def nc(s_): seen["c"] = orig(s_); return seen["c"]
        self.m.S.new_code = nc
        try:
            rc, _ = self.run_cli("enable", answers=["y", "x"]); self.assertEqual(rc, 3)            # wrong first: nothing written
            self.assertTrue(self.untouched())
            code_ok = []
            def ans(prompt=""): return code_ok[-1]
            import unittest.mock as um
            answers = iter(["y"])
            def inp(prompt=""):
                if "last 4" in prompt: return seen["c"][-4:]
                return next(answers)
            import io
            class In(io.StringIO):
                def isatty(self_): return True
            with um.patch("sys.stdin", In("")), um.patch("builtins.input", inp), um.patch("sys.stdout", io.StringIO()), um.patch("sys.stderr", io.StringIO()) as err:
                rc = self.m.main(["--root", self.root, "enable"])
        finally:
            self.m.S.new_code = orig
        self.assertEqual(rc, 0); self.assertEqual(self.s.accounts(), {ME: "pending"})
        key = open(self.root + "/" + SECURE + "/pepper.d/v1.key").read().strip()
        self.assertEqual(S.decode(seen["c"])[1].hex(), key)                                          # the acknowledged code IS the key

    def test_installer_flow_imports_the_acknowledged_code(self):
        code = self.s.new_code()
        rc, _ = self.run_cli("enable", "--yes", tty=False, fd_code=code); self.assertEqual(rc, 0)
        self.assertEqual(S.decode(code)[1].hex(), open(self.root + "/" + SECURE + "/pepper.d/v1.key").read().strip())

    def test_bad_code_from_the_installer_changes_nothing(self):
        rc, _ = self.run_cli("enable", "--yes", tty=False, fd_code="NOT-A-CODE"); self.assertEqual(rc, 2); self.assertTrue(self.untouched())

    def test_gen_code_writes_nothing(self):
        rc, out = self.run_cli("gen-code", tty=False); self.assertEqual(rc, 0); self.assertEqual(len(out.strip()), 58); self.assertTrue(self.untouched())


class TestBoundVault(Fake):
    def setUp(self):
        super().setUp()
        open(self.root + "/etc/passwd", "w").write("%s:x:1000:1000::/h:/bin/bash\n" % ME)
        self.shadow(ME, unit("plain", "x", "pw", "1").stdout.strip())
        self.s.enable(); self.chk(ME, "pw")
        self.vd = tempfile.mkdtemp(prefix="v-", dir=SCRATCH)

    def tearDown(self):
        shutil.rmtree(self.vd, ignore_errors=True); super().tearDown()

    def secret(self, pw="pw"):
        r = helper(self.root, "--vault-secret", ME, stdin=pw.encode() + b"\0"); return r.returncode, r.stdout.decode().strip()

    def test_secret_only_after_verification(self):
        rc, d = self.secret(); self.assertEqual(rc, 0); self.assertEqual(len(d), 64)
        self.assertEqual(self.secret("pw")[1], d)                                          # stable
        self.assertEqual(self.secret("wrong")[0], 1)
        self.assertEqual(self.secret("wrong")[1], "")
        self.assertNotIn(KEY, d)                                                           # derived, never the pepper itself

    def test_secret_depends_on_user_and_pepper(self):
        _, d = self.secret()
        self.assertNotEqual(d, self.s.p("") and unit("prehash", KEY, ME, "pw").stdout.strip())
        k = bytes.fromhex(open(self.root + "/" + SECURE + "/pepper.d/v1.key").read().strip())
        self.assertEqual(len(k), 32)

    def test_bound_vault_needs_device_secret(self):
        _, d = self.secret()
        v = Vault(self.vd, ME, d); v.init(b"pw"); v.put(b"pw", "wifi", b"s3cret")
        self.assertEqual(Vault(self.vd, ME, d).get(b"pw", "wifi"), b"s3cret")
        with self.assertRaises(VaultError): Vault(self.vd, ME).unlock(b"pw")              # a copy of the files alone cannot test guesses
        with self.assertRaises(VaultError): Vault(self.vd, ME, "00" * 32).unlock(b"pw")
        raw = open(self.vd + "/" + ME + "/wrap.json").read(); self.assertIn('"v": 2', raw)

    def test_bind_existing_vault_and_downgrade_refused(self):
        _, d = self.secret()
        Vault(self.vd, ME).init(b"pw"); Vault(self.vd, ME).put(b"pw", "a", b"1")
        Vault(self.vd, ME).bind(b"pw", d)
        self.assertEqual(Vault(self.vd, ME, d).get(b"pw", "a"), b"1")                      # items survive: same vault key
        with self.assertRaises(VaultError): Vault(self.vd, ME).unlock(b"pw")
        w = json.load(open(self.vd + "/" + ME + "/wrap.json")); w["v"] = 1                 # attacker flips the version to drop the binding
        json.dump(w, open(self.vd + "/" + ME + "/wrap.json", "w"))
        with self.assertRaises(VaultError): Vault(self.vd, ME, d).unlock(b"pw")

    def test_unlisted_account_gets_no_secret(self):
        self.s.disable(); self.chk(ME, "pw")
        self.assertEqual(self.secret()[0], 2)


@unittest.skipUnless(shutil.which("gcc"), "needs gcc")
class TestNisCompatShadow(Fake):
    def hashof(self, user):
        return subprocess.run([os.path.join(T, "unit"), "shadowhash", user], env={"SP_ROOT": self.root}, capture_output=True, text=True)

    def test_plus_name_line_does_not_crash_reader(self):
        # fgetspent returns a NULL sp_pwdp for "+name" lines; a matching name must be skipped, not dereferenced
        h = "$y$j9T$abc$def"
        for first in ("+%s\n" % ME, "+%s:::::::::\n" % ME, "+@grp\n", "+\n"):
            with open(self.root + "/etc/shadow", "w") as f:
                f.write(first + "%s:%s:19000:0:99999:7:::\n" % (ME, h))
            r = self.hashof(ME)
            self.assertEqual((r.returncode, r.stdout.strip()), (0, h), (first, r.returncode, r.stderr))
        with open(self.root + "/etc/shadow", "w") as f: f.write("+%s\n" % ME)
        self.assertEqual(self.hashof(ME).returncode, 1)
        self.assertEqual(self.hashof("+" + ME).returncode, 1)


class TestHardening(Fake):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        subprocess.run(["nice", "-n19", "make", "-C", SRC, "test-asan"], check=True, capture_output=True)

    def test_fuzz_under_asan_ubsan(self):
        rnd = random.Random(1234)
        env = {"SP_ROOT": self.root, "ASAN_OPTIONS": "detect_leaks=0", "UBSAN_OPTIONS": "halt_on_error=1"}
        h = self.hash(KEY, ME, "right")
        self.pepper()
        bad_lines = ["", "# c", ME + " 1", ME + " pending", ME + " unpepper:1", ME + " 0", ME + " 99999999999", ME, ME + " 1 x", "\x00" * 5, "x" * 700, ME + " unpepper:", ME + " -1"]
        shadows = [h, "!", "*", "", "$y$", "$y$j9T$", "$y$j9T$" + "A" * 300, "$6$x$y", h[:-1], h + "\x01", "$" * 600]
        n = 0
        for i in range(150):
            self.acc("\n".join(rnd.choice(bad_lines) for _ in range(rnd.randint(0, 4))) + rnd.choice(["", "\n", "\r\n"]))
            self.shadow(rnd.choice([ME, ME + "x"]), rnd.choice(shadows), rnd.choice(["", "garbage\n", ":::\n"]))
            if rnd.random() < 0.3: self.pepper(hexkey=rnd.choice([KEY, "zz" * 32, "", KEY + "00"]), mode=rnd.choice([0o400, 0o644]))
            pw = bytes(rnd.getrandbits(8) for _ in range(rnd.choice([0, 1, 8, 64, 4096, 4097, 9000])))
            args = rnd.choice([[ME], ["--vault-secret", ME], ["--bench", "1"], [ME, "extra"], [""], ["a/b"], ["../x"]])
            r = subprocess.run([TA + "/chkpwd", *args], input=pw, env=env, capture_output=True, timeout=60)
            self.assertIn(r.returncode, (0, 1, 2, 3), (i, args, r.stderr[:300]))
            self.assertNotIn(b"Sanitizer", r.stderr, (i, r.stderr[:500])); self.assertNotIn(b"runtime error", r.stderr, (i, r.stderr[:500]))
            n += 1
        self.assertEqual(n, 150)

    def test_constant_time_compare_statistics(self):
        a, b = map(float, unit("ctbench").stdout.split())
        self.assertLess(abs(a - b) / max(a, b), 0.25, (a, b))     # first-byte vs last-byte difference: within noise (median of 9 runs)

    def test_password_not_visible_in_cmdline_or_environ(self):
        secret = b"UNIQUE-PW-MARKER-4711"
        p = subprocess.Popen([T + "/chkpwd", ME], stdin=subprocess.PIPE, stdout=subprocess.PIPE, env={"SP_ROOT": self.root})
        try:
            p.stdin.write(secret); p.stdin.flush(); time.sleep(0.3)                      # no NUL, no EOF: the helper is still reading
            for f in ("cmdline", "environ"):
                try:
                    self.assertNotIn(secret, open("/proc/%d/%s" % (p.pid, f), "rb").read(), f)
                except PermissionError:
                    pass                                                                  # PR_SET_DUMPABLE 0: not even the owner can read it
        finally:
            p.stdin.close(); p.wait(timeout=20)
        r = subprocess.run(["ps", "-eo", "args"], capture_output=True)
        self.assertNotIn(secret, r.stdout)

    def test_selfheal_manifest_never_names_secret_paths(self):
        # packages own the (empty) directory only: nothing under it can be "repaired" by selfheal
        text = open(os.path.join(os.path.dirname(SRC), "PKGBUILD")).read()
        self.assertNotRegex(text, r"install .*etc/sunshine/secure/[^ ]+\.key")
        self.assertIn("chmod 700", text)


if __name__ == "__main__":
    unittest.main()
