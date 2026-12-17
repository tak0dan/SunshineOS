#!/usr/bin/env python3
"""End-to-end proof on a copy of the clean TempleOS disk (temple/INSTALL.md).

SelfTest, convert, reboot, play TOOM, reboot, undo. Screenshots land in out/temple-evidence/;
a person reads them. The one automatic check is that holding Up changed the game picture."""
import pathlib
import shutil
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import vm   # noqa: E402

ROOT = HERE.parent
CD = ROOT / "out" / "temple-convert.iso"
SHOTS = ROOT / "out" / "temple-evidence"


def shot(name):
    vm.main(["shot", str(SHOTS / f"{name}.png")])
    return (SHOTS / f"{name}.png").read_bytes()


def line(text, wait):
    vm.main(["line", text])
    time.sleep(wait)


def key(name, wait):
    vm.main(["key", name])
    time.sleep(wait)


def boot():
    """From the boot menu to the command line."""
    time.sleep(8)
    key("1", 30)    # drive C
    key("n", 8)     # no tour


def fresh():
    vm.main(["stop"])
    time.sleep(3)
    shutil.copyfile(vm.D / "clean.qcow2", vm.D / "disk.qcow2")
    vm.main(["start", "--cd", str(CD)])
    boot()


def reboot():
    vm.main(["reset"])
    boot()


def main():
    SHOTS.mkdir(parents=True, exist_ok=True)
    fresh()
    line('#include "T:/SelfTest.HC";', 40)
    shot("selftest")

    fresh()
    line('#include "T:/Convert.HC";', 180)
    shot("converted")

    reboot()
    line('#include "C:/Home/TOOM/SinglePlayer.HC";', 45)
    shot("toom-wad")            # freedoom1.wad is the only one offered
    key("esc", 90)
    shot("toom-menu")
    for wait in (8, 8, 60):     # new game, episode, skill
        key("ret", wait)
    level = shot("toom-level")
    vm.main(["hold", "1500", "up"])
    time.sleep(2)
    moved = shot("toom-moved")

    reboot()
    line('#include "C:/Temple/Undo.HC";', 40)
    line('DocClear;Dir("C:/Home/*");Dir("C:/Apps/*");', 6)
    shot("undone")
    vm.main(["stop"])
    if level == moved:
        raise SystemExit("e2e: the game picture did not change")
    print(f"e2e: done, read the screenshots in {SHOTS}")


if __name__ == "__main__":
    main()
