"""Per-user secrets vault (layer 2): random vault key VK, wrapped by a KEK from the user's login password (Argon2id), items sealed with AES-256-GCM.
Only audited primitives (python-cryptography). The KEK never touches the disk-encryption layer, so a LUKS or TPM compromise alone does not open the vault."""
import json, os, re, base64, tempfile
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.argon2 import Argon2id
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

KDF = {"t": 3, "m_kib": 65536, "p": 4}      # RFC 9106 second recommended option: t=3, 64 MiB, p=4
NAME = re.compile(r"[A-Za-z0-9._-]{1,64}")
b64 = lambda b: base64.b64encode(b).decode()
unb = lambda s: base64.b64decode(s, validate=True)


class VaultError(Exception):
    pass


def _kek(password, salt, kdf, device=None):
    if not 1 <= kdf["t"] <= 10 or not 8192 <= kdf["m_kib"] <= 4194304 or not 1 <= kdf["p"] <= 16:
        raise VaultError("kdf parameters out of range")      # a doctored file must not make us allocate 100 GiB or downgrade to nothing
    k = Argon2id(salt=salt, length=32, iterations=kdf["t"], lanes=kdf["p"], memory_cost=kdf["m_kib"]).derive(password)
    if device is None:
        return k
    # a "bound" vault also needs the device secret (derived from the pepper by the privileged checker): a copy of the vault files alone
    # cannot be used to test login-password guesses
    return HKDF(algorithm=hashes.SHA256(), length=32, salt=salt, info=b"sunshine-vault-kek-v2").derive(k + device)


def _write(path, data):
    d = os.path.dirname(path)
    os.makedirs(d, mode=0o700, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=d, prefix=".new")
    with os.fdopen(fd, "wb") as f:
        f.write(data); f.flush(); os.fsync(f.fileno())
    os.chmod(tmp, 0o600)
    os.replace(tmp, path)


def _user(user):
    if not NAME.fullmatch(user) or user in (".", ".."):
        raise VaultError("bad user name")
    return user


class Vault:
    def __init__(self, root, user, device=None):
        self.device = bytes.fromhex(device) if isinstance(device, str) else device
        self.dir = os.path.join(root, _user(user)); self.user = user
        self.wrap_path = os.path.join(self.dir, "wrap.json")

    def _wrap(self, vk, password, kdf=KDF):
        salt, nonce = os.urandom(16), os.urandom(12)
        v = 2 if self.device else 1
        ct = AESGCM(_kek(password, salt, kdf, self.device)).encrypt(nonce, vk, b"sunshine-vault-wrap-v%d:" % v + self.user.encode())
        return json.dumps({"v": v, "kdf": kdf, "salt": b64(salt), "nonce": b64(nonce), "ct": b64(ct)}).encode()

    def init(self, password):
        if os.path.exists(self.wrap_path):
            raise VaultError("vault exists")
        _write(self.wrap_path, self._wrap(os.urandom(32), password))

    def unlock(self, password):
        try:
            with open(self.wrap_path) as fh:
                w = json.load(fh)
            if w.get("v") not in (1, 2):
                raise VaultError("unknown vault version (downgrade refused)")
            if w["v"] == 2 and not self.device:
                raise VaultError("this vault is bound to the pepper of this computer: unlock it through sunshine-secure on that system")
            dev = self.device if w["v"] == 2 else None
            return AESGCM(_kek(password, unb(w["salt"]), w["kdf"], dev)).decrypt(unb(w["nonce"]), unb(w["ct"]), b"sunshine-vault-wrap-v%d:" % w["v"] + self.user.encode())
        except VaultError:
            raise
        except FileNotFoundError:
            raise VaultError("no vault")
        except Exception:
            raise VaultError("wrong password or damaged vault")

    def rewrap(self, old, new):
        """password change, or binding an existing (v1) vault to the device secret: the vault key stays, so nothing is re-encrypted"""
        _write(self.wrap_path, self._wrap(self.unlock(old), new))

    def bind(self, password, device):
        """migrate an existing unbound (v1) vault: same vault key, wrapped with the device secret from now on"""
        if self.device:
            raise VaultError("already bound")
        vk = self.unlock(password)
        self.device = bytes.fromhex(device) if isinstance(device, str) else device
        _write(self.wrap_path, self._wrap(vk, password))

    def unbind(self, password):
        """back to an unbound (v1) wrap, for `disable`: needs the device secret to open it"""
        vk = self.unlock(password)
        self.device = None
        _write(self.wrap_path, self._wrap(vk, password))

    def _item(self, name):
        if not NAME.fullmatch(name) or name in (".", ".."):
            raise VaultError("bad item name")
        return os.path.join(self.dir, name + ".enc")

    def put(self, password, name, secret):
        vk, nonce = self.unlock(password), os.urandom(12)
        _write(self._item(name), nonce + AESGCM(vk).encrypt(nonce, secret, ("item:%s:%s" % (self.user, name)).encode()))

    def get(self, password, name):
        vk = self.unlock(password)
        try:
            with open(self._item(name), "rb") as fh:
                raw = fh.read()
            return AESGCM(vk).decrypt(raw[:12], raw[12:], ("item:%s:%s" % (self.user, name)).encode())
        except FileNotFoundError:
            raise VaultError("no such item")
        except Exception:
            raise VaultError("item damaged or moved")      # the AAD binds an item to its user and name

    def names(self):
        return sorted(f[:-4] for f in os.listdir(self.dir) if f.endswith(".enc")) if os.path.isdir(self.dir) else []
