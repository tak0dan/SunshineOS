# Temple sun: what is left after the beta

Beta built and tested in QEMU (see `temple/README.md`). Open:
- Run `temple/image.py` and the Calamares path (`sunshine-temple-install`, hooks in `profile/airootfs`) end to end (`temple/` is now copied into the live image by `tools/sync-overlay.sh` and the preflight fetches QEMU; the run itself is the open part, plan in `docs/STABLE-CRITERIA.md`). Only then set `available: true` in `pkgs/sunshine-starmap/flavors/temple.json`.
- Tiling WM: show workspace hiding, `movefocus`, `movewindow`, `killactive` on screen; show the saved choice surviving a reboot (the boot hook is in `payload/Home/HomeSys.HC`); a real minimise instead of parking.
- `exec` runs only a terminal; real keys beyond Ctrl+Alt+letter would need a keyboard hook (a `KeyDevAdd` filter froze the system in QEMU).
- Package manager: version comparison beyond string order, dependencies, removal of empty directories, signatures (hash pins only today).
- Pin `sunshine-tools-temple` as a component once its repository fix is released.
- Real hardware (BIOS, USB) is out of scope for the beta.
- `sunshine-tools-temple`: its fix (boot kernel path, test ternary; QEMU suite all PASS) is committed locally as f932b60 and **not pushed**. After the push, add to `temple/sources.json` (`commit` = the pushed id) and `temple/components.json` (`{"name":"sunshine-tools","source":"sunshine-tools-temple","from":"HolyC","to":"/Sunshine","exclude":[],"license":"Unlicense"}`), and extend `test_sources_are_pinned`.
