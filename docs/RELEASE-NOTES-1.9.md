# Sunshine OS Sol 1.9: what is new

Changes since 1.8.

## Installer
- **Swap:** a swap file of your RAM size is now the default; twice the RAM, "with hibernation" and "no swap" can be chosen. If the disk cannot fit it, you are told before anything is erased.
- Without hibernation, Hibernate is turned off (it was offered before, and using it lost the session).
- Hardware detection and driver setup (`sunshine-hwdetect`) runs from the installer and from `sunshine-update`: Intel and AMD microcode, Intel/AMD/NVIDIA graphics including hybrid laptops, Wi-Fi, Bluetooth, audio, virtual machines. A graphics driver is installed only after you agree.

## Boot menu
- **Safe graphics** (nomodeset), **repair mode** (finds installed systems read-only, then offers the repair tools) and an **NVIDIA driver** entry (hidden without an NVIDIA card where the boot loader can tell), on the live medium and on installed systems.
- NVIDIA open driver on the ISO; removed from systems that do not run on it.

## System
- `sunshine-bootguard` (off by default, `sudo sunshine-bootguard enable`): if an update does not reach the desktop three times, the system from before it is brought back. Every start from the boot menu counts, and nobody has to restart by hand: a start that stops in the initramfs emergency shell waits 120 seconds for Enter and then restarts by itself, an initramfs that makes no progress for 5 minutes (a passphrase prompt or fsck is not a hang) restarts, and a start that does not reach the desktop within 15 minutes restarts. Kernel panics restart too (`panic=30`, also on the kept copy). The initramfs part is only in an initramfs built while an update is pending, and stays there until the next rebuild. `sudo sunshine-bootguard status` and `/var/log/sunshine-bootguard.log` say why a start counted as bad. A hang inside the kernel itself still needs a manual restart. If the guard cannot protect an update, package installs now go on with a warning instead of being refused.
- `spkg`: `pacman` output in the Sunshine style, on for new installations; `sudo spkg off` turns it off. Pipes and scripts see plain pacman.

## Testing
**This exact 1.9 image was published without being booted or installed.** The build just before it (same features) was tried in a virtual machine: boot menu, repair mode, safe graphics, default installation, the installed system, and hibernation with resume in safe graphics. Its problems (lost session on Hibernate without hibernation set up, cut-off menu titles, noisy repair console) are fixed in this image, and those fixes have not been tried in a virtual machine.

## Not tested
Real NVIDIA/AMD hardware, the new boot entries on real firmware or Ventoy, encrypted installation, swap of twice the RAM, the graphical installer's swap page, an actual automatic rollback.
