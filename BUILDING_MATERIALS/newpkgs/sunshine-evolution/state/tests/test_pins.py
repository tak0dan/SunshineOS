"""The root of trust of a system without its own seed is the sunshine-keyring package: its pins and its pacman keyring."""
import os
import shutil
import subprocess
import tempfile
import unittest

import fake
from fake import NOW, context, engine, put
from sunshine_state.util import StateError

KEYS = None


def setUpModule():
    global KEYS
    KEYS = fake.Keys()


def tearDownModule():
    KEYS.close()


class Pins(unittest.TestCase):
    def setUp(self):
        self.base = tempfile.mkdtemp(prefix="sst-pins-")
        self.addCleanup(shutil.rmtree, self.base, True)
        self.root = fake.make_system(KEYS, self.base)
        os.remove(os.path.join(self.root, "usr/share/sunshine-state/trust.json"))
        os.remove(os.path.join(self.root, "usr/share/sunshine-state/old.asc"))
        self.rel = fake.publish(KEYS, os.path.join(self.base, "r"), 5, files=[("/etc/sunshine/a.conf", "distro", "a\n")])

    def pins(self, *names, extra=""):
        put(self.root, "/usr/share/repo-keys/sunshine.pins", "# pinned\n" + "".join(KEYS.fp[n] + "\n" for n in names) + extra)
        blob = subprocess.run(["gpg", "--homedir", KEYS.home, "--export", KEYS.fp["old"]], capture_output=True, check=True).stdout
        put(self.root, "/usr/share/pacman/keyrings/sunshine-2026.gpg", blob)

    def apply(self):
        return engine.apply(context(self.root), self.rel, log=lambda *_: None, now=NOW)

    def test_pinned_key_in_keyring_is_trusted(self):
        self.pins("old")
        self.apply()
        self.assertEqual(open(os.path.join(self.root, "etc/sunshine/a.conf")).read(), "a\n")

    def test_no_pins_no_seed_refuses(self):
        with self.assertRaises(StateError):
            self.apply()

    def test_unpinned_signer_refused(self):
        self.pins("stranger")
        with self.assertRaises(StateError):
            self.apply()
        self.assertFalse(os.path.exists(os.path.join(self.root, "etc/sunshine/a.conf")))

    def test_garbage_lines_in_pins_are_not_keys(self):
        self.pins("stranger", extra="not-a-fingerprint\n$(touch /tmp/x)\n" + KEYS.fp["old"][:30] + "\n")
        with self.assertRaises(StateError):
            self.apply()

    def test_local_pins_file_adds_a_key(self):
        self.pins("stranger")
        put(self.root, "/etc/repo-keys/sunshine.pins", KEYS.fp["old"] + "\n")
        self.apply()


if __name__ == "__main__":
    unittest.main()
