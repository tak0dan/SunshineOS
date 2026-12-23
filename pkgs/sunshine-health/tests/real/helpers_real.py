# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 tak0dan
"""fs-vfat-dirty on a real FAT image: a fake root whose /proc/self/mounts names the image file as the device."""
import os
import shutil
import tempfile

from sunshine_health import engine
from sunshine_health.core import Ctx


def vfat_check(image):
    root = tempfile.mkdtemp()
    os.makedirs(f"{root}/proc/self")
    os.makedirs(f"{root}/proc/sys/kernel")
    os.makedirs(f"{root}/dev")
    os.symlink(image, f"{root}/dev/esp")
    open(f"{root}/proc/self/mounts", "w").write("/dev/esp /boot/efi vfat rw 0 0\n")
    open(f"{root}/proc/sys/kernel/osrelease", "w").write("6.1\n")
    ctx = Ctx(root, path=os.environ["SUNSHINE_HEALTH_PATH"])
    r = engine.run(ctx, engine.select(only=["fs-vfat-dirty"])).results["fs-vfat-dirty"]
    shutil.rmtree(root)
    return r.status, " ".join(r.evidence)
