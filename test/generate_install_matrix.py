#!/usr/bin/env python3
"""Generate valid pairwise and seeded-random SunshineOS text-install cases."""

import itertools
import json
import pathlib
import random
import sys


# Eirwen, Temple and Asmodeus install through Calamares only: the text installer must refuse them without touching the disk (reason "calamares-only").
OPTIONS = {
    "sun": ["sirius", "betelgeuse", "capella", "polaris", "canopus", "sol", "eliz", "priorus", "midra", "temple", "asmodeus", "eirwen", "ferruginea", "sangvinius"],
    "filesystem": ["btrfs", "ext4"],
    "firmware": ["uefi", "bios"],
    "encryption": ["off", "on"],
    # This installer supports a swap file or no disk swap; zram is memory-only.
    "swap": ["none", "zram", "file"],
    "password": ["short", "long", "special", "empty"],
    "disk_size": ["20", "40", "80"],
}
MOONS = [
    "none", "luna", "io", "titan", "europa", "ganymede", "triton", "antares",
    "luna,io", "titan,europa,ganymede", "luna,io,titan,europa,ganymede,triton,antares",
]


def validate(row):
    """Reject invalid sun/moon combinations and unknown option values."""
    for name, values in OPTIONS.items():
        if row.get(name) not in values:
            raise ValueError(f"invalid {name}: {row.get(name)!r}")
    moons = row.get("moons")
    if moons not in MOONS:
        raise ValueError(f"invalid moons: {moons!r}")
    if row["sun"] != "betelgeuse" and moons != "none":
        raise ValueError(f"{row['sun']} has no moons: {moons}")
    expected, reason = "success", None
    if row["sun"] in ("temple", "asmodeus", "eirwen"):
        expected, reason = "failure", "calamares-only"
    elif row["sun"] == "midra" and row["encryption"] == "on":
        # the text installer carries no crypttab; Midra's encrypted root exists only in Calamares (tools/midra-e2e/guest-install.sh luks)
        expected, reason = "failure", "midra-encryption"
    elif row["password"] == "empty":
        expected, reason = "failure", "empty-password"
    elif row["disk_size"] == "20":
        expected, reason = "failure", "disk-too-small"
    elif (row["disk_size"] == "40" and row["filesystem"] == "ext4" and
          row["sun"] == "betelgeuse" and row["moons"] == MOONS[-1]):
        # A full ext4 restore point plus every Betelgeuse Moon cannot fit in
        # 40 GiB. Keep this as a negative preflight case even if random factors
        # stop selecting the boundary combination in a future seed.
        expected, reason = "failure", "selected-packages-too-large"
    row["expected"] = expected
    if reason:
        row["reason"] = reason
    else:
        row.pop("reason", None)
    return row


def pairwise(rows, options, rng):
    names = list(options)
    uncovered = set()
    for left, right in itertools.combinations(names, 2):
        uncovered.update((left, a, right, b) for a in options[left] for b in options[right])
    cases = 0
    while uncovered:
        best, best_gain = None, -1
        for _ in range(500):
            trial = {name: rng.choice(options[name]) for name in names}
            gain = sum(trial[left] == a and trial[right] == b for left, a, right, b in uncovered)
            if gain > best_gain:
                best, best_gain = trial, gain
            if gain == len(uncovered):
                break
        if best is None or best_gain <= 0:
            raise RuntimeError("pairwise generator stopped with uncovered option pairs")
        rows.append({**best, "moons": "none"})
        uncovered = {pair for pair in uncovered
                     if not (best[pair[0]] == pair[1] and best[pair[2]] == pair[3])}
        cases += 1
        if cases > 1000:
            raise RuntimeError("pairwise generator exceeded 1000 cases")
    return rows


def generate(count=400):
    rng = random.Random(1316)
    rows = []
    for name, values in OPTIONS.items():
        for value in values:
            row = {key: vals[0] for key, vals in OPTIONS.items()}
            row[name] = value
            row["moons"] = "none"
            rows.append(row)
    pairwise(rows, OPTIONS, rng)

    # Global pairwise coverage can omit Sun-specific combinations when the
    # Sun factor is correlated with the other settings. Keep the hardware,
    # storage, and credential interactions covered independently per Sun.
    per_sun_options = {name: values for name, values in OPTIONS.items() if name != "sun"}
    for sun in OPTIONS["sun"]:
        scoped = []
        pairwise(scoped, per_sun_options, random.Random(f"{rng.getrandbits(64)}:{sun}"))
        rows.extend({"sun": sun, "moons": "none", **row} for row in scoped)

    # Exercise every named Moon profile as an install, not only as a rejection
    # caused by the small baseline disk. The 128 individual subsets stay in unit tests.
    for moons in MOONS:
        rows.append({"sun": "betelgeuse", "moons": moons, "disk_size": "80",
                     **{k: v[0] for k, v in OPTIONS.items() if k not in {"sun", "disk_size"}}})

    # Explicitly exercise the package-size boundary: a 40 GiB ext4 disk must
    # reject all Moons before partitioning because its initial restore point
    # needs a second system-sized copy.
    rows.append({"sun": "betelgeuse", "moons": MOONS[-1], "filesystem": "ext4", "firmware": "uefi",
                 "encryption": "off", "swap": "zram", "password": "long", "disk_size": "40"})

    seen, unique = set(), []
    for row in rows:
        validate(row)
        key = tuple(row.get(name) for name in (*OPTIONS, "moons"))
        if key not in seen:
            seen.add(key)
            unique.append(row)

    while len(unique) < count:
        row = {name: rng.choice(values) for name, values in OPTIONS.items()}
        row["moons"] = rng.choice(MOONS) if row["sun"] == "betelgeuse" else "none"
        validate(row)
        key = tuple(row[name] for name in (*OPTIONS, "moons"))
        if key not in seen:
            seen.add(key)
            unique.append(row)
    return unique[:count]


