#!/usr/bin/env python3
"""Generate pairwise installer cases plus one case for every option value."""

import itertools
import json
import pathlib
import random
import sys


OPTIONS = {
    "sun": ["sirius", "betelgeuse", "capella", "polaris", "canopus", "sol"],
    "moons": [
        "none", "luna", "io", "titan", "europa", "ganymede", "triton", "antares",
        "luna,io", "titan,europa,ganymede", "luna,io,titan,europa,ganymede,triton,antares",
    ],
    "filesystem": ["btrfs", "ext4"],
    "firmware": ["uefi", "bios"],
    "encryption": ["off", "on"],
    "swap": ["none", "zram", "file", "partition"],
    "password": ["short", "long", "special", "empty"],
    "disk_size": ["20", "40", "80"],
}


def pairwise(rows, options):
    random.seed(1316)
    names = list(options)
    uncovered = set()
    for left, right in itertools.combinations(names, 2):
        uncovered.update((left, a, right, b)
                         for a in options[left] for b in options[right])
    cases = 0
    while uncovered:
        best = None
        best_gain = -1
        candidates = [
            {name: random.choice(options[name]) for name in names}
            for _ in range(500)
        ]
        for trial in candidates:
            gain = sum(trial[left] == a and trial[right] == b
                       for left, a, right, b in uncovered)
            if gain > best_gain:
                best_gain, best = gain, trial
            if gain == len(uncovered):
                break
        if best is None:
            break
        rows.append(best)
        cases += 1
        if cases > 1000:
            break
        uncovered = {pair for pair in uncovered
                     if not (best[pair[0]] == pair[1] and best[pair[2]] == pair[3])}
    return rows


def main():
    out = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "test/install-matrix.jsonl")
    out.parent.mkdir(parents=True, exist_ok=True)

    rows = []
    for name, values in OPTIONS.items():
        for value in values:
            row = {key: vals[0] for key, vals in OPTIONS.items()}
            row[name] = value
            rows.append(row)
    rows = pairwise(rows, OPTIONS)

    seen = set()
    unique = []
    for row in rows:
        key = tuple(row[name] for name in OPTIONS)
        if key not in seen:
            seen.add(key)
            unique.append(row)

    # Add deterministic randomized combinations beyond the pairwise core.
    while len(unique) < 300:
        row = {name: random.choice(values) for name, values in OPTIONS.items()}
        key = tuple(row[name] for name in OPTIONS)
        if key not in seen:
            seen.add(key)
            unique.append(row)

    with out.open("w") as stream:
        for index, row in enumerate(unique, 1):
            stream.write(json.dumps({"id": f"case-{index:04d}", **row}, sort_keys=True) + "\n")
    print(f"{len(unique)} cases written to {out}")


if __name__ == "__main__":
    main()
