# Asmodeus: first install evidence (plan, nothing run yet)

Asmodeus is `beta`. It takes Temple's installer path (`sunshine-temple-install`, `temple/image.py`) with its own disk name, so the first evidence is the Temple image build plus a boot of the launcher. Nothing below has been run for Asmodeus; run it when the host is free.

## What the build needs
- Network: the pinned TempleOS ISO (`templeos.org`, hash pinned in `temple/sources.json`), the donor repositories listed there, and GitHub for the art (`sunshine-fetch-temple-assets`, pinned wallpapers commit). The preflight checks `https://templeos.org/Downloads/TOS_Distro.ISO` before any disk is touched.
- `qemu-system-x86_64` and `qemu-img` (the live installer fetches `qemu-base` on demand), `git`, `python3`, KVM (`/dev/kvm`). Without KVM the copy step takes several times longer than the 11 minutes with KVM.
- A headless QEMU guest: 1 GB RAM, 4 vCPUs (`temple/vm.py`), a 2 GB disk. About 15 minutes in total with KVM: install TempleOS (about 11 minutes of copying), reboot, run the conversion CD (`Convert.HC`), convert to raw.
- Disk: the cache and the image are small (hundreds of MB); keep `/home` above 10 GB free.

## Commands
Run from a checkout of this branch, under the VM lock, only while the host is idle (it uses 4 vCPUs for about 15 minutes):

    free -g                                   # at least 4 GB available
    OUT=$HOME/shrimp-work/asmodeus/run; mkdir -p $OUT
    flock -w 3600 ~/shrimp-work/locks/vm.lock \
      env TEMPLE_CACHE=$OUT/cache TEMPLE_VM_DIR=$OUT/vm timeout 5400 \
      python3 temple/image.py $OUT/asmodeus.img
    # expected: prints the image path; $OUT/asmodeus.converted.png shows the converted desktop (look at it)

The installer wrapper does the same on a scratch target directory (never a real device), including the art fetch:

    T=$OUT/target; mkdir -p $T/etc; echo asmodeus > $OUT/flavor
    # SUNSHINE_TEMPLE_SRC is the directory that contains temple/image.py: the repository root
    SUNSHINE_FLAVOR_FILE=$OUT/flavor SUNSHINE_TEMPLE_SRC=$PWD flock -w 3600 ~/shrimp-work/locks/vm.lock \
      profile/airootfs/usr/local/bin/sunshine-temple-install $T
    # expected: $T/var/lib/sunshine/temple/asmodeus.img, $T/etc/xdg/autostart/sunshine-asmodeus.desktop,
    #           $T/usr/share/sunshine/asmodeus/assets/{logo.png,wallpaper-1..5-*.jpg,collection/}, no temple.img

Boot the launcher headless and read the screen (the launcher answers the TempleOS boot-loader prompt itself):

```
export OUT
SUNSHINE_TEMPLE_IMAGE=$T/var/lib/sunshine/temple/asmodeus.img SUNSHINE_TEMPLE_HOME=$OUT/home \
SUNSHINE_TEMPLE_DISPLAY=none SUNSHINE_TEMPLE_QMP=$OUT/qmp \
flock -w 3600 ~/shrimp-work/locks/vm.lock timeout 300 profile/airootfs/usr/local/bin/sunshine-asmodeus &
sleep 40
python3 - <<'PY'
import json, os, socket
s = socket.socket(socket.AF_UNIX); s.connect(os.environ["OUT"] + "/qmp"); f = s.makefile("rw"); f.readline()
for c in ({"execute": "qmp_capabilities"}, {"execute": "screendump", "arguments": {"filename": os.environ["OUT"] + "/asmodeus-boot.ppm"}}):
    f.write(json.dumps(c) + "\n"); f.flush(); print(f.readline())
PY
```

Pass criteria: the build ends without `stuck.png`; the converted screenshot shows the Temple desktop with the Sunshine additions; the boot screenshot is the desktop (not the `Selection:` prompt); `sunshine-asmodeus --dry-run` prints `-name Asmodeus` and the Asmodeus disk path. Then record the numbers (time, sizes) in the README row and consider the install matrix for promotion.

## Cleanup
`rm -rf $OUT` (image, cache, VM folder); no process of the run stays: check `pgrep -x qemu-system-x86` shows only other people's guests; stop only the pid you started.

## What this does not prove
Real hardware, UEFI hosts (the guest is BIOS TempleOS inside QEMU, the host base is Arch), the Calamares click-through, and any CursedC component: nothing is recompiled yet, so the image is Temple's.
