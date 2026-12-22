import importlib.util
import random
from importlib.machinery import SourceFileLoader
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase, mock

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "bin/sunshine-flavor"
LOADER = SourceFileLoader("sunshine_flavor_install", str(SCRIPT))
SPEC = importlib.util.spec_from_loader(LOADER.name, LOADER)
FLAVOR = importlib.util.module_from_spec(SPEC)
LOADER.exec_module(FLAVOR)


def metadata(*names):
    return "\n\n".join(f"Name : {name}\nVersion : 1" for name in names)


class InstallTests(TestCase):
  def test_missing_package_is_found_with_one_query_and_other_packages_install(self):
    calls = []

    def run(command, **kwargs):
        calls.append(command)
        return SimpleNamespace(returncode=1, stdout=metadata("alpha", "gamma"))

    with mock.patch.object(FLAVOR, "in_root", side_effect=[1, 0]) as in_root, mock.patch.object(
        FLAVOR.subprocess, "run", side_effect=run
    ):
        missing = FLAVOR.install("/target", ["alpha", "beta", "gamma"])

    self.assertEqual(missing, ["beta"])
    self.assertEqual(len(calls), 1)
    self.assertEqual(calls[0], ("arch-chroot", "/target", "pacman", "-Si", "alpha", "beta", "gamma"))
    self.assertEqual(in_root.call_args_list[1].args[1:][-2:], ("alpha", "gamma"))


  def test_missing_metadata_fails_closed_without_a_partial_install(self):
    with mock.patch.object(FLAVOR, "in_root", return_value=1) as in_root, mock.patch.object(
        FLAVOR.subprocess, "run", return_value=SimpleNamespace(returncode=1, stdout="")
    ) as run:
        missing = FLAVOR.install("/target", ["alpha", "beta"])

    self.assertEqual(missing, ["alpha", "beta"])
    self.assertEqual(run.call_count, 1)
    self.assertEqual(in_root.call_count, 1)


  def test_random_large_package_set_uses_one_metadata_query(self):
    names = [f"pkg-{number}" for number in range(128)]
    missing_names = set(random.Random(64227).sample(names, 8))
    available = [name for name in names if name not in missing_names]
    with mock.patch.object(FLAVOR, "in_root", side_effect=[1, 0]) as in_root, mock.patch.object(
        FLAVOR.subprocess, "run", return_value=SimpleNamespace(returncode=1, stdout=metadata(*available))
    ) as run:
        missing = FLAVOR.install("/target", names)

    self.assertEqual(missing, [name for name in names if name in missing_names])
    self.assertEqual(run.call_count, 1)
    self.assertEqual(len(in_root.call_args_list[1].args[1:]), len(FLAVOR.OVERWRITE) + 4 + len(available))
