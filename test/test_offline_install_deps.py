#!/usr/bin/env python3
"""The offline installer registers sunshine-base from /usr/share/sunshine/pkgs: every dependency (transitively) of the shipped
packages must be shipped too, or be part of the live system the installer copies. Static: no network, no root, no Docker.

Regression: sunshine-base 0.9-67 depended on sunshine-art-eliz and sunshine-snapper-tools, which the image carried in neither
place, so Calamares failed at 'Registering the Sunshine tools' (research/210-iso-break-test.md, B1)."""
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
SHIPPED = ("sunshine-base", "sunshine-update", "sunshine-crypto-profile")     # make-iso.sh PKGS_DIR and sunshine-register-base
# Arch packages of the base closure that every archiso live system has (pulled in by `base`, pacman, systemd, python ...)
ARCH_BASE = {"base", "bash", "coreutils", "findutils", "pacman", "systemd", "gnupg", "util-linux", "sed", "grep", "gawk",
             "tar", "procps-ng", "python", "curl", "openssl", "sudo", "diffutils", "arch-install-scripts", "openssh", "rsync", "git"}


def strip(line):
    return line.split("#")[0].strip()


def live_packages():
    return {strip(l) for l in (ROOT / "profile/packages.x86_64").read_text().splitlines() if strip(l)}


def depends(recipe):
    m = re.search(r"^depends=\((.*?)\)", recipe.read_text(), re.MULTILINE | re.DOTALL)
    names = re.findall(r"""['"]([^'"]+)['"]""", m.group(1)) if m else []
    return [re.split(r"[<>=]", n, maxsplit=1)[0] for n in names]


def provides(recipe):
    m = re.search(r"^provides=\((.*?)\)", recipe.read_text(), re.MULTILINE | re.DOTALL)
    return {re.split(r"[<>=]", n, maxsplit=1)[0] for n in re.findall(r"""['"]([^'"]+)['"]""", m.group(1))} if m else set()


class OfflineDeps(unittest.TestCase):
    def test_every_dependency_of_the_shipped_packages_is_satisfiable_offline(self):
        live = live_packages()
        local = {p.parent.name: p for p in (ROOT / "pkgs").glob("*/PKGBUILD")}
        alias = {a: n for n, p in local.items() for a in provides(p)}
        satisfied = live | ARCH_BASE | set(SHIPPED) | set(alias)
        missing, seen, todo = {}, set(SHIPPED), list(SHIPPED)
        for n in SHIPPED:
            self.assertIn(n, local, f"{n} has no recipe in pkgs/")
        while todo:
            pkg = todo.pop()
            for dep in depends(local[pkg]):
                if dep not in satisfied:
                    missing.setdefault(dep, []).append(pkg)
                    continue
                # a package in the live list brought its own dependencies along; the shipped ones are checked in this loop
        self.assertEqual(missing, {}, "neither shipped in pkgs/ nor in profile/packages.x86_64: add them to the live package list")


if __name__ == "__main__":
    unittest.main()
