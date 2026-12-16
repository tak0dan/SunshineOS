# Temple: a Sunshine OS sun on ZealOS (design, awaiting owner approval)

## Intent
A joke sun that is real: the fun of TempleOS's philosophy, made usable. Not a mockery of TempleOS or of Terry A. Davis; a tribute.

## Decided by the owner
- Base: ZealOS (public domain, modernised TempleOS fork), kept to the TempleOS philosophy.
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
1. Base: reproducible ZealOS ISO, boots and installs in QEMU, TOOM preinstalled and playable with Freedoom data.
2. Temple DE profile.
3. Networking: wired virtio/e1000, TCP, HTTP(S) or a signed plain-HTTP channel.
4. Package manager (HolyC): paru-like commands, source recipes, signature checks, per-recipe adaptation patches.
5. Tiling window manager.
6. Sunshine integration: art, Starmap entry, installer path, site page.

## First milestone (part 1) is done when
The ISO builds from pinned commits with one command, installs to an empty VM disk, reboots from that disk, and TOOM starts and responds to input. Each is checked by screenshot.

## Donor code (owner: an unholy merge of holy distros)
All public domain.
| Source | Take | Note |
|---|---|---|
| ZealOS (Unlicense, active) | base: kernel, compiler, installer, graphics work | renamed APIs compared with TempleOS |
| Shrine (public domain, archived 2020) | TCP/IP stack, Lsh shell, Pkg downloader, Mfa file access | replaces writing networking and the package tool from zero; old TempleOS APIs |
| TinkerOS (Unlicense, active) | bare-metal and USB boot fixes, higher-resolution letterboxing, apps and games | keeps the TempleOS API |
Record the origin and pinned commit of every transplanted file.
Open choice: ZealOS as base (decided so far) or TinkerOS as base, which would take TOOM, the Temple DE and Shrine's code with far less porting.

## Approaches considered
- A: Arch underneath with a temple look and EXODUS. Cheapest; rejected, not real.
- B: TempleOS in a full-screen VM on a tiny Linux host. Authentic; rejected, little integration.
- C: extend the OS itself. Chosen. Largest.
- Base for C: ZealOS (chosen) or original TempleOS (no networking, everything from zero).

## Risks and open items
- TOOM targets TempleOS; porting to ZealOS's renamed APIs may be the bulk of part 1.
- TOOM's repository has no licence: ask its authors before publishing an ISO that contains it. Freedoom data replaces doom1.wad.
- ZealOS networking and 32-bit colour are listed upstream as in development.
- No Linux software runs here: "adapting" means porting source to HolyC, one recipe at a time.
- VM first. Real hardware is out of scope until the base works.
