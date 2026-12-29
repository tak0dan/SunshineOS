"""sunshine-secure: pepper lifecycle, PAM stack edit, doctor. Paths are relative to ROOT so that tests run on a fake root."""
import base64, os, re, secrets, shutil, stat, subprocess, sys, json

SECURE = "etc/sunshine/secure"
BEGIN, END = "# sunshine-secure begin (managed: sunshine-secure apply-pam)", "# sunshine-secure end"
HELPER = "usr/lib/sunshine/sunshine-pepper-chkpwd"
MODULE = "usr/lib/security/pam_sunshine_pepper.so"
AUTH_LINE = "auth       [success=2 ignore=ignore default=1]  pam_sunshine_pepper.so"
PW_PRE = "password   [success=ok ignore=ignore default=die]  pam_sunshine_pepper.so"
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


class S:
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
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, mode)
        with os.fdopen(fd, "w") as f:
            f.write(data); f.flush(); os.fsync(f.fileno())
        os.replace(tmp, path)

    def new_pepper(self, key=None):
        """generate (or import: recovery) the next pepper version; returns (version, 52-char recovery code)"""
        key = key or secrets.token_bytes(32)
        v = (self.versions() or [0])[-1] + 1
        os.makedirs(self.p(SECURE + "/pepper.d"), mode=0o700, exist_ok=True)
        os.chmod(self.p(SECURE), 0o700); os.chmod(self.p(SECURE + "/pepper.d"), 0o700)
        self._write_secret(SECURE + "/pepper.d/v%d.key" % v, key.hex() + "\n", 0o400)
        self._write_secret(SECURE + "/pepper.d/current", "%d\n" % v, 0o600)
        return v, base64.b32encode(key).decode().rstrip("=")

    # ---- accounts
    def accounts(self):
        try:
            return dict(l.split() for l in open(self.p(SECURE + "/accounts")).read().splitlines() if l.strip() and not l.startswith("#"))
        except FileNotFoundError:
            return {}

    def set_accounts(self, acc):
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
    def enable(self, users=None):
        """new pepper if none; list the users as pending (their next login re-hashes them with the pepper)"""
        sh = self.shadow()
        users = users or self.login_users()
        users = [u for u in users if sh.get(u, "").startswith("$")]
        if not users:
            raise SecureError("no account with a password hash to protect")
        code = None
        if not self.versions():
            v, code = self.new_pepper()
        if not os.path.exists(self.p(SECURE + "/cost")):
            self._write_secret(SECURE + "/cost", "8\n", 0o600)
        acc = self.accounts()
        for u in users:
            acc.setdefault(u, "pending")
        self.set_accounts(acc)
        return code, users

    def rotate(self):
        v, code = self.new_pepper()
        return v, code            # accounts move to the new version at their next successful login (the helper re-hashes)

    def recover(self, code, version=None):
        raw = code.replace(" ", "").replace("-", "").upper()
        raw += "=" * (-len(raw) % 8)
        try:
            key = base64.b32decode(raw)
        except Exception:
            raise SecureError("recovery code is not valid")
        if len(key) != 32:
            raise SecureError("recovery code has the wrong length")
        return self.new_pepper(key)[0]

    def tune(self, target_ms=500):
        helper = self.p(os.environ.get("SUNSHINE_SECURE_HELPER", HELPER))
        pick = 11
        for c in range(3, 12):
            ms = int(subprocess.run([helper, "--bench", str(c)], capture_output=True, text=True, check=True).stdout.strip())
            if ms >= target_ms:
                pick = c; break
        self._write_secret(SECURE + "/cost", "%d\n" % pick, 0o600)
        return pick

    # ---- PAM stack edit (idempotent, refuses to leave a broken stack)
    def apply_pam(self, remove=False):
        if not remove and not (os.path.isfile(self.p(HELPER)) and os.path.isfile(self.p(MODULE))):
            raise SecureError("module or helper is not installed: the stack is not changed (a missing module would lock everybody out)")
        path = self.p("/etc/pam.d/system-auth")
        text = open(path).read()
        text = re.sub(r"(?m)^%s\n.*?^%s\n" % (re.escape(BEGIN), re.escape(END)), "", text, flags=re.S)
        if not remove:
            lines = text.splitlines(keepends=True)
            ai = next((i for i, l in enumerate(lines) if re.match(r"auth\s+\[?.*pam_unix\.so", l)), None)
            pi = next((i for i, l in enumerate(lines) if re.match(r"password\s+.*pam_unix\.so", l)), None)
            if ai is None or pi is None:
                raise SecureError("system-auth has no pam_unix auth/password line: not changed")
            # the jump counts assume faillock authfail directly after pam_unix, as in Arch: check it, never guess
            if not re.match(r"auth\s+\[default=die\]\s+pam_faillock\.so\s+authfail", lines[ai + 1] if ai + 1 < len(lines) else ""):
                raise SecureError("system-auth differs from the layout the jumps were written for: not changed")
            blk = lambda *l: BEGIN + "\n" + "".join(x + "\n" for x in l) + END + "\n"
            lines[pi + 1:pi + 1] = [blk(PW_POST)]
            lines[pi:pi] = [blk(PW_PRE)]
            lines[ai:ai] = [blk(AUTH_LINE)]
            text = "".join(lines)
        if "pam_unix.so" not in text:
            raise SecureError("result would have no pam_unix: refused")
        if not os.path.exists(path + ".sunshine-orig"):
            shutil.copy2(path, path + ".sunshine-orig")
        tmp = path + ".new"
        open(tmp, "w").write(text)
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
        for u, s in sorted(acc.items()):
            if s == "pending": add("pending:" + u, "warn", tr("%s will be protected at the next login") % u)
            elif not s.isdigit() or int(s) not in self.versions(): add("missing-pepper:" + u, "fail", "%s lists pepper v%s which is not on this system: login will fail closed" % (u, s))
            elif int(s) < cur: add("old-pepper:" + u, "warn", "%s still uses pepper v%s (current v%d); the next login moves it" % (u, s, cur))
            if not sh.get(u, "").startswith("$"): add("no-hash:" + u, "fail", "%s is listed but has no password hash" % u)
        pam = open(self.p("/etc/pam.d/system-auth")).read() if os.path.exists(self.p("/etc/pam.d/system-auth")) else ""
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