STABLE_GAPS = (   # stable-criteria cases first (docs/STABLE-CRITERIA.md): Sol BIOS ext4, Polaris both, then BIOS of the beta suns, then the unproven suns
    ("sol", "bios", "ext4"), ("polaris", "bios", "ext4"), ("polaris", "uefi", "btrfs"), ("betelgeuse", "bios", "ext4"),
    ("eliz", "bios", "ext4"), ("capella", "uefi", "btrfs"), ("canopus", "uefi", "btrfs"), ("sirius", "uefi", "btrfs"),
    ("priorus", "uefi", "btrfs"), ("capella", "bios", "ext4"), ("canopus", "bios", "ext4"), ("sirius", "bios", "ext4"),
    ("priorus", "bios", "ext4"),
)
INSTALLABLE = [sun for sun in OPTIONS["sun"] if sun not in ("temple", "asmodeus", "eirwen")]
BASE = {"encryption": "off", "swap": "none", "password": "long", "disk_size": "80", "moons": "none"}


def row_for(sun, firmware, filesystem, **over):
    return validate({"sun": sun, "firmware": firmware, "filesystem": filesystem, **{**BASE, **over}})


def maximal():
    """Every useful combination, best evidence first. Tier 1 stable-criteria gaps, 2 every Sun UEFI+btrfs, 3 every Sun BIOS+ext4,
    4 encryption per Sun, 5 negative cases, 6 the rest of the cross product (swap file, special/short password, 40 GiB, Moons).
    zram equals 'none' for the installer (zram only) so it is not a separate case. Returns rows with a 'tier' field, deduplicated."""
    tiers = [[row_for(*gap) for gap in STABLE_GAPS]]
    tiers.append([row_for(sun, "uefi", "btrfs") for sun in INSTALLABLE])
    tiers.append([row_for(sun, "bios", "ext4") for sun in INSTALLABLE])
    tiers.append([row_for(sun, fw, fs, encryption="on") for sun in INSTALLABLE for fw, fs in (("uefi", "btrfs"), ("bios", "ext4"))])
    neg = [row_for(sun, "uefi", "btrfs") for sun in OPTIONS["sun"] if sun not in INSTALLABLE]
    neg += [row_for(sun, "uefi", "btrfs", password="empty") for sun in INSTALLABLE]
    neg += [row_for(sun, "uefi", "btrfs", disk_size="20") for sun in INSTALLABLE]
    neg += [row_for("midra", "uefi", "btrfs", encryption="on")]
    neg += [row_for("betelgeuse", "uefi", "ext4", moons=MOONS[-1], disk_size="40", swap="file")]
    tiers.append(neg)
    rest = [row_for(sun, fw, fs, swap=sw, password=pw, disk_size=ds)
            for sun in INSTALLABLE for fw in OPTIONS["firmware"] for fs in OPTIONS["filesystem"]
            for sw in ("none", "file") for pw in ("long", "special", "short") for ds in ("80", "40")]
    rest += [row_for("betelgeuse", "uefi", "btrfs", moons=moons) for moons in MOONS[1:]]
    tiers.append(rest)
    seen, out = set(), []
    for number, tier in enumerate(tiers, 1):
        for row in tier:
            key = tuple(row[name] for name in (*OPTIONS, "moons"))
            if key not in seen:
                seen.add(key)
                out.append({**row, "tier": number})
    return out


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "--maximal":
        out = pathlib.Path(sys.argv[2] if len(sys.argv) > 2 else "test/install-matrix-maximal.jsonl")
        rows = maximal()
        with out.open("w") as stream:
            for index, row in enumerate(rows, 1):
                stream.write(json.dumps({"id": f"max-{index:04d}", **row}, sort_keys=True) + "\n")
        print(f"{len(rows)} cases written to {out} (tiers: " + ", ".join(
            f"{t}={sum(r['tier'] == t for r in rows)}" for t in range(1, 7)) + ")")
        return
    out = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "test/install-matrix.jsonl")
    out.parent.mkdir(parents=True, exist_ok=True)
    rows = generate()
    with out.open("w") as stream:
        for index, row in enumerate(rows, 1):
            stream.write(json.dumps({"id": f"case-{index:04d}", **row}, sort_keys=True) + "\n")
    negatives = sum(row["expected"] == "failure" for row in rows)
    print(f"{len(rows)} cases written to {out}: {len(rows) - negatives} expected success, {negatives} expected rejection")


if __name__ == "__main__":
    main()
