#!/usr/bin/env python3
"""Build the Temple disk image: install pure TempleOS in headless QEMU, then run the conversion CD on it.

    python3 temple/image.py OUT.img [--with-toom]

TOOM has no licence, so it is left out unless --with-toom is given (the installer passes it only when the user asks
for it, and then fetches it from its author's repository at that moment). The timings are those of temple/INSTALL.md.
Needs KVM, qemu-img and network access for the pinned sources."""
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import time

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))


def main(out, with_toom=False):
    work = tempfile.mkdtemp(prefix="temple-image-")
    os.environ["TEMPLE_VM_DIR"] = work          # own VM folder: never touches another test's VM
    import build_cd, fetch, vm
    manifest = json.loads((HERE / "components.json").read_text())
    if not with_toom:
        manifest = [c for c in manifest if c["name"] != "toom"]
    for name in sorted({c["source"] for c in manifest} - {"local"}):
        fetch.fetch(name)
    cd = build_cd.build(manifest, fetch.CACHE, pathlib.Path(work) / "convert.iso")
    base = fetch.fetch("templeos")
    disk = pathlib.Path(work) / "disk.qcow2"

    def step(*args, wait=0):
        vm.main(list(args))
        time.sleep(wait)

    def settle(still, timeout=3600):
        if not vm.wait_stable(still, timeout):
            raise SystemExit(f"temple image: the screen never settled (after {still} s still); see {pathlib.Path(out).with_suffix('.stuck.png')}")

    try:
        step("start", "--cd", str(base), "--disk", str(disk), wait=10)
        settle(8, 600)
        step("key", "y", wait=3)                # install onto the hard drive
        settle(6, 300)
        step("key", "y", wait=3)                # inside QEMU
        settle(6, 300)
        step("key", "spc", wait=150)            # copying: 11 minutes with KVM, more without; the picture stops changing at the end
        settle(90, 14400)
        step("key", "y", wait=15)               # Reboot Now
        step("stop", wait=3)
        step("start", "--cd", str(cd), "--disk", str(disk), wait=10)
        settle(10, 600)                         # boot menu
        step("key", "1", wait=10)
        settle(20, 1800)                        # the tour question
        step("key", "n", wait=5)
        step("line", '#include "T:/Convert.HC";', wait=20)
        settle(30, 7200)
        step("shot", str(pathlib.Path(out).with_suffix(".converted.png")))
    except BaseException:
        vm.main(["shot", str(pathlib.Path(out).with_suffix(".stuck.png"))]) if vm.pid() else None
        raise
    finally:
        vm.main(["stop"])
        time.sleep(3)
    subprocess.run(["qemu-img", "convert", "-O", "raw", str(disk), str(out)], check=True)
    return out


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) != 1:
        raise SystemExit(__doc__)
    print(main(args[0], "--with-toom" in sys.argv))
