#!/usr/bin/env python3
"""Calamares job: create the disk swap chosen on the "Swap" page (global storage key sunshineSwap) with /usr/local/bin/sunshine-swap.

Instance "check" runs right after mounting and fails early when the target cannot hold system and swap. Instance "apply" runs after
fstab, shellprocess@cleanup (initramfs HOOKS) and shellprocess@crypt (GRUB lines), and before initcpio and grubcfg.
"""
import os
import subprocess

try:
    import libcalamares
except ImportError:                      # unit tests
    libcalamares = None

TOOL = "/usr/local/bin/sunshine-swap"


def pretty_name():
    return "Setting up swap"


def choice(value):
    value = value or {}
    mode = value.get("mode", "none")
    return (mode, int(value.get("sizeGiB", 0))) if mode in ("swap", "hibernate") else ("none", 0)


def sort_partitions(root, partitions, mode):
    """Swap partitions made by hand. On an encrypted system an unencrypted one is taken out of fstab (it would hold memory in the
    clear). With hibernation the swapfile is the resume target, so grubcfg must not add a second resume= for a partition."""
    encrypted = any(p.get("mountPoint") == "/" and "luksMapperName" in p for p in partitions)
    drop = []
    for p in partitions:
        if p.get("fs") != "linuxswap" or not p.get("claimed"):
            continue
        leaks = encrypted and "luksMapperName" not in p
        if leaks:
            drop += [x for x in (p.get("uuid") and "UUID=" + p["uuid"], p.get("device")) if x]
        if leaks or mode == "hibernate":
            p["claimed"] = False
    if drop:
        path = os.path.join(root, "etc/fstab")
        with open(path) as f:
            lines = f.readlines()
        with open(path, "w") as f:
            f.writelines("# not used, it would leave memory unencrypted: " + x if x.split()[:1] and x.split()[0] in drop else x
                         for x in lines)
    return partitions


def call(*args):
    done = subprocess.run([TOOL, *map(str, args)], capture_output=True, text=True)
    if libcalamares:
        libcalamares.utils.debug(done.stdout + done.stderr)
    return None if done.returncode == 0 else ("Swap could not be set up", done.stderr.strip() or done.stdout.strip())


def run():
    store = libcalamares.globalstorage
    root = store.value("rootMountPoint")
    if not root:
        return ("No target system", "rootMountPoint is not set")
    mode, gib = choice(store.value("sunshineSwap"))
    if libcalamares.job.configuration.get("check"):
        # requiredStorageGiB (welcome.conf): what the system needs; the squashfs only tells its compressed size
        need = int(float(store.value("requiredStorageGiB") or 0) * 1024 ** 3)
        return call("check", root, gib, need)      # also without swap: the system itself has to fit (research/240 B1b)
    store.insert("partitions", sort_partitions(root, store.value("partitions") or [], mode))
    return call("apply", root, gib, mode) if mode != "none" else None
