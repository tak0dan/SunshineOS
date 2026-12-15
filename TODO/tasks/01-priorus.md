# Priorus: new sun (Arch base, Portage packages)

**Owner decision:** Owner, 2026-12-15: "between Sol and Midra there has to be another one sun, called Priorus (Arch base, package management via portage of gentoo). Both Midra and Priorus are online-only." "Priorus has to be of yellow and purple colors on starmap and in its visual presets."

## What

- Arch base set (kernel, boot loader, firmware, drivers, desktop session) stays with pacman; everything else is built/installed by Gentoo Portage. A generated map stops the two from owning the same file.
- Same pacman-style command interpreter as Midra: new package `sunshine-portage` (own repo), maps install/remove/search/info/update/list/owns to emerge/equery/eix and explains name, USE-flag, slot and removal differences.
- Sun definition `pkgs/sunshine-starmap/flavors/priorus.json`: order between Sol and Midra, `connected_to` sol and midra, yellow + purple from formulas (`~/Projects/design-math`), needs_network (grey offline, like Sirius/Eirwen).
- Installer hook and Calamares wiring like Eirwen/Sirius (`profile/airootfs/etc/calamares/modules/shellprocess-*.conf`, `sunshine-flavor-install`).
- Tests: interpreter and map unit tests, Gentoo stage3 container (sync + small emerge), Arch container (nothing owned twice).

## State

Design started and partial code exists on the owner's machine; nothing is merged. Art: see task 03.

## Done when

Priorus installs on a real VM (QEMU), boots, installs one package through the interpreter, and `pacman -Qkk` plus Portage's own check agree.

[← task hub](README.md)
