# Asmodeus: the sun fully built on CursedC (Starmap entry, installer path and placeholder art done 2026-12-24 as beta; components are still Temple's, A0 not reached)

## What it is
A new sun: a Temple whose components are recompiled with CursedC, and whose OS is built with CursedC as far as each milestone allows. It shares Temple's art language (pixel-art tribute) with its own red-and-purple identity. Temple is not changed: it stays the TempleOS conversion in HolyC, with CursedC only as its integration layer for modern tools (task 17).

## Relation to Temple and CursedC
| | Temple | Asmodeus |
|---|---|---|
| Core | stock TempleOS, HolyC | TempleOS-compatible system built with CursedC |
| Components (package manager, tiling WM, tools, donor code from TinkerOS/Shrine/ZealOS) | HolyC as shipped | the **same sources**, recompiled with CursedC; no fork of the sources |
| Role of CursedC | integration layer for modern C/C++ tools | the build system of the whole sun |
| Installer path | `sunshine-temple-install`, hosted QEMU disk image | the same path with a different image name; no new installer code |
| Tools repo | `sunshine-tools-temple` | reuse it unchanged; Asmodeus-specific tools only if a difference shows up |

## Milestones (what each can honestly claim)
| | Needs | Asmodeus can claim |
|---|---|---|
| A0 | CursedC M1 finish (task 17 steps 1-2) | "Temple's own components, recompiled with CursedC, run on stock TempleOS": package manager, WM and tools pass the same QEMU suites as Temple. The kernel and compiler are still TempleOS's |
| A1 | CursedC M2 (C++ core) | components may be written in C++ as well; modern tools join without conversion by hand |
| A2 | CursedC M3 and a machine-code back end plus loader | the OS itself built from source by CursedC. Not claimable before this exists; do not write it on the site earlier |

Dependencies: CursedC repo milestones, Temple's QEMU test harness (`temple/e2e.py`), `temple/pkgrepo.py`, donor licences (DONORS.md applies unchanged), TOOM stays out of any ISO without a licence.

## Identity colours (derived with `~/Projects/design-math/designmath.py`, OKLCH)
Existing hues (OKLCH): Temple #ff5555 = L0.68 C0.21 h24; Canopus #a566ff = h299; Priorus #c070c5 = h325. Rule used: place the primary hue in the middle of the largest free arc between neighbours: the arc from Priorus (325) through 0 to Temple (24) is 59°, midpoint **355°**. Lightness is pulled down to L0.52 (Temple is 0.68) so it is clearly not Temple's red; accent purple at L0.40, h305 (Canopus/Priorus are L0.65, the lightness gap keeps them apart).

| Role | Hex | OKLCH | How |
|---|---|---|---|
| color (crimson) | `#b8196f` | 0.52 / 0.20 / 355 | `oklch(0.52,0.20,355)`, chroma reduced to gamut only if needed |
| accent (purple) | `#5e218f` | 0.40 / 0.17 / 305 | `oklch(0.40,0.17,305)` |
| text-safe crimson on `#14101a` | `#da408b` | same hue and chroma, L raised | `fit_contrast(color, bg, 4.5)` |
| text-safe purple on `#14101a` | `#9a62d2` | same | `fit_contrast(accent, bg, 4.5)` |

Caveat: hue 355 reads as raspberry-crimson, not pure red; a redder primary (h about 10) would sit within 15° of Temple. If the owner wants it redder, rerun the same two lines with the new hue; nothing else changes. Contrast of primary against the dark bg raw: 3.0 (large text only), hence the text-safe variants.

## Starmap flavor placeholder (do not add yet)
`pkgs/sunshine-starmap/flavors/asmodeus.json`, same schema as `temple.json`: `id asmodeus`, `name Asmodeus`, `tagline "Temple, recompiled: built on CursedC"`, `available false`, `stability alpha`, `network_required true`, `order` after Temple, `color #b8196f`, `accent #5e218f`, map position near Temple (about x 0.95, y 0.66, magnitude 0.6; to be tuned with the map), `connected_to ["temple"]`, packages `qemu-system-x86, qemu-ui-gtk`, `needs_network` as Temple's. Flip to `available: true` only after A0 passes the Temple QEMU suites.

## Art to come (sunshineos-wallpapers conventions)
Logo (pixel-art, shared language with Temple's, red-purple palette above), 5 wallpapers, 6-item collection, built with the same generator rules as the existing collections; check the remote log of sunshineos-wallpapers before replacing anything.
