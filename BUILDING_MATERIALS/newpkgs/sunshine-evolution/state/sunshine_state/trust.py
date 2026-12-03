"""Who may publish a target state.

A release is accepted when it carries a good signature of a currently trusted key AND, after any change of the key list, that same key stays
trusted and the new list still shares a key with the old one (overlap). A rotation therefore goes: old key signs a list with old+new (and
ships the new public key); later releases are signed by the new key; a later one drops the old key. One bad release cannot lock a system out.
Revoked keys never come back. Serials only go up, expired releases are refused (a mirror cannot freeze a system on an old release silently).
"""
from __future__ import annotations

import glob
import os
import shutil
import tempfile
import time

from .util import StateError, read_bytes, read_json, run, sha256_bytes, write_atomic, write_json


class Trust:
    def __init__(self, store_dir: str, seed_dir: str, pins_files: tuple = (), keyring_files: tuple = ()):
        """store_dir: state that changes with rotations. seed_dir: shipped by the package: trust.json {"channel", "accepted"} + *.asc."""
        self.store_dir, self.seed_dir = store_dir, seed_dir
        self.pins_files, self.keyring_files = tuple(pins_files), tuple(keyring_files)
        self.path = os.path.join(store_dir, "trust.json")
        self.keydir = os.path.join(store_dir, "keys")

    def load(self) -> dict:
        state = read_json(self.path)
        if state is None:
            seed = read_json(os.path.join(self.seed_dir, "trust.json"))
            if not seed or not seed.get("accepted"):
                # no own seed: the keys the sunshine-keyring package pins for the repository and tools channels are the root of trust
                pinned = self.pinned()
                if not pinned:
                    raise StateError(f"no trusted release key is configured ({self.seed_dir}/trust.json is missing or empty, no pins)")
                seed = {"accepted": pinned}
            state = {"accepted": list(seed["accepted"]), "revoked": [], "channel": seed.get("channel", "stable"), "serial_floor": 0,
                     "digest_at_floor": ""}
        return state

    def pinned(self) -> list[str]:
        """Full 40-hex fingerprints, one per line, from the pins files (# comments ignored). Anything else on a line is ignored."""
        out = []
        for path in self.pins_files:
            raw = read_bytes(path)
            for line in (raw or b"").decode(errors="replace").splitlines():
                line = line.strip().upper()
                if len(line) == 40 and all(c in "0123456789ABCDEF" for c in line) and line not in out:
                    out.append(line)
        return out

    def _key_files(self) -> list[str]:
        return sorted(glob.glob(os.path.join(self.seed_dir, "*.asc")) + glob.glob(os.path.join(self.keydir, "*.asc"))
                      + [k for k in self.keyring_files if os.path.isfile(k)])

    def signers(self, data: bytes, signature: bytes) -> set[str]:
        """Primary-key fingerprints with a good signature over data. Uses a throw-away keyring, never the person's or root's own."""
        home = tempfile.mkdtemp(prefix="sunshine-gpg-")
        try:
            os.chmod(home, 0o700)
            gpg = ["gpg", "--homedir", home, "--batch", "--no-tty", "--no-auto-key-retrieve"]
            for key in self._key_files():
                run(gpg + ["--import", key], timeout=60)
            for name, blob in (("data", data), ("data.sig", signature)):
                with open(os.path.join(home, name), "wb") as f:
                    f.write(blob)
            r = run(gpg + ["--status-fd", "1", "--verify", os.path.join(home, "data.sig"), os.path.join(home, "data")], timeout=60)
            if r.returncode == 127:
                raise StateError("gpg is not installed: the release cannot be verified")
            good, current_ok = set(), False
            for line in r.stdout.splitlines():
                f = line.split()
                if len(f) < 2 or f[0] != "[GNUPG:]":
                    continue
                if f[1] == "NEWSIG":
                    current_ok = False
                elif f[1] == "GOODSIG":                    # not EXPSIG, EXPKEYSIG, REVKEYSIG or BADSIG
                    current_ok = True
                elif f[1] == "VALIDSIG" and current_ok:
                    good.add(f[-1] if len(f) >= 12 else f[2])
                    current_ok = False
            return good
        finally:
            run(["gpgconf", "--homedir", home, "--kill", "all"], timeout=30)
            shutil.rmtree(home, ignore_errors=True)

    def verify(self, manifest: dict, data: bytes, signature: bytes, channel: str | None = None, now: float | None = None,
               allow_expired: bool = False) -> dict:
        """Returns the trust state to store once the release has been applied. Raises when the release is not acceptable."""
        state = self.load()
        current = set(state["accepted"]) - set(state["revoked"])
        signed = self.signers(data, signature) & current
        if not signed:
            raise StateError("the release is not signed by a trusted Sunshine release key: refusing it")
        want = channel or state["channel"]
        if manifest["channel"] != want:
            raise StateError(f"the release is for channel {manifest['channel']!r}, this system follows {want!r}")
        digest = sha256_bytes(data)
        if manifest["serial"] < state["serial_floor"]:
            raise StateError(f"release {manifest['serial']} is older than release {state['serial_floor']} already seen here: refusing to go back")
        if manifest["serial"] == state["serial_floor"] and state["digest_at_floor"] not in ("", digest):
            raise StateError(f"two different releases carry the serial {manifest['serial']}: refusing")
        now = time.time() if now is None else now
        if manifest["issued"] > now + 86400:
            raise StateError("the release is dated in the future: check the computer's clock")
        if manifest["expires"] < now and not allow_expired:
            raise StateError("the release has expired (a stale mirror, or a wrong clock). Nothing is changed.")
        accepted = set(manifest["keys"]["accepted"])
        revoked = set(state["revoked"]) | set(manifest["keys"].get("revoked", []))
        if accepted & revoked:
            raise StateError("the release tries to trust a revoked key")
        if not accepted & current:
            raise StateError("the new key list shares no key with the trusted one (no overlap): refusing the rotation")
        if not signed & accepted:
            raise StateError("the key that signed this release is not in its own new key list: refusing")
        return {"accepted": sorted(accepted), "revoked": sorted(revoked), "channel": want, "serial_floor": manifest["serial"],
                "digest_at_floor": digest}

    def commit(self, new_state: dict, key_blobs: dict[str, bytes]) -> None:
        """Stores a verified rotation. Idempotent. Never lowers the serial floor or forgets a revocation (rollback keeps both)."""
        for digest, blob in key_blobs.items():
            write_atomic(os.path.join(self.keydir, digest + ".asc"), blob, 0o644)
        old = read_json(self.path)
        if old:
            new_state = dict(new_state, revoked=sorted(set(old["revoked"]) | set(new_state["revoked"])))
            if old["serial_floor"] > new_state["serial_floor"]:
                return
        write_json(self.path, new_state, 0o644)
