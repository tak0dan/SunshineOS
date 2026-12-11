"""An instance named in the sequence but not declared runs the module's sample config (shellprocess: /usr/local/bin/slowloris)."""
import pathlib
import re
import unittest

CAL = pathlib.Path(__file__).resolve().parent.parent / "profile/airootfs/etc/calamares"


class Sequence(unittest.TestCase):
    def test_every_instance_is_declared_and_has_its_config(self):
        text = (CAL / "settings.conf").read_text()
        instances, sequence = text.split("\nsequence:\n", 1)
        declared = {f"{m}@{i}": c for i, m, c in re.findall(r"- id: (\S+)\n\s+module: (\S+)\n\s+config: (\S+)", instances)}
        used = set(re.findall(r"^\s+- (\w+@[\w-]+)\s*$", sequence, re.M))
        self.assertEqual(used - set(declared), set())
        for name in used:
            self.assertTrue((CAL / "modules" / declared[name]).is_file(), name)
        # a bare shellprocess has no config of ours
        self.assertNotRegex(sequence, r"(?m)^\s+- shellprocess\s*$")


if __name__ == "__main__":
    unittest.main()
