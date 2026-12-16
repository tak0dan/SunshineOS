# Temple: a Sunshine OS sun that converts TempleOS (design, approved by the owner 2026-12-16)

## Intent
A joke sun that is real: the fun of TempleOS's philosophy, made usable. Not a mockery of TempleOS or of Terry A. Davis; a tribute.

## Decided by the owner
- Base: pure TempleOS. The sun is a conversion: it takes components of TinkerOS, Shrine and ZealOS and installs them into a running TempleOS, kept to the TempleOS philosophy.
- The conversion is checked step by step and writes its own undo script.
- Not an Arch system dressed up as a temple: the OS itself is extended.
- TOOM (DOOM port in HolyC) preinstalled. Non-negotiable.
- Temple DE: the purest TempleOS desktop, like the original.
- A Hyprland-like window manager, and a package manager modelled on paru.

## TempleOS philosophy (proposed reading)
Ring 0, one address space, one user. HolyC is shell and system language. DolDoc everywhere. The whole system ships as readable source and compiles on the machine. Few moving parts. Public domain for our code.
Deliberate departure: networking, which TempleOS refused and a package manager needs. Proposal: off by default, switched on explicitly, and never needed by the Temple DE.

## Two desktops
| Desktop | Look and behaviour |
|---|---|
| Temple DE | 640x480, 16 colours, original font, menus, window chrome and scrolling status bar. No additions. |
| Sunshine tiling | HolyC tiling window manager with Hyprland's behaviour and config syntax (a subset), 32-bit colour, variable resolution. |
Chosen at boot, switchable by a command. Temple DE is the default. Hyprland itself is not ported: it needs the Linux kernel and graphics stack.

## Order of work (each gets its own plan)
1. Conversion framework: a CD that, run on a fresh pure TempleOS, installs components listed in a manifest, with backup and undo. First components: TOOM and one TinkerOS app.
2. Temple DE: the untouched TempleOS desktop, saved as a profile to return to.
3. Networking (from Shrine, or TinkerOS drivers), off until switched on.
4. Package manager (HolyC): paru-like commands, built from Shrine's Pkg.
5. Tiling window manager.
6. Sunshine integration: art, Starmap entry, installer path, site page.

## First milestone (part 1) is done when
The CD builds from pinned sources with one command; on a fresh official TempleOS install in QEMU the conversion succeeds, survives a reboot, TOOM starts and responds to input, and Undo restores every changed file. Each is checked by screenshot.

## Donor code (owner: an unholy merge of holy distros)
All public domain.
| Source | Take | Note |
|---|---|---|
| TinkerOS (Unlicense, active) | apps, drivers, bare-metal and USB boot, higher resolutions | TempleOS API |
| Shrine (public domain, archived 2020) | TCP/IP stack, Lsh shell, Pkg downloader, Mfa file access | TempleOS API |
| ZealOS (Unlicense, active) | graphics work, newer boot support | renamed APIs: port each piece |
Record the origin and pinned commit of every transplanted file.

## Approaches considered
- A: Arch underneath with a temple look and EXODUS. Cheapest; rejected, not real.
- B: TempleOS in a full-screen VM on a tiny Linux host. Authentic; rejected, little integration.
- C: extend the OS itself. Chosen. Largest.
- Base for C: pure TempleOS converted by installing donor components (chosen), TinkerOS as base, or ZealOS as base.

## Risks and open items
- TOOM targets TempleOS, so it needs no porting. Not yet verified on this setup.
- Replacing kernel parts in a running TempleOS needs a recompile; a mistake there stops it booting. Keep a second boot entry or a disk snapshot.
- TOOM's repository has no licence: ask its authors before publishing an ISO that contains it. Freedoom data replaces doom1.wad.
- ZealOS networking and 32-bit colour are listed upstream as in development; its graphics and boot work is ported piece by piece.
- No Linux software runs here: "adapting" means porting source to HolyC, one recipe at a time.
- VM first. Real hardware is out of scope until the base works.
