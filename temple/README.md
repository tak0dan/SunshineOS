# Temple: a Sunshine OS sun that converts TempleOS

A CD that adds components to a fresh, pure TempleOS V5.03, and can take them back out.
Milestone 1: TOOM (with Freedoom) and TinkerOS Minesweeper.

**Do not publish the CD.** TOOM has no licence; the image is for local testing until its authors agree.

## Build

    python3 temple/build_cd.py out/temple-convert.iso

Fetches the pinned sources (`temple/sources.json`) and writes a RedSea CD. TempleOS V5.03 has no
ISO9660 file system, so ordinary ISO tools cannot make this disc (`temple/redsea.py` does).

## Convert

In TempleOS, with the CD in drive T: (use the letter your CD drive has):

    #include "T:/Convert.HC";

Then start TOOM with `#include "C:/Home/TOOM/SinglePlayer.HC";`.

The conversion backs up every file it would overwrite into `C:/Temple/Backup` and writes the whole
of `C:/Temple/Undo.HC` before the first copy. Running it again changes nothing. A conversion that
stopped half-way must be undone before it can run again.

## Undo

    #include "C:/Temple/Undo.HC";

Works without the CD. Files you added to the new directories stay, and so do those directories.
Changes you made to files the conversion installed are lost.

## Test

    python3 -m unittest discover -s test -p test_temple.py    # host
    python3 temple/e2e.py                                     # VM, needs clean.qcow2 (INSTALL.md)

`SelfTest.HC` on the CD checks the converter inside TempleOS on a scratch directory.
`e2e.py` saves screenshots to `out/temple-evidence/` for a person to read.

## Known limits

- TempleOS `FileRead`/`FileWrite` decompress and recompress `.Z` files, so backing up and restoring a `.Z`
  file keeps its content but not necessarily its compressed bytes. No current component touches a `.Z` file.
- `Undo.HC` is written with one `FileWrite`; power loss during that write leaves a truncated file, and
  Convert then refuses to run until it is undone or `C:/Temple` is deleted by hand.

## Not tested

Real hardware; a CD drive other than T:; a disk that fills up mid-copy; power loss during
conversion or undo; TOOM sound, mouse, saving and multiplayer; playing Minesweeper.
