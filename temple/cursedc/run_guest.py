#!/usr/bin/env python3
"""Translate the CursedC tool sources with the C translator c2holyc (C to HolyC), run them on a clean TempleOS in QEMU and compare
the serial output with the host build (gcc) and with the original HolyC functions.
usage: CURSEDC_SRC=<cursedc checkout> [CURSEDC_BIN=<dir with c2holyc>] python3 run_guest.py [--update-hc]
(needs ~/.cache/temple-vm/clean.qcow2, qemu, KVM). c2holyc is taken from CURSEDC_BIN, else from PATH, else CURSEDC_SRC/build.
CURSEDC_SRC supplies runtime/Libc.HC and tests/temple/Drv.HC. This runner is Python only because the Temple VM tooling (vm.py,
redsea.py) is; the translator itself needs no Python.
--update-hc rewrites the committed *.HC translations. The session runs under flock on ~/shrimp-work/locks/vm2.lock, 2 vCPU, 1 GB."""
import fcntl, os, pathlib, shutil, subprocess, sys, tempfile, time
HERE = pathlib.Path(__file__).resolve().parent
TOOLS = ["cmd", "undocheck", "updiff"]
sys.path.insert(0, str(HERE.parent))


def c2holyc():
    for d in (os.environ.get("CURSEDC_BIN"), os.path.join(os.environ.get("CURSEDC_SRC", ""), "build")):
        if d and os.access(os.path.join(d, "c2holyc"), os.X_OK):
            return os.path.join(d, "c2holyc")
    import shutil as sh
    return sh.which("c2holyc")


def join(tool):
    return (HERE / tool / f"{tool}.c").read_text() + (HERE / tool / f"{tool}_test.c").read_text()


def translate(tool):
    with tempfile.TemporaryDirectory() as d:
        f = pathlib.Path(d) / f"{tool}.c"
        f.write_text(join(tool))  # comments go in as they are: c2holyc reads them
        hc = subprocess.run([c2holyc(), "--print", "TPrint", str(f)], capture_output=True, text=True, check=True).stdout
    return hc.replace("CMain", "Main_" + tool.replace("-", "_"))  # one session loads all tools


def host_output(tool):
    with tempfile.TemporaryDirectory() as d:
        f = pathlib.Path(d) / "t.c"
        f.write_text(join(tool))
        subprocess.run(["gcc", "-w", "-include", "string.h", "-include", "stdio.h", "-o", d + "/t", str(f)], check=True)
        return subprocess.run([d + "/t"], capture_output=True, text=True, check=True).stdout


def main(argv):
    if "--update-hc" in argv:
        for t in TOOLS:
            (HERE / t / f"{t}.HC").write_text(translate(t))
        return 0
    import redsea
    work = pathlib.Path(tempfile.mkdtemp(prefix="cursedc-tools-"))
    st = work / "stage"; st.mkdir()
    shutil.copy(pathlib.Path(os.environ["CURSEDC_SRC"]) / "runtime/Libc.HC", st)
    shutil.copy(pathlib.Path(os.environ["CURSEDC_SRC"]) / "tests/temple/Drv.HC", st)
    shutil.copy(HERE / "oracle_Sunshine.HC", st / "Sunshine.HC"); shutil.copy(HERE / "oracle.HC", st)
    main_hc = '#include "T:/Drv.HC"\n#include "T:/Libc.HC"\n'
    for t in TOOLS:
        (st / f"{t}.HC").write_text(translate(t)); main_hc += f'#include "T:/{t}.HC"\n'
    main_hc += '#include "T:/Sunshine.HC"\n#include "T:/oracle.HC"\n'
    (st / "Main.HC").write_text(main_hc)
    iso = work / "run.iso"; redsea.build(st, iso)
    serial = work / "serial.txt"
    os.environ["TEMPLE_VM_DIR"] = str(work / "vm"); os.environ["TEMPLE_VM_SERIAL"] = str(serial)
    import vm
    cmd = vm.command

    def two_cpus(*a, **k):  # the shared vm.py asks for 4 vCPUs; this suite stays at 2
        r = cmd(*a, **k)
        r[r.index("-smp") + 1] = "2"
        return r
    vm.command = two_cpus
    expected = "".join(host_output(t) for t in TOOLS)
    lf = open("/home/tak/shrimp-work/locks/vm2.lock", "a")
    fcntl.flock(lf, fcntl.LOCK_EX)  # blocks until the VM lock is free
    t0 = time.time()
    try:
        vm.D.mkdir(parents=True)
        shutil.copy(pathlib.Path.home() / ".cache/temple-vm/clean.qcow2", vm.D / "disk.qcow2")
        vm.main(["start", "--cd", str(iso)])
        time.sleep(10); vm.main(["key", "1"]); time.sleep(35); vm.main(["key", "n"]); time.sleep(10)
        vm.main(["line", '#include "T:/Main.HC";'])
        want = expected.count("\n") + 10
        end = time.time() + 300
        while time.time() < end and (not serial.exists() or serial.read_text().count("\n") < want):
            time.sleep(5)
        time.sleep(3)
        vm.main(["shot", str(work / "result.png")])
    finally:
        vm.main(["stop"]); time.sleep(2); fcntl.flock(lf, fcntl.LOCK_UN)
    got = serial.read_text().replace("\r", "") if serial.exists() else ""
    n = len(expected)
    print(f"guest session {time.time() - t0:.0f} s, serial {len(got)} bytes, screenshot {work}/result.png")
    ok = got[:n] == expected
    oracle = got[n:]
    exp_oracle = "".join(l + "\n" for l in expected.splitlines() if l.startswith(("word ", "parent ")))
    # the word lines print before the parent lines in the oracle, the same order as in the tool tests
    o_words = [l for l in oracle.splitlines() if l.startswith("word ")]
    o_par = [l for l in oracle.splitlines() if l.startswith("parent ")]
    e_words = [l for l in exp_oracle.splitlines() if l.startswith("word ")]
    e_par = [l for l in exp_oracle.splitlines() if l.startswith("parent ")]
    print("host build == guest translation:", ok)
    print("original HolyC SunWord == translated:", o_words == e_words and len(e_words) == 5)
    print("original HolyC SunParent == translated:", o_par == e_par and len(e_par) == 5)
    if not ok:
        print("--- expected\n" + expected + "--- got\n" + got)
    shutil.copy(serial, HERE / "guest-serial.txt") if serial.exists() else None
    return 0 if ok and o_words == e_words and o_par == e_par else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
