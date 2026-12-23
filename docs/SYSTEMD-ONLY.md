# Why Sunshine OS is systemd-only

Sunshine OS runs systemd and offers no OpenRC, runit, s6 or dinit. This page says why, what that costs, and where to go if you
need another init. It is a decision about what we can keep working, not a statement about which init is better.

## The short version

Artix Linux does the multi-init job properly: its own repositories, init packages and ISOs for four inits. Doing it half-way would
be worse than not doing it, so Sunshine does not try. Our job is a safe, repairable Arch system with one init that we test
completely. If you want a non-systemd Arch, use [Artix](https://artixlinux.org/).

## What would break (counted in this repository on 2026-12-23)

| Part of Sunshine OS | Depends on systemd for |
|---|---|
| Tools and installer | 68 files in the overlay, packages and live image call `systemctl`; 10 call `journalctl` (doctor, diagnose, support report) |
| Background jobs | 58 service units, 13 timers, 4 path units and 4 sockets: update notifier, health and diagnose timers, snapshot hooks, `fstrim`, `paccache`, `reflector`, the Polaris firewall and hardening units |
| Recovery | the self-repair watchdog is a systemd setting (`system.conf.d/50-sunshine-watchdog.conf`, next to `panic=30`); boot guard, `sunshine-rescue` and the snapshot menu entries are driven by units and `systemctl` calls |
| Desktop | SDDM runs as a systemd service, and the Plasma, GNOME and Hyprland sessions use `logind` for seats, sessions and power |
| Sunshine OS Suns | Sirius, Eirwen (NixOS) and Midra (Gentoo stage 3 with the systemd profile) are all systemd systems |

Every one of these would need a second implementation and a second test matrix. The install matrix (301 cases for the Arch Suns)
and the break tests run one init; doubling them is not possible in the time we have, and an untested init is a promise we cannot keep.

## What this means for you

* Sunshine OS packages may use `systemd` units, `tmpfiles.d`, `sysusers.d` and `systemctl` without a fallback.
* We do not accept patches that add an alternative init to the installer unless they come with their own tested matrix and an owner.
* Sunshine does not remove or replace parts of systemd (no `systemd-free` flavor, no `elogind` swap).

## If you still want another init

1. Artix Linux (OpenRC, runit, s6, dinit) for the Arch way.
2. Void Linux (runit) for a different base.
3. Gentoo with OpenRC (Midra uses the systemd stage 3 and is not an OpenRC system).

## When we would revisit this

If someone owns an init flavor end to end: its own package set, its own update path, its own entries in the install matrix, and a
break-test report, and the Arch Suns stay green while they work. Until then the answer is no, and it is the honest one.
