"""tools/mkiso-profiles.sh with a stubbed mkarchiso: one full pass, then derived passes that reuse the airootfs tree."""
import os, stat, subprocess, textwrap
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "tools/mkiso-profiles.sh"

def run(tmp, profiles, parallel="2", **extra):
    bin_, work, prof, out = (tmp / n for n in ("bin", "work", "profile", "out"))
    for d in (bin_, work / "x86_64/airootfs/etc", prof / "airootfs", out):
        d.mkdir(parents=True, exist_ok=True)
    (work / "x86_64/airootfs/etc/os-release").write_text("x")
    (prof / "profiledef.sh").write_text("iso_name=x\niso_version=\"2026.12.23\"\ninstall_dir=\"arch\"\n"
                                        "file_permissions=( [\"/etc/shadow\"]=\"0:0:400\" )\n"
                                        "airootfs_image_tool_options=('-comp' 'xz')\n")
    (prof / "pacman.conf").write_text("")
    log = tmp / "calls.log"
    stub = textwrap.dedent(f"""\
        #!/usr/bin/env bash
        # stub mkarchiso: -w work -o out -L label profile
        while getopts vw:o:L: opt; do case $opt in w) w=$OPTARG;; o) o=$OPTARG;; L) l=$OPTARG;; esac; done; p=${{@: -1}}
        lvl=$(grep -o "level' '[0-9]*" $p/profiledef.sh | grep -o '[0-9]*$')
        echo "$w $l $lvl $(ls $w/iso 2>/dev/null | wc -l) $(ls $w/x86_64/airootfs/etc) $(cat $w/iso/arch/version 2>/dev/null)" >> {log}
        if [ "$lvl" = "${{FAIL_LEVEL:-}}" ] && [ -e "$w/base._make_packages" ]; then echo "forced failure $w" >&2; exit 4; fi
        mkdir -p $w/iso/arch/x86_64 $o; touch $w/base._make_packages $w/iso/arch/x86_64/airootfs.sfs
        echo "iso level $lvl label $l" > $o/sunshineos-2026.12.23-x86_64.iso
        """)
    (bin_ / "mkarchiso").write_text(stub); (bin_ / "mkarchiso").chmod(0o755)
    binder = bin_ / "bind"; binder.write_text('#!/bin/sh\nrmdir "$2" && ln -s "$1" "$2"\n'); binder.chmod(0o755)
    unbinder = bin_ / "unbind"; unbinder.write_text('#!/bin/sh\nrm "$1"\n'); unbinder.chmod(0o755)
    env = dict(os.environ, PATH=f"{bin_}:{os.environ['PATH']}", WORK=str(work), PROFILE_SRC=str(prof), OUTROOT=str(out),
               BIND_CMD=str(binder), UNBIND_CMD=str(unbinder), ISO_VERSION="2026.12.23", PROFILES=profiles, PARALLEL=parallel, KEEP_WORK="1", **extra)
    r = subprocess.run(["bash", str(SCRIPT)], env=env, capture_output=True, text=True, timeout=60)
    return r, out / "profiles", log

def test_four_profiles_share_one_airootfs(tmp_path):
    r, out, log = run(tmp_path, "standard,compact,performance,alpha")
    assert r.returncode == 0, r.stdout + r.stderr
    isos = sorted(p.name for p in out.glob("*.iso"))
    assert [i.split("-")[2] for i in isos] == ["alpha", "compact", "performance", "standard"]
    rows = {l.split("\t")[0]: l.split("\t") for l in (out / "profiles.tsv").read_text().splitlines()}
    assert {k: v[1] for k, v in rows.items()} == {"standard": "15", "compact": "22", "performance": "11", "alpha": "1"}
    labels = [v[4] for v in rows.values()]
    assert len(set(labels)) == 4 and all(len(l) <= 32 for l in labels)
    calls = log.read_text().splitlines()
    assert len(calls) == 4 and calls[0].split()[2] == "1"          # the full pass is the cheapest profile
    assert all(c.split()[3] == "1" for c in calls[1:])              # derived work dirs only pre-create the ISO version file
    assert all(c.split()[5] == "2026.12.23" for c in calls[1:])     # derived passes skip the shared-tree _make_version race
    assert all(c.split()[4] == "os-release" for c in calls)         # and see the one shared airootfs
    assert (tmp_path / "work/x86_64/airootfs/etc/os-release").exists()

def test_subset_and_unknown(tmp_path):
    r, out, _ = run(tmp_path, "compact")
    assert r.returncode == 0 and len(list(out.glob("*-compact-*.iso"))) == 1
    r, _, _ = run(tmp_path / "u", "bogus")
    assert r.returncode == 2

def test_one_profile_per_run_from_a_kept_pacstrap_tree(tmp_path):
    r, out, log = run(tmp_path, "standard")                        # run 1: the full pass, work tree kept
    assert r.returncode == 0 and len(list(out.glob("*-standard-*.iso"))) == 1
    assert not (tmp_path / "work/iso").exists()                    # the finished image's iso tree is not kept
    r, out, log = run(tmp_path, "compact", REUSE_WORK="1")         # run 2: derived from the same tree, standard stays
    assert r.returncode == 0, r.stdout + r.stderr
    assert sorted(p.name.split("-")[2] for p in out.glob("*.iso")) == ["compact", "standard"]
    calls = log.read_text().splitlines()
    assert len(calls) == 2 and calls[1].split()[3] == "1" and calls[1].split()[2] == "22"
    assert calls[1].split()[5] == "2026.12.23"

def test_failed_derived_pass_fails_the_build(tmp_path):
    r, out, _ = run(tmp_path, "standard,compact,performance,alpha", FAIL_LEVEL="22")
    assert r.returncode != 0, r.stdout + r.stderr
    names = [p.name.split("-")[2] for p in out.glob("*.iso")]
    assert "compact" not in names and "alpha" in names              # failed profile is not reported as complete
