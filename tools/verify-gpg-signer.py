#!/usr/bin/env python3
"""Verify a detached GPG signature and require its pinned primary fingerprint."""

from __future__ import annotations

import argparse
import re
import subprocess
import sys


def verify(fingerprint: str, signature: str, payload: str, runner=subprocess.run) -> bool:
    expected = fingerprint.upper()
    if not re.fullmatch(r"(?:[0-9A-F]{40}|[0-9A-F]{64})", expected):
        return False
    result = runner(
        ["gpg", "--batch", "--status-fd", "1", "--verify", signature, payload],
        text=True,
        capture_output=True,
    )
    if result.returncode:
        return False
    for line in result.stdout.splitlines():
        fields = line.split()
        if len(fields) >= 3 and fields[:2] == ["[GNUPG:]", "VALIDSIG"]:
            signing_key = fields[2].upper()
            primary_key = fields[-1].upper() if len(fields) >= 12 else signing_key
            if expected in {signing_key, primary_key}:
                return True
    return False


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fingerprint")
    parser.add_argument("signature")
    parser.add_argument("payload")
    args = parser.parse_args()
    if not verify(args.fingerprint, args.signature, args.payload):
        print("signature is invalid or does not match the pinned primary key", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
