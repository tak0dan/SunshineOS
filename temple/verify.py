#!/usr/bin/env python3
"""Beta check of a Temple disk image (temple/image.py): boot, network, package manager, tiling, reboot. Screenshots only:
a person reads them.   python3 temple/verify.py IMAGE.img OUT_DIR      (run it inside the shared VM slot lock)
The image is copied first; the original stays as built. A host http server on :8000 serves a test repository to the guest."""
import http.server
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import threading
import time

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))


def main(image, out):
    out = pathlib.Path(out)
    out.mkdir(parents=True, exist_ok=True)
    work = pathlib.Path(tempfile.mkdtemp(prefix="temple-verify-"))
    os.environ["TEMPLE_VM_DIR"] = str(work)
    import pkgrepo, vm
    disk = work / "disk.img"
    shutil.copyfile(image, disk)
    repo = work / "web" / "repo"
    repo.mkdir(parents=True)
    pkgrepo.build(HERE.parent / "test" / "testrepo", repo)
    handler = lambda *a, **k: http.server.SimpleHTTPRequestHandler(*a, directory=str(work / "web"), **k)
    http.server.ThreadingHTTPServer.allow_reuse_address = True
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 8000), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    n = [0]

    def shot(name):
        n[0] += 1
        vm.main(["shot", str(out / f"{n[0]:02d}-{name}.png")])

    def line(text, wait=4):
        vm.main(["line", text])
        time.sleep(wait)

    def boot(label):
        time.sleep(5)
        vm.wait_stable(10, 600)
        shot(f"{label}-boot-menu")
        vm.main(["key", "1"])
        time.sleep(5)
        vm.wait_stable(15, 900)
        shot(f"{label}-after-menu")
        vm.main(["key", "n"])                  # the tour question, if it is there
        time.sleep(6)
        shot(f"{label}-desktop")

    try:
        vm.main(["start", "--disk", str(disk), "--net", "user,model=pcnet"])
        boot("first")
        line('Dir("C:/Sun/*");Dir("C:/Temple/*");', 5); shot("converted-files")
        line("SunDesktop;", 3); shot("desktop-choice")
        line("SunNet;", 40); shot("network-up")
        line('Spkg("search","");', 15); shot("pkg-search")
        line('Spkg("install","hello");', 20); shot("pkg-install")
        line('Spkg("list");', 5); shot("pkg-list")
        line('Spkg("remove","hello");', 10); shot("pkg-remove")
        line('SunDesktop("tiling");', 6); shot("tiling-on")
        for i in (1, 2):
            vm.main(["key", "ctrl+alt+t"]); time.sleep(5); shot(f"tiling-window-{i}")
        vm.main(["key", "ctrl+alt+j"]); time.sleep(2); shot("tiling-movefocus")
        vm.main(["key", "ctrl+alt+shift+j"]); time.sleep(3); shot("tiling-movewindow")
        vm.main(["key", "ctrl+alt+shift+i"]); time.sleep(3); shot("tiling-to-workspace-2")
        vm.main(["key", "ctrl+alt+i"]); time.sleep(3); shot("tiling-workspace-2")
        vm.main(["key", "ctrl+alt+u"]); time.sleep(3); shot("tiling-workspace-1")
        vm.main(["key", "ctrl+alt+q"]); time.sleep(3); shot("tiling-killactive")
        vm.main(["reset"])
        boot("second")
        line("SunDesktop;", 3); shot("choice-after-reboot")
        line('SunDesktop("temple");', 5); shot("back-to-temple")
    finally:
        vm.main(["stop"])
        server.shutdown()
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    main(*sys.argv[1:])
