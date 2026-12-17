#!/usr/bin/env python3
"""Calamares job: runs before the partition job and refuses to erase a disk that holds LVM or RAID volumes (research/270 H1).

The partition page publishes the disk that "Erase disk" is going to write to (global storage key sunshineEraseDevice; empty when the
user chose something else). A volume group or RAID array on it belongs to somebody's data: the installer stops here, before one byte is
written, and says how to go on (manual partitioning, or remove the volumes first).
"""
import subprocess

try:
    import libcalamares
except ImportError:                      # unit tests
    libcalamares = None

HOLDERS = ("lvm", "raid", "md")


def pretty_name():
    return "Checking the disk"


def lsblk(device):
    done = subprocess.run(["lsblk", "-rnpo", "NAME,TYPE", device], capture_output=True, text=True)
    return done.stdout


def refusal(device, reader=lsblk):
    kinds = {line.split()[1] for line in reader(device).splitlines() if len(line.split()) >= 2}
    found = sorted(k for k in kinds if k.startswith(("lvm", "raid", "md")) or k in HOLDERS)
    if not found:
        return None
    return ("This disk holds volumes of another system",
            f"{device} contains LVM or RAID volumes ({', '.join(found)}). Sunshine OS will not erase it. Nothing was changed. "
            "Go back and use manual partitioning, or remove those volumes yourself first.")


GIB = 1024 ** 3
USABLE_PERCENT = 90      # what a new file system leaves of its partition; the same ratio as SwapPage.cpp (research/300 B1)


def fit_refusal(store):
    """The system and the chosen swap must fit the root partition: refused before the partition job formats anything."""
    root = int((store or {}).get("sunshineRootBytes") or 0)
    if root <= 0:
        return None
    usable = root // 10 * 9      # the exact integer arithmetic of SwapPage.cpp: 30 GiB gives 27 on both (it was 26 here: //100 lost the last bytes)
    swap = int(((store or {}).get("sunshineSwap") or {}).get("sizeGiB") or 0)
    need = int(float((store or {}).get("requiredStorageGiB") or 0) * GIB) + swap * GIB
    if usable >= need:
        return None
    what = f"the system and {swap} GiB of swap" if swap else "the system"
    return ("The system does not fit",
            f"The root partition leaves about {usable // GIB} GiB for files and {what} needs about {-(-need // GIB)} GiB. "
            "Nothing was changed. Go back and choose a bigger disk or partition.")


def decide(store, reader=lsblk):
    device = (store or {}).get("sunshineEraseDevice") or ""
    return (refusal(device, reader) if device else None) or fit_refusal(store)


def run():
    store = libcalamares.globalstorage
    return decide({key: store.value(key) for key in
                   ("sunshineEraseDevice", "sunshineRootBytes", "sunshineSwap", "requiredStorageGiB")})
