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
- `sunshine-bootguard` (off by default, `sudo sunshine-bootguard enable`): if an update does not reach the desktop three times, the system from before it is brought back.
- `spkg`: `pacman` output in the Sunshine style, on for new installations; `sudo spkg off` turns it off. Pipes and scripts see plain pacman.

## Tested in a virtual machine
Boot menu, repair mode, safe graphics, default installation, the installed system, hibernation and resume (in safe graphics; the virtual graphics driver cannot suspend).

## Not tested
Real NVIDIA/AMD hardware, the new boot entries on real firmware or Ventoy, encrypted installation, swap of twice the RAM, the graphical installer's swap page, an actual automatic rollback.
