"""sunshine-secure: pepper lifecycle, PAM stack edit, doctor. Paths are relative to ROOT so that tests run on a fake root."""
import base64, hashlib, json, os, re, secrets, shutil, stat, subprocess, sys, json

SECURE = "etc/sunshine/secure"
BEGIN, END = "# sunshine-secure begin (managed: sunshine-secure apply-pam)", "# sunshine-secure end"
HELPER = "usr/lib/sunshine/sunshine-pepper-chkpwd"
MODULE = "usr/lib/security/pam_sunshine_pepper.so"
AUTH_LINE = "auth       [success=2 ignore=ignore module_unknown=ignore open_err=ignore maxtries=die default=1]  pam_sunshine_pepper.so"   # a module that cannot load must not lock everybody out
PW_PRE = "password   [success=ok ignore=ignore module_unknown=ignore open_err=ignore default=die]  pam_sunshine_pepper.so"
AUTH_SIMPLE = "auth       [success=1 ignore=ignore module_unknown=ignore open_err=ignore maxtries=die default=die]  pam_sunshine_pepper.so"   # services that call pam_unix directly (su)
SIMPLE = ("su", "su-l", "chsh", "chfn", "vlock")   # su/su-l are required; the others are edited when they have the plain layout and skipped (doctor reports them) otherwise
PW_POST = "password   optional  pam_sunshine_pepper.so restore"


class SecureError(Exception):
    pass


_T = None


def tr(text):
    """English source text -> the catalogue of $LANG (uk, es, fr); falls back to English. Placeholders (%s %d) stay in place."""
    global _T
    if _T is None:
        _T = {}
        lang = (os.environ.get("LC_ALL") or os.environ.get("LANG") or "en")[:2]
        path = os.path.join(os.environ.get("SUNSHINE_SECURE_I18N", "/usr/share/sunshine-secure/i18n"), lang + ".tsv")
        try:
            for line in open(path, encoding="utf-8").read().splitlines():
                if "\t" in line and not line.startswith("#"):
                    k, v = line.split("\t", 1); _T[k] = v
        except OSError:
            pass
    return _T.get(text, text)


class _Lock:
    """the same locks as the setuid checker: <secure>/.lock (flock) and, on a real root, the shadow-utils lock (lckpwdf = fcntl on /etc/.pwd.lock)"""
    def __init__(self, s, shadow=False, wait=5):
        self.s, self.shadow, self.fds, self.wait = s, shadow, [], wait

    def __enter__(self):
        import fcntl, time
        os.makedirs(self.s.p(SECURE), mode=0o700, exist_ok=True)
        paths = [(self.s.p(SECURE + "/.lock"), fcntl.flock, fcntl.LOCK_EX | fcntl.LOCK_NB)]
        if self.shadow and self.s.root == "/":
            paths.append(("/etc/.pwd.lock", fcntl.lockf, fcntl.LOCK_EX | fcntl.LOCK_NB))
        for path, fn, mode in paths:
            fd = os.open(path, os.O_RDWR | os.O_CREAT | os.O_CLOEXEC | os.O_NOFOLLOW, 0o600)
            for _ in range(int(self.wait * 10)):
                try:
                    fn(fd, mode); break
                except OSError:
                    time.sleep(0.1)
            else:
                os.close(fd); self.__exit__()
                raise SecureError("another sunshine-secure or passwd run holds the lock: try again")
            self.fds.append(fd)
        return self

    def __exit__(self, *a):
        for fd in self.fds: os.close(fd)
        self.fds = []


