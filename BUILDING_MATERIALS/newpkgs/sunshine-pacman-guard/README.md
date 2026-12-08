# sunshine-pacman-guard

Safety checks around every pacman transaction on Sunshine OS.

| Hook | When | What |
|---|---|---|
| snapshot reject | before | stops pacman when the system is booted from a restore point (changes there are lost or break the installed system); override with `SUNSHINE_SNAPSHOT_PACMAN=1` |
| report | after | broken dependencies, newly created `.pacnew`/`.pacsave` files, orphaned and foreign packages, in one short summary |
| GRUB refresh | after `grub` is upgraded | reinstalls the GRUB EFI image that already exists on the ESP so it matches the new modules (`--no-nvram`), updates `EFI/BOOT/BOOTX64.EFI` only when it was a copy of that image, and restores the old image if `grub-install` fails. With Secure Boot, BIOS boot or more than one GRUB it only prints what to do. |

Ideas for the first and third check and the dependency report come from the pacman hooks of another distribution; the code here is new.

Tests (no root, nothing outside a temporary directory): `tests/run.sh`
