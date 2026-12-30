#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Benchmark the shell originals against their Blood ports: wall time and peak memory per run, and the binary sizes.

  tools/bench-blood-tools.py [--runs N] [--blood-dir DIR]     DIR holds the built sunshine-*-blood binaries (default: build them here)
Every scenario runs the original and the Blood build on identical fixtures (stub pacman/timedatectl/df on PATH, so the numbers are
the tools' own cost, not pacman's). The raw per-scenario numbers are printed as a table; docs/BLOOD-TOOLS.md quotes one run."""
import argparse
import os
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "test"))
from stubs import BIN, put, stub  # noqa: E402

GIB = 1024 ** 3


def clock_fixture(d, packages):
    for i in range(packages):
        put(f"{d}/var/lib/pacman/local/p{i}-1/desc", f"%NAME%\np{i}\n\n%BUILDDATE%\n{1767225600 + i}\n\n%INSTALLDATE%\n1\n\n%VALIDATION%\npgp\n")
    stub(d, "date", '[ "$*" = +%s ] && { echo 946684800; exit 0; }\nexec /usr/bin/date "$@"')
    stub(d, "timedatectl", '[ "$1" = show ] && echo no; exit 0')


def conflicts_fixture(d):
    put(f"{d}/table.tsv", "".join(f"old{i}\tnew{i}\t2026-12-01\n" for i in range(200)))
    out = "error: failed to prepare transaction (conflicting dependencies)\\n" + "".join(f":: new{i} and old{i} are in conflict\\n" for i in range(0, 200, 5))
    stub(d, "pacman", f'case "$1" in -Q) exit 0;; esac\nprintf "{out}"\nexit 1')


def space_fixture(d, n):
    stub(d, "findmnt", "echo ext4")
    stub(d, "df", f"echo Avail; echo {3 * GIB}")
    plan = "\\n".join(f"core/pkg{i} {1000 + i}" for i in range(n))
    info = "\\n".join("Installed Size  : %d.00 KiB" % (100 + i) for i in range(n))
    stub(d, "pacman", f'case "$1" in -Sup) printf "{plan}\\n";; -Si) printf "{info}\\n";; -Qi) printf "{info}\\n";; esac')


def measure(argv, env, runs):
    times, rss = [], []
    for _ in range(runs):
        t = time.perf_counter()
        p = subprocess.Popen(argv, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        _, status, ru = os.wait4(p.pid, 0)
        times.append((time.perf_counter() - t) * 1000)
        rss.append(ru.ru_maxrss)
    return statistics.median(times), min(times), statistics.mean(times), max(rss)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=100)
    ap.add_argument("--blood-dir", type=Path, required=True, help="directory of the port binaries")
    ap.add_argument("--suffix", default="-blood", help="binary name suffix: -blood (default) or '' for the Rust build (docs/FERRUGINEA.md)")
    a = ap.parse_args()
    rows = [("scenario", "original ms (median/min)", f"{a.suffix.strip(chr(45)) or 'rust'} ms (median/min)", "orig RSS KiB", "port RSS KiB")]
    scenarios = [
        ("sunshine-clock", "startup: bad argument", lambda d: None, ["--bogus"]),
        ("sunshine-clock", "check, 100 packages", lambda d: clock_fixture(d, 100), ["check"]),
        ("sunshine-clock", "check, 1500 packages", lambda d: clock_fixture(d, 1500), ["check"]),
        ("sunshine-clock", "check, 5000 packages", lambda d: clock_fixture(d, 5000), ["check"]),
        ("sunshine-conflicts", "40 conflicts, 200-row table", conflicts_fixture, []),
        ("sunshine-update-space", "startup: --help", lambda d: None, ["--help"]),
        ("sunshine-update-space", "plan of 50 packages", lambda d: space_fixture(d, 50), []),
        ("sunshine-update-space", "plan of 500 packages", lambda d: space_fixture(d, 500), []),
    ]
    for tool, name, setup, args in scenarios:
        with tempfile.TemporaryDirectory() as d:
            setup(d)
            for t in ("sudo", "pkexec", "su"):
                stub(d, t, "exit 126")
            env = {"PATH": f"{d}/bin:/usr/bin:/bin", "SUNSHINE_ROOT": d, "LANG": "C", "SUNSHINE_REPLACES_TABLE": f"{d}/table.tsv"}
            o = measure([BIN / tool, *args], env, a.runs)
            b = measure([a.blood_dir / f"{tool}{a.suffix}", *args], env, a.runs)
            rows.append((f"{tool}: {name}", f"{o[0]:.1f} / {o[1]:.1f}", f"{b[0]:.1f} / {b[1]:.1f}", str(o[3]), str(b[3])))
    for tool in ("sunshine-clock", "sunshine-conflicts", "sunshine-update-space"):
        rows.append((f"{tool}: file size (bytes)", str((BIN / tool).stat().st_size), str((a.blood_dir / f"{tool}{a.suffix}").stat().st_size), "", ""))
    w = [max(len(r[i]) for r in rows) for i in range(5)]
    for r in rows:
        print(" | ".join(c.ljust(w[i]) for i, c in enumerate(r)))


if __name__ == "__main__":
    main()