class S:
    def lock(self, shadow=False, wait=5):
        return _Lock(self, shadow, wait)

    def __init__(self, root="/"):
        self.root = root

    def p(self, rel):
        return os.path.join(self.root, rel.lstrip("/"))

    # ---- pepper files
    def versions(self):
        d = self.p(SECURE + "/pepper.d")
        return sorted(int(m.group(1)) for f in (os.listdir(d) if os.path.isdir(d) else []) if (m := re.fullmatch(r"v(\d+)\.key", f)))

    def current(self):
        try:
            return int(open(self.p(SECURE + "/pepper.d/current")).read().strip())
        except (OSError, ValueError):
            return 0

    def _write_secret(self, rel, data, mode):
        path = self.p(rel)
        os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
        tmp = path + ".new"
        if os.path.lexists(tmp): os.unlink(tmp)       # left by a killed run
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, mode)
        with os.fdopen(fd, "w") as f:
            f.write(data); f.flush(); os.fsync(f.fileno())
        os.replace(tmp, path)

    @staticmethod
    def encode(key, version=1):
        """recovery code: base32(version[2] || key[32] || first 2 bytes of SHA-256 of both); a typo or a code of another version is detected"""
        body = version.to_bytes(2, "big") + key
        return base64.b32encode(body + hashlib.sha256(body).digest()[:2]).decode().rstrip("=")

    def _next_version(self):
        """above everything that is named anywhere: key files, `current`, the accounts, the vault version (a lost key must never be re-numbered)"""
        named = list(self.versions()) + [self.current()]
        for st in self.accounts().values():
            m = re.fullmatch(r"(?:unpepper:)?(\d+)", st)
            if m: named.append(int(m.group(1)))
        try: named.append(int(open(self.p(SECURE + "/pepper.d/vault-version")).read().strip()))
        except (OSError, ValueError): pass
        return max(named + [0]) + 1

    def new_pepper(self, key=None, version=None):
        """generate (or import: recovery) a pepper version; returns (version, recovery code). The version file is created exclusively under the lock"""
        key = key or secrets.token_bytes(32)
        with self.lock():
            v = version or self._next_version()
            os.makedirs(self.p(SECURE + "/pepper.d"), mode=0o700, exist_ok=True)
            os.chmod(self.p(SECURE), 0o700); os.chmod(self.p(SECURE + "/pepper.d"), 0o700)
            final = self.p(SECURE + "/pepper.d/v%d.key" % v); tmp = final + ".new"
            if os.path.lexists(tmp): os.unlink(tmp)
            fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o400)
            with os.fdopen(fd, "w") as f:
                f.write(key.hex() + "\n"); f.flush(); os.fsync(f.fileno())
            try:
                os.link(tmp, final)                      # fails if the version exists: never replaced
            except FileExistsError:
                raise SecureError("pepper v%d exists already: not overwritten" % v)
            finally:
                os.unlink(tmp)
            if v >= self.current():
                self._write_secret(SECURE + "/pepper.d/current", "%d\n" % v, 0o600)
        return v, self.encode(key, v)

    # ---- accounts
    def accounts(self):
        try:
            return dict(l.split() for l in open(self.p(SECURE + "/accounts")).read().splitlines() if l.strip() and not l.startswith("#"))
        except FileNotFoundError:
            return {}

    def set_accounts(self, acc):
        with self.lock():
            self._set_accounts(acc)

    def _set_accounts(self, acc):
        self._write_secret(SECURE + "/accounts", "".join("%s %s\n" % kv for kv in sorted(acc.items())), 0o600)

    def shadow(self):
        out = {}
        for l in open(self.p("/etc/shadow")).read().splitlines():
            f = l.split(":")
            if len(f) >= 2: out[f[0]] = f[1]
        return out

    def login_users(self):
        return [l.split(":")[0] for l in open(self.p("/etc/passwd")).read().splitlines()
                if (f := l.split(":")) and len(f) > 6 and 1000 <= int(f[2]) < 60000 and not f[6].endswith(("nologin", "false"))]

    # ---- commands
    def enable(self, users=None, recovery_code=None):
        """new pepper if none (or the one inside `recovery_code`, shown and acknowledged by the user before); list the users as pending
        (their next login re-hashes them with the pepper). Callers ask the user first: nothing here is a default."""
        sh = self.shadow()
        users = users or self.login_users()
        users = [u for u in users if sh.get(u, "").startswith("$")]
        if not users:
            raise SecureError("no account with a password hash to protect")
        code = None
        if not self.versions():
            if recovery_code:
                ver, key = self.decode(recovery_code)
                v, code = self.new_pepper(key, ver)
            else:
                v, code = self.new_pepper()
            self._write_secret(SECURE + "/pepper.d/vault-version", "%d\n" % v, 0o600)   # the vault secret derives from this version: never retire it
        if not os.path.exists(self.p(SECURE + "/cost")):
            self._write_secret(SECURE + "/cost", "8\n", 0o600)
        with self.lock():
          acc = self.accounts()
          for u in users:
            if acc.get(u, "").startswith("unpepper:"): acc[u] = acc[u].split(":")[1]
            acc.setdefault(u, "pending")
          self._set_accounts(acc)
        return code, users

    def rotate(self):
        v, code = self.new_pepper()
        return v, code            # accounts move to the new version at their next successful login (the helper re-hashes)

    @staticmethod
    def decode(code):
        """recovery code -> (version, key); raises on a typo, a wrong length or a code that is not ours"""
        raw = code.replace(" ", "").replace("-", "").upper()
        raw += "=" * (-len(raw) % 8)
        try:
            blob = base64.b32decode(raw)
        except Exception:
            raise SecureError("recovery code is not valid")
        body, chk = blob[:-2], blob[-2:]
        if len(blob) != 36 or hashlib.sha256(body).digest()[:2] != chk:
            raise SecureError("recovery code is not valid (typo or wrong length)")
        v, key = int.from_bytes(body[:2], "big"), body[2:]
        if v < 1:
            raise SecureError("recovery code is not valid (version)")
        return v, key

    def new_code(self):
        """a fresh pepper as a recovery code, written nowhere: the installer shows it and the user acknowledges it BEFORE anything is changed.
        Its version is the one the pepper will get (above everything named on this system)"""
        return self.encode(secrets.token_bytes(32), self._next_version())

    def recover(self, code, version=None):
        v_code, key = self.decode(code)
        if version is not None and version != v_code:
            raise SecureError("this code is for pepper v%d, not v%s" % (v_code, version))
        have = self.p(SECURE + "/pepper.d/v%d.key" % v_code)
        if os.path.exists(have):
            if open(have).read().strip() == key.hex():
                return v_code                            # the same key is already there: nothing to do
            raise SecureError("pepper v%d exists with a DIFFERENT key (enable ran again after the keys were lost?). Move %s away and run recover again, or `reset` the accounts" % (v_code, have))
        v = self.new_pepper(key, v_code)[0]
        if not os.path.exists(self.p(SECURE + "/pepper.d/vault-version")):
            self._write_secret(SECURE + "/pepper.d/vault-version", "%d\n" % v, 0o600)
        return v

    def preflight(self):
        """checks shared by enable/migrate (review F19); raises SecureError"""
        if os.path.exists(self.p("/var/lib/pacman/db.lck")):
            raise SecureError("pacman is running or crashed (db.lck): not changing the login stack")
        if os.path.exists(self.p("/run/reboot-required")):
            raise SecureError("a reboot is pending: restart first")
        if self.root == "/" and os.environ.get("SUNSHINE_SECURE_KERNELCHECK", "1") != "0":   # off in containers
            try:                                    # Arch has no reboot-required file: a missing module directory of the running kernel means a kernel update is pending
                if not os.path.isdir("/usr/lib/modules/" + os.uname().release):
                    raise SecureError("the running kernel has no modules on disk (kernel updated?): restart first")
            except OSError:
                pass

    def bound_vaults(self, vault_dir="/var/lib/sunshine-vault"):
        d = self.p(vault_dir); out = []
        for u in os.listdir(d) if os.path.isdir(d) else []:
            try:
                if json.load(open(os.path.join(d, u, "wrap.json"))).get("v") == 2: out.append(u)
            except (OSError, ValueError): pass
        return out

    def disable(self, force=False):
        """peppered accounts are marked "unpepper:N": their next login stores a plain hash again. The PAM lines stay until all are done."""
        b = self.bound_vaults()
        if b and not force:
            raise SecureError("vaults bound to the pepper exist (%s): run `sunshine-secure vault --user U unbind` for each first, or use --force (they become unreadable)" % ", ".join(b))
        with self.lock():
            acc = self.accounts(); n = 0
            for u, st in list(acc.items()):
                if st.isdigit(): acc[u] = "unpepper:" + st; n += 1
                elif st == "pending": del acc[u]
            self._set_accounts(acc)
        return n

    def reset(self, user, passwd_cmd=None):
        """pepper lost or password forgotten: drop the account from the list, let root set a password the plain way, list it again as pending.
        Whatever happens in between (Ctrl-C, no passwd, a failed lock), the decision is made from the shadow hash: unchanged = the old entry is
        put back, changed = the account is listed as pending"""
        import signal
        if user not in self.shadow():
            raise SecureError("no such account")
        before = self.shadow()[user]
        with self.lock():
            acc = self.accounts(); prev = acc.pop(user, None); self._set_accounts(acc)
        old = signal.signal(signal.SIGINT, signal.SIG_IGN)       # the child gets the interrupt; we must reach the restore code
        try:
            try:
                subprocess.run(passwd_cmd or ["passwd", user])
            except OSError:
                pass
        finally:
            signal.signal(signal.SIGINT, old)
            changed = self.shadow().get(user) != before
            try:
                with self.lock(wait=40):                         # the checker may hold it while it waits for the shadow lock (up to 15 s)
                    acc = self.accounts()                        # re-read: other accounts may have changed while passwd ran
                    if changed and self.versions(): acc[user] = "pending"
                    elif not changed and prev is not None: acc[user] = prev
                    self._set_accounts(acc)
            except SecureError:
                print("sunshine-secure: could not update the account list; run: sunshine-secure enable --user %s" % user, file=sys.stderr)
        if not changed:
            raise SecureError("the password did not change: the entry of %s was restored" % user)

    def scrub(self):
        """/etc/shadow- keeps the previous shadow file: after migration it still holds the plain hashes. Make it equal to the current file."""
        with self.lock(shadow=True):
            self._scrub()

    def _scrub(self):
        src, dst = self.p("/etc/shadow"), self.p("/etc/shadow-")
        st = os.stat(src)
        tmp = dst + ".new"
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, "wb") as f, open(src, "rb") as g:
            f.write(g.read()); f.flush(); os.fsync(f.fileno())
        os.chmod(tmp, stat.S_IMODE(st.st_mode)); os.chown(tmp, st.st_uid, st.st_gid) if os.geteuid() == 0 else None
        os.replace(tmp, dst)

    def tune(self, target_ms=500):
        helper = self.p(HELPER)
        if os.path.realpath(self.root) != "/" and os.environ.get("SUNSHINE_SECURE_HELPER", "").startswith("/"):
            helper = os.environ["SUNSHINE_SECURE_HELPER"]       # tests with a fake root only
        pick = 11
        for c in range(3, 12):
            ms = int(subprocess.run([helper, "--bench", str(c)], capture_output=True, text=True, check=True).stdout.strip())
            if ms >= target_ms:
                pick = c; break
        self._write_secret(SECURE + "/cost", "%d\n" % pick, 0o600)
        return pick

    # ---- PAM stack edit (idempotent, refuses to leave a broken stack)
    @staticmethod
    def _bump(lines, mtype, inserts):
        """every numeric jump [success=N ...] of the stack `mtype` that skips over an insertion point grows by the inserted modules,
        so that e.g. pam_systemd_home's success=2 still lands where it did (inserts: original module positions to insert before)"""
        pos = -1
        for i, l in enumerate(lines):
            m = re.match(r"-?(\w+)\s+(.*)", l)
            if l.lstrip().startswith("#") or not m or m.group(1) != mtype:
                continue
            pos += 1
            orig = l
            br = re.search(r"\[[^\]]*\]", l)
            if br:                                          # only the control field is edited, never module arguments such as deny=10 (review N6)
                field = br.group(0)
                for jm in reversed(list(re.finditer(r"\b(\w+)=(\d+)\b", field))):
                    n = int(jm.group(2))
                    add = sum(1 for p in inserts if pos < p <= pos + n) if n > 0 else 0
                    if add:
                        field = field[:jm.start(2)] + str(n + add) + field[jm.end(2):]
                l = l[:br.start()] + field + l[br.end():]
            if l != orig:                                   # remember the original so that removal and re-apply are exact
                l = l.rstrip("\n") + "  # sunshine-secure-orig:" + base64.b64encode(orig.rstrip("\n").encode()).decode() + "\n"
            lines[i] = l
        return lines

    def _simple(self, name, remove, dry):
        """su and su-l of Arch call pam_unix directly (no system-auth, no faillock): one line in front of it"""
        path = self.p("/etc/pam.d/" + name)
        if not os.path.exists(path):
            return
        text = open(path).read()
        text = re.sub(r"(?m)^%s\n.*?^%s\n" % (re.escape(BEGIN), re.escape(END)), "", text, flags=re.S)
        if not remove:
            lines = text.splitlines(keepends=True)
            ai = next((i for i, l in enumerate(lines) if re.match(r"auth\s+(\[[^\]]*\]|\S+)\s+pam_unix\.so", l)), None)
            if ai is None:
                return                                   # this file does not authenticate with pam_unix directly (it includes system-auth)
            if not re.match(r"auth\s+(required|requisite)\s+pam_unix\.so", lines[ai]):
                if name not in ("su", "su-l"):
                    return
                raise SecureError("/etc/pam.d/%s: pam_unix is not 'required': not edited (a permit after it could turn a failure into success)" % name)
            # the jump over pam_unix would leave the stack without a verdict (Linux-PAM answers "Permission denied"): a permit after it supplies
            # one for the verified case; a failed pam_unix (required) is not overridden by it
            lines[ai + 1:ai + 1] = [BEGIN + "\nauth       required  pam_permit.so\n" + END + "\n"]
            lines[ai:ai] = [BEGIN + "\n" + AUTH_SIMPLE + "\n" + END + "\n"]
            text = "".join(lines)
        if dry:
            return
        if not os.path.exists(path + ".sunshine-orig"):
            shutil.copy2(path, path + ".sunshine-orig")
        tmp = path + ".new"
        with open(tmp, "w") as f:
            f.write(text); f.flush(); os.fsync(f.fileno())
        os.chmod(tmp, stat.S_IMODE(os.stat(path).st_mode))
        os.replace(tmp, path)

    def apply_pam(self, remove=False, dry=False, force=False):
        for n in SIMPLE:
            self._simple(n, remove, True)               # validate first; the real edit follows the system-auth edit
        r = self._apply_system_auth(remove, dry, force)
        if not dry:
            for n in SIMPLE:
                self._simple(n, remove, False)
        return r

    def _apply_system_auth(self, remove=False, dry=False, force=False):
        if not remove and not (os.path.isfile(self.p(HELPER)) and os.path.isfile(self.p(MODULE))):
            raise SecureError("module or helper is not installed: the stack is not changed (a missing module would lock everybody out)")
        if remove and not force and any(v != "pending" for v in self.accounts().values()):
            raise SecureError("accounts are peppered: removing the module locks them out (their hash is of the pre-hash). Set new passwords first or use --force")
        path = self.p("/etc/pam.d/system-auth")
        text = open(path).read()
        text = re.sub(r"(?m)^%s\n.*?^%s\n" % (re.escape(BEGIN), re.escape(END)), "", text, flags=re.S)
        text = re.sub(r"(?m)^.*  # sunshine-secure-orig:(\S+)$", lambda m: base64.b64decode(m.group(1)).decode(), text)
        if not remove:
            lines = text.splitlines(keepends=True)
            def modpos(mtype, rx):
                n = -1
                for i, l in enumerate(lines):
                    m = re.match(r"-?(\w+)\s", l)
                    if l.lstrip().startswith("#") or not m or m.group(1) != mtype: continue
                    n += 1
                    if re.search(rx, l): return i, n
                return None, None
            ai, apos = modpos("auth", r"pam_unix\.so")
            pi, ppos = modpos("password", r"pam_unix\.so")
            if ai is None or pi is None:
                raise SecureError("system-auth has no pam_unix auth/password line: not changed")
            # the layout this was written for: faillock authfail directly after pam_unix
            if not re.match(r"auth\s+\[default=die\]\s+pam_faillock\.so\s+authfail", lines[ai + 1] if ai + 1 < len(lines) else ""):
                raise SecureError("system-auth differs from the layout the jumps were written for: not changed")
            lines = self._bump(lines, "auth", [apos])
            lines = self._bump(lines, "password", [ppos, ppos + 1])
            ai, _ = modpos("auth", r"pam_unix\.so"); pi, _ = modpos("password", r"pam_unix\.so")
            blk = lambda *l: BEGIN + "\n" + "".join(x + "\n" for x in l) + END + "\n"
            lines[pi + 1:pi + 1] = [blk(PW_POST)]
            lines[pi:pi] = [blk(PW_PRE)]
            lines[ai:ai] = [blk(AUTH_LINE)]
            text = "".join(lines)
        if "pam_unix.so" not in text:
            raise SecureError("result would have no pam_unix: refused")
        if dry:
            return text
        if not os.path.exists(path + ".sunshine-orig"):
            shutil.copy2(path, path + ".sunshine-orig")
        tmp = path + ".new"
        with open(tmp, "w") as f:
            f.write(text); f.flush(); os.fsync(f.fileno())
        os.chmod(tmp, stat.S_IMODE(os.stat(path).st_mode))
        os.replace(tmp, path)

    # ---- doctor
    def doctor(self):
        """list of (id, level, message); level: ok/warn/fail"""
        r = []
        add = lambda i, l, m: r.append((i, l, m))
        def mode(rel):
            try: return stat.S_IMODE(os.stat(self.p(rel)).st_mode)
            except OSError: return None
        m = mode("/etc/shadow")
        add("shadow-mode", "ok" if m is not None and m & 0o027 == 0 else "fail", "/etc/shadow mode %s" % (oct(m) if m is not None else "missing"))
        for f in ("shadow-", "gshadow", "gshadow-"):
            m = mode("/etc/" + f)
            if m is not None and m & 0o027:
                add("shadow-copy:" + f, "fail", "/etc/%s is readable beyond root and group shadow (%s)" % (f, oct(m)))
        if not self.versions():
            add("pepper", "warn", tr("pepper not enabled: hashes are protected by salt and cost only"))
            return r
        m = mode(SECURE)
        add("secure-dir", "ok" if m == 0o700 else "fail", "secure dir mode %s" % (oct(m) if m is not None else "missing"))
        for v in self.versions():
            m = mode(SECURE + "/pepper.d/v%d.key" % v)
            if m is None or m & 0o077:
                add("pepper-mode", "fail", "pepper v%d readable by others (%s)" % (v, oct(m or 0)))
        acc, sh, cur = self.accounts(), self.shadow(), self.current()
        if cur and cur not in self.versions(): add("current-key-missing", "fail", "current pepper v%d has no key file: logins of accounts on it fail closed (run: sunshine-secure recover, or reset)" % cur)
        for u, s in sorted(acc.items()):
            if s == "pending": add("pending:" + u, "warn", tr("%s will be protected at the next login") % u)
            elif s.startswith("unpepper:"): add("unpepper:" + u, "warn", tr("%s will get a plain hash again at the next login") % u)
            elif not s.isdigit() or int(s) not in self.versions(): add("missing-pepper:" + u, "fail", "%s lists pepper v%s which is not on this system: login will fail closed" % (u, s))
            elif int(s) < cur: add("old-pepper:" + u, "warn", "%s still uses pepper v%s (current v%d); the next login moves it" % (u, s, cur))
            if not sh.get(u, "").startswith("$"): add("no-hash:" + u, "fail", "%s is listed but has no password hash" % u)
        try:
            old = {}
            for l in open(self.p("/etc/shadow-")).read().splitlines():
                f = l.split(":")
                if len(f) > 1: old[f[0]] = f[1]
            stale = [u for u in acc if u in old and old[u] != sh.get(u) and acc[u] != "pending"]
            if stale: add("shadow-old-hash", "warn", tr("/etc/shadow- still holds the old hash of: %s (run: sunshine-secure scrub; copies in snapshots and backups remain until the password is changed)") % ", ".join(stale))
        except OSError:
            pass
        pam = open(self.p("/etc/pam.d/system-auth")).read() if os.path.exists(self.p("/etc/pam.d/system-auth")) else ""
        d = self.p("/etc/pam.d")
        for f in sorted(os.listdir(d)) if os.path.isdir(d) else []:
            try: t = open(os.path.join(d, f)).read()
            except OSError: continue
            if f != "system-auth" and re.search(r"(?m)^auth\s+(\[[^\]]*\]|\S+)\s+pam_unix\.so", t) and "pam_sunshine_pepper.so" not in t:
                add("pam-direct:" + f, "warn", tr("/etc/pam.d/%s calls pam_unix directly: peppered accounts cannot log in through it") % f)
        add("pam", "ok" if "pam_sunshine_pepper.so" in pam else "fail", (tr("PAM stack contains the pepper module") if "pam_sunshine_pepper.so" in pam else tr("PAM stack does NOT contain the pepper module")))
        try:
            hm = os.stat(self.p(HELPER)).st_mode
            add("helper", "ok" if hm & stat.S_ISUID else "fail", (tr("the pepper checker is installed setuid") if hm & stat.S_ISUID else tr("the pepper checker is NOT setuid")))
        except OSError:
            add("helper", "fail", tr("the pepper checker is missing"))
        try:
            cost = int(open(self.p(SECURE + "/cost")).read())
            add("cost", "ok" if cost >= 8 else "warn", "yescrypt cost %d" % cost)
        except (OSError, ValueError):
            add("cost", "warn", tr("password hash cost is not tuned (run: sunshine-secure tune)"))
        return r
