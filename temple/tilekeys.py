#!/usr/bin/env python3
"""Tiling key binds on screen: convert a copy of the clean disk, then workspace, movetoworkspace, movefocus, movewindow,
killactive, exec and the saved desktop choice across a reboot. Screenshots only; a person reads them.
  python3 temple/tilekeys.py OUT_DIR      (run inside: flock ~/shrimp-work/locks/vm.lock ...)"""
import json, os, pathlib, shutil, sys, tempfile, time

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))


def main(out):
    out = pathlib.Path(out); out.mkdir(parents=True, exist_ok=True)
    work = pathlib.Path(tempfile.mkdtemp(prefix="temple-keys-"))
    os.environ["TEMPLE_VM_DIR"] = str(work)
    import build_cd, fetch, vm
    manifest = [c for c in json.loads((HERE / "components.json").read_text()) if c["name"] != "toom"]
    for name in sorted({c["source"] for c in manifest} - {"local"}):
        fetch.fetch(name)
    cd = build_cd.build(manifest, fetch.CACHE, work / "convert.iso")
    disk = work / "disk.qcow2"
    shutil.copyfile(pathlib.Path.home() / ".cache/temple-vm/clean.qcow2", disk)
    n = [0]

    def shot(name):
        n[0] += 1
        vm.main(["shot", str(out / f"{n[0]:02d}-{name}.png")])

    def line(t, w=4):
        vm.main(["line", t]); time.sleep(w)

    def key(k, w=3, name=None):
        vm.main(["key", k]); time.sleep(w)
        if name: shot(name)

    def boot(tour=False):
        time.sleep(8); vm.wait_stable(10, 600); key("1", 30); vm.wait_stable(10, 600)
        if tour: key("n", 8)   # only the stock Once.HC asks; the converted one does not

    try:
        vm.main(["start", "--cd", str(cd), "--disk", str(disk)])
        boot(True)
        line('#include "T:/Convert.HC";', 20); vm.wait_stable(30, 1800); shot("converted")
        vm.main(["reset"]); boot()
        line('AutoComplete(0);', 3)   # its pop-up is a window of its own
        line('SunDesktop("tiling");', 6)
        line('Adam("tl_trace=1;TileStart;");', 4)
        for label in "ABC":
            key("ctrl+alt+e", 5); line(f'"WIN-{label}";', 2)
        shot("three-windows-ws1")
        key("ctrl+alt+i", 4, "workspace2-empty")
        key("ctrl+alt+e", 5); line('"WIN-D-on-ws2";', 2); shot("ws2-new-window")
        key("ctrl+alt+u", 4, "back-on-ws1-three-windows")
        key("ctrl+alt+shift+i", 4, "moved-focused-to-ws2-two-left")
        key("ctrl+alt+i", 4, "ws2-shows-moved-and-D")
        key("ctrl+alt+u", 4)
        key("ctrl+alt+j", 3, "movefocus-right")
        key("ctrl+alt+shift+j", 4, "movewindow-right")
        key("ctrl+alt+q", 4, "killactive-one-window-gone")
        key("ctrl+alt+r", 6, "exec-from-config-Dir")
        line('SunDesktop;', 4); shot("choice-before-reboot")
        line('TileStop;', 4); line('WinMax;', 3); line('DocClear;', 2); line('Dir("C:/Sun/*");', 3); shot("sun-dir")
        line('DocClear;U8 *b=FileRead("C:/Sun/tl.log");I64 n=StrLen(b);"%d\\n%s",n,b+(n>1900)*(n-1900);', 5); shot("trace-log")
        vm.main(["reset"]); boot()
        line('SunDesktop;', 4); shot("choice-after-reboot")
        line('AutoComplete(0);', 3)
        key("ctrl+alt+e", 5); key("ctrl+alt+e", 5, "after-reboot-two-terminals-tiled")
    finally:
        vm.main(["stop"])
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    main(sys.argv[1])
