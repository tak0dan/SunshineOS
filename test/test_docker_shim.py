#!/usr/bin/env python3
"""The compose builder's docker stand-in must accept every `docker run` the build scripts make."""
import pathlib
import re
import runpy
import shlex
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
parse_run = runpy.run_path(str(ROOT / "docker/docker-shim"), run_name="shim")["parse_run"]
SCRIPTS = ["build.sh", "build-aur.sh", "make-iso.sh", *sorted(str(p.relative_to(ROOT)) for p in ROOT.glob("tools/*.sh"))]


def calls():
    """(script, arguments of `docker run` up to and including the image) for every call in the scripts."""
    for name in SCRIPTS:
        text = (ROOT / name).read_text().replace("\\\n", " ")
        # what bash makes of the two overrides when they are not set
        text = text.replace("${SUNSHINE_DOCKER_ARGS:-}", "").replace('"${SUNSHINE_BUILDER:-sunshineos-builder}"', "sunshineos-builder")
        for m in re.finditer(r"\bdocker run (.*?\bsunshineos-builder)\b", text):
            yield name, shlex.split(m.group(1))


class Shim(unittest.TestCase):
    def test_every_call_parses(self):
        found = list(calls())
        self.assertGreaterEqual({n for n, _ in found}, {"build.sh", "build-aur.sh", "make-iso.sh"})
        for name, args in found:
            with self.subTest(script=name, args=args):
                self.assertEqual(parse_run(args + ["bash"])[2:], ("sunshineos-builder", ["bash"]))

    def test_unknown_option_is_refused(self):
        with self.assertRaises(SystemExit):
            parse_run(["--device", "/dev/x", "sunshineos-builder"])


if __name__ == "__main__":
    unittest.main()
