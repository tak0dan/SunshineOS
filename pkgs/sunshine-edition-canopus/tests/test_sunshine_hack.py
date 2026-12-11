"""Tests of sunshine-hack (not shipped). Run: python3 -m unittest discover -s tests   inside the package source directory.
Docker, git, qemu are stubs that log their calls; nothing is built or booted."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SRC = Path(__file__).resolve().parent.parent
TOOL = SRC / "bin" / "sunshine-hack"
DATA = SRC / "data" / "canopus"


class Env:
    def __init__(self, tools=("docker", "git", "qemu-system-x86_64", "qemu-img", "virtiofsd")):
        self.tmp = Path(tempfile.mkdtemp())
        self.home = self.tmp / "home"; (self.home / "Projects").mkdir(parents=True)
        self.bin = self.tmp / "bin"; self.bin.mkdir()
        self.log = self.tmp / "calls.log"
        for t in tools:
            self.stub(t)
        (self.bin / "bash").symlink_to("/usr/bin/bash")
        for c in ("mkdir", "rm", "cat", "install", "cp", "chmod"):
            (self.bin / c).symlink_to(f"/usr/bin/{c}")
        (self.bin / "python3").symlink_to(sys.executable)
        self.proj = self.home / "Projects/SunshineOS"
        (self.proj / "test").mkdir(parents=True); (self.proj / ".git").mkdir(); (self.proj / "docs").mkdir()
        for f in ("make-iso.sh", "build.sh"):
            (self.proj / f).write_text("#!/bin/sh\n")
        (self.proj / "Dockerfile").write_text("FROM scratch\n")
        (self.proj / "VERSION").write_text("1.2\n")
        (self.proj / "test/test_ok.py").write_text("import unittest\nclass T(unittest.TestCase):\n    def test(self): pass\n")
        (self.proj / "test/test_bad.py").write_text("import unittest\nclass T(unittest.TestCase):\n    def test(self): self.fail('x')\n")
        (self.proj / "test/static.sh").write_text("#!/bin/sh\necho static ran\n")
        (self.proj / "docs/RELEASING.md").write_text("# R\n\n## Publishing a release (the normal way)\n\n1. Bump.\n2. Build.\n\n## Next\nignored\n")

    def stub(self, name):
        f = self.bin / name
        extra = {"qemu-img": 'for last; do :; done; : > "$last"\n',
                 "virtiofsd": 'for a; do case "$a" in --socket-path=*) : > "${a#*=}";; esac; done\n',
                 "docker": '[ "$1 $2" = "image inspect" ] && echo "104857600 2026-01-01T00:00:00.000000000Z"\n'}.get(name, "")
        f.write_text(f'#!/bin/sh\necho "{name} $*" >> "{self.log}"\n{extra}exit 0\n')
        f.chmod(0o755)

    def run(self, *args, cwd=None, extra=None):
        env = {"HOME": str(self.home), "PATH": str(self.bin), "SUNSHINE_HACK_DATA": str(DATA), "LANG": "C", "USER": "tester"}
        env.update(extra or {})
        return subprocess.run([sys.executable, "-I", str(TOOL), *args], capture_output=True, text=True, env=env, cwd=cwd or self.tmp)

    def calls(self):
        return self.log.read_text() if self.log.exists() else ""


class Tests(unittest.TestCase):
    def test_help(self):
        e = Env()
        for sub in ([], ["setup"], ["builder"], ["test"], ["iso"], ["vm"], ["release-check"], ["access"], ["envrc"], ["component"], ["fs"], ["wsl"], ["store"], ["image"], ["workspace"], ["wine"]):
            r = e.run(*sub, "--help")
            self.assertEqual(r.returncode, 0, (sub, r.stderr)); self.assertIn("usage", r.stdout)

    def test_repos_toml_valid_and_complete(self):
        import tomllib
        repos = tomllib.loads((DATA / "repos.toml").read_text())["repo"]
        names = [r["name"] for r in repos]
        self.assertEqual(len(names), len(set(names)))
        self.assertEqual(sum(bool(r.get("hub")) for r in repos), 1)
        for r in repos:
            self.assertRegex(r["url"], r"^https://github\.com/tak0dan/[A-Za-z0-9._-]+$")
        # every tak0dan url= of the project's own PKGBUILDs is listed, when run inside the checkout
        pk = SRC.parent
        if (pk / "sunshine-starmap/PKGBUILD").exists():
            import re
            for f in pk.glob("*/PKGBUILD"):
                m = re.search(r'^url=["\'](https://github\.com/tak0dan/[^"\']+)', f.read_text(), re.M)
                if m and "sunshine-edition" not in str(f):
                    self.assertIn(m.group(1), [r["url"] for r in repos], str(f))

    def test_setup_clone_and_keep(self):
        e = Env()
        (e.home / "Projects/spkg/.git").mkdir(parents=True)
        r = e.run("setup")
        self.assertEqual(r.returncode, 0, r.stderr)
        c = e.calls()
        self.assertIn(f"git clone https://github.com/tak0dan/sunshine-keyring {e.home}/Projects/sunshine-keyring", c)
        self.assertNotIn("clone https://github.com/tak0dan/spkg ", c)
        self.assertIn("= spkg", r.stdout)
        e.log.unlink(); e.run("setup", "--update", "--only", "spkg")
        self.assertIn("pull --ff-only", e.calls())

    def test_setup_dry_and_list(self):
        e = Env()
        self.assertEqual(e.run("setup", "--dry-run").returncode, 0); self.assertEqual(e.calls(), "")
        self.assertIn("SunshineOS", e.run("setup", "--list").stdout)
        self.assertEqual(e.run("setup", "--only", "nope").returncode, 1)

    def test_builder(self):
        e = Env()
        self.assertEqual(e.run("builder", "--pull", cwd=e.proj).returncode, 0)
        self.assertIn("docker build --pull -t sunshineos-builder .", e.calls())
        self.assertEqual(Env(tools=()).run("builder").returncode, 1)

    def test_no_project(self):
        e = Env(); import shutil; shutil.rmtree(e.proj)
        r = e.run("test"); self.assertEqual(r.returncode, 1); self.assertIn("no SunshineOS checkout", r.stderr)

    def test_test_runs_and_reports(self):
        e = Env()
        r = e.run("test", cwd=e.proj)
        self.assertEqual(r.returncode, 1)
        self.assertRegex(r.stdout, r"ok\s+test_ok.py"); self.assertRegex(r.stdout, r"FAIL\s+test_bad.py"); self.assertRegex(r.stdout, r"ok\s+static.sh")
        r = e.run("test", "ok", cwd=e.proj); self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertNotIn("static.sh", r.stdout.split("not run here")[0].split("\n\n")[-1])
        self.assertEqual(e.run("test", "zzz", cwd=e.proj).returncode, 1)

    def test_iso_env(self):
        e = Env()
        r = e.run("iso", "--fast", "--edition", "Sirius", "--zstd", "15", "--cache", "/x/c", "--repo-src", "/x/b", "--dry-run", cwd=e.proj)
        self.assertEqual(r.returncode, 0)
        for s in ("FAST=1", "SUNSHINE_EDITION=Sirius", "ZSTD_LEVEL=15", "SUNSHINE_CACHE=/x/c", "SUNSHINE_REPO_SRC=/x/b", "./make-iso.sh"):
            self.assertIn(s, r.stdout)
        self.assertIn("./build.sh", e.run("iso", "--build-only", "--dry-run", cwd=e.proj).stdout)
        self.assertEqual(e.calls(), "")

    def test_iso_runs_script_with_env(self):
        e = Env(); (e.proj / "make-iso.sh").write_text('#!/bin/sh\necho "FAST=$FAST ED=$SUNSHINE_EDITION" > "$0.out"\n'); (e.proj / "make-iso.sh").chmod(0o755)
        r = e.run("iso", "--fast", "--edition", "Sol", cwd=e.proj)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual((e.proj / "make-iso.sh.out").read_text().strip(), "FAST=1 ED=Sol")

    def test_vm_iso(self):
        e = Env()
        r = e.run("vm", "--iso", cwd=e.proj); self.assertEqual(r.returncode, 1); self.assertIn("no ISO", r.stderr)
        (e.proj / "out/fast").mkdir(parents=True); iso = e.proj / "out/fast/a.iso"; iso.write_text("x")
        r = e.run("vm", "--iso", "--uefi", "--snapshot", cwd=e.proj)
        if not any(Path(p).is_file() for p in ("/usr/share/edk2/x64/OVMF_CODE.4m.fd", "/usr/share/OVMF/OVMF_CODE_4M.fd", "/usr/share/edk2-ovmf/x64/OVMF_CODE.4m.fd")):
            self.skipTest("no OVMF on this host")
        self.assertEqual(r.returncode, 0, r.stderr)
        c = e.calls()
        self.assertIn("qemu-img create -f qcow2", c); self.assertIn(f"-cdrom {iso}", c); self.assertIn("OVMF_CODE", c); self.assertIn("-snapshot", c)
        self.assertTrue((e.proj / "test/tmp/hack-OVMF_VARS.fd").exists())
        e.log.unlink(); r = e.run("vm", "--iso", str(iso), "--bios", "--headless", cwd=e.proj)
        self.assertEqual(r.returncode, 0, r.stderr); self.assertNotIn("pflash", e.calls()); self.assertIn("-nographic", e.calls())

    # ---- direct boot of the unpacked filesystem
    def rootfs(self, e, kernel=True):
        (e.proj / "out/rootfs/usr/lib/modules/6.9.1-arch1").mkdir(parents=True)
        (e.proj / "out/rootfs/usr/lib/modules/6.9.1-arch1/vmlinuz").write_text("K")
        if kernel:
            (e.proj / "out/rootfs-boot").mkdir(parents=True)
            (e.proj / "out/rootfs-boot/vmlinuz").write_text("K"); (e.proj / "out/rootfs-boot/initramfs.img").write_text("I")

    def vfsd(self, e):
        return {"SUNSHINE_VIRTIOFSD": str(e.bin / "virtiofsd")}

    def test_vm_needs_rootfs_and_boot_files(self):
        e = Env()
        r = e.run("vm", cwd=e.proj, extra=self.vfsd(e)); self.assertEqual(r.returncode, 1); self.assertIn("fs build", r.stderr)
        self.rootfs(e, kernel=False)
        r = e.run("vm", cwd=e.proj, extra=self.vfsd(e)); self.assertEqual(r.returncode, 1); self.assertIn("fs initramfs", r.stderr)

    def test_vm_virtiofs_overlay(self):
        e = Env(); self.rootfs(e)
        r = e.run("vm", cwd=e.proj, extra=self.vfsd(e)); self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        c = e.calls()
        self.assertIn(f"-kernel {e.proj}/out/rootfs-boot/vmlinuz -initrd {e.proj}/out/rootfs-boot/initramfs.img", c)
        self.assertIn("root=sunshine_root rootfstype=virtiofs rw sunshine_overlay=1 console=tty0", c)
        self.assertIn("vhost-user-fs-pci,chardev=char0,tag=sunshine_root", c); self.assertIn("memory-backend-memfd,id=mem,size=4096M,share=on", c)
        self.assertIn("virtiofsd --socket-path=", c); self.assertIn(f"--shared-dir={e.proj}/out/rootfs", c); self.assertIn("--readonly", c)
        self.assertNotIn("pflash", c); self.assertNotIn("qemu-img", c)   # direct boot: no firmware, no disk

    def test_vm_write_mode(self):
        e = Env(); self.rootfs(e)
        r = e.run("vm", "--write", "--headless", "--ssh-port", "2222", "--memory", "2048", "--smp", "2", "--disk", "--snapshot", cwd=e.proj, extra=self.vfsd(e))
        self.assertEqual(r.returncode, 0, r.stderr)
        c = e.calls()
        self.assertIn("sunshine_overlay=0 console=ttyS0", c); self.assertNotIn("--readonly", c); self.assertIn("-nographic", c)
        self.assertIn("hostfwd=tcp::2222-:22", c); self.assertIn("-m 2048M", c); self.assertIn("-smp 2", c); self.assertIn("size=2048M", c)
        self.assertIn("qemu-img create -f qcow2", c); self.assertIn("-snapshot", c); self.assertIn("READ-WRITE", r.stdout)

    def test_vm_9p_fallback(self):
        e = Env(); self.rootfs(e)
        r = e.run("vm", cwd=e.proj, extra={"SUNSHINE_VIRTIOFSD": "none"}); self.assertEqual(r.returncode, 0, r.stderr)
        c = e.calls()
        self.assertIn("rootfstype=9p rootflags=trans=virtio,version=9p2000.L,msize=1048576 rw sunshine_overlay=1", c)
        self.assertIn(f"-virtfs local,path={e.proj}/out/rootfs,mount_tag=sunshine_root,security_model=none,id=root9p,readonly=on", c)
        self.assertNotIn("virtiofsd", c); self.assertIn("virtiofsd not used", r.stdout)
        e.log.unlink(); r = e.run("vm", "--9p", "--write", cwd=e.proj, extra=self.vfsd(e))
        self.assertIn("mount_tag=sunshine_root,security_model=none,id=root9p", e.calls()); self.assertNotIn("readonly=on", e.calls())

    def test_vm_virtiofsd_missing_socket_fails(self):
        e = Env(); self.rootfs(e); (e.bin / "virtiofsd").write_text("#!/bin/sh\nexit 1\n")
        r = e.run("vm", cwd=e.proj, extra=self.vfsd(e)); self.assertEqual(r.returncode, 1); self.assertIn("virtiofsd did not start", r.stderr)

    def test_vm_dry_run_starts_nothing(self):
        e = Env(); self.rootfs(e)
        r = e.run("vm", "--dry-run", cwd=e.proj, extra=self.vfsd(e)); self.assertEqual(r.returncode, 0)
        self.assertEqual(e.calls(), ""); self.assertIn("vhost-user-fs-pci", r.stdout)

    def test_vm_live_shares_effective_overlay(self):
        e = Env(); self.rootfs(e); (e.bin / "rsync").symlink_to("/usr/bin/rsync"); p = e.proj
        (p / "overlay/system/etc").mkdir(parents=True); (p / "overlay/system/etc/a").write_text("default"); (p / "overlay/skel").mkdir(parents=True); (p / "overlay/skel/.rc").write_text("s")
        (p / "components.toml").write_text('[[component]]\nid="overlay-system"\ndescription="x"\nkind="tree"\ndefault="overlay/system"\ntarget="profile/airootfs"\n'
                                           '[[component]]\nid="overlay-skel"\ndescription="x"\nkind="tree"\ndefault="overlay/skel"\ntarget="profile/airootfs/etc/skel"\n')
        mine = e.tmp / "mine"; (mine / "etc").mkdir(parents=True); (mine / "etc/a").write_text("mine"); (mine / "etc/b").write_text("b")
        (p / "components.local.toml").write_text(f'[[component]]\nid="overlay-system"\nsource="{mine}"\n')
        r = e.run("vm", "--live", cwd=p, extra=self.vfsd(e)); self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn(f"-virtfs local,path={p}/build/live-overlay,mount_tag=sunshine_overlay,security_model=none,readonly=on", e.calls())
        self.assertEqual((p / "build/live-overlay/etc/a").read_text(), "mine"); self.assertEqual((p / "build/live-overlay/etc/skel/.rc").read_text(), "s")
        self.assertIn("sudo mount -t 9p -o trans=virtio,version=9p2000.L sunshine_overlay /mnt && sudo rsync -a --no-owner --no-group /mnt/ /", r.stdout)

    def test_fs_sync_exclusive_and_override(self):
        e = Env(); self.rootfs(e); (e.bin / "rsync").symlink_to("/usr/bin/rsync"); p = e.proj
        (p / "overlay/system/etc").mkdir(parents=True); (p / "overlay/system/etc/a").write_text("default"); (p / "overlay/system/etc/old").write_text("old")
        (p / "overlay/skel").mkdir(parents=True); (p / "overlay/skel/.rc").write_text("s")
        (p / "catalogue").mkdir(); (p / "catalogue/apps.toml").write_text("cat")
        (p / "components.toml").write_text("".join(f'[[component]]\nid="{i}"\ndescription="x"\nkind="{k}"\ndefault="{d}"\ntarget="{t}"\n' for i, k, d, t in (
            ("overlay-system", "tree", "overlay/system", "profile/airootfs"), ("overlay-skel", "tree", "overlay/skel", "profile/airootfs/etc/skel"),
            ("app-catalogue", "file", "catalogue/apps.toml", "profile/airootfs/usr/share/sunshine/catalogue.toml"))))
        r = e.run("fs", "sync", cwd=p); self.assertEqual(r.returncode, 0, r.stderr)
        root = p / "out/rootfs"
        self.assertEqual((root / "etc/a").read_text(), "default"); self.assertEqual((root / "etc/skel/.rc").read_text(), "s"); self.assertEqual((root / "usr/share/sunshine/catalogue.toml").read_text(), "cat")
        mine = e.tmp / "mine"; (mine / "etc").mkdir(parents=True); (mine / "etc/a").write_text("mine")
        (p / "components.local.toml").write_text(f'[[component]]\nid="overlay-system"\nsource="{mine}"\nexclusive=true\n')
        r = e.run("fs", "sync", cwd=p); self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual((root / "etc/a").read_text(), "mine"); self.assertFalse((root / "etc/old").exists()); self.assertIn("exclusive", r.stdout)
        self.assertEqual((p / "overlay/system/etc/a").read_text(), "default")   # the checkout is never touched
        self.assertEqual(e.run("fs", "sync", "--rootfs", str(e.tmp / "none"), cwd=p).returncode, 1)

    def test_fs_build_exports_env(self):
        e = Env(); p = e.proj
        (p / "make-iso.sh").write_text('#!/bin/sh\necho "FAST=$FAST EXPORT=$EXPORT_ROOTFS" > "$0.out"\n'); (p / "make-iso.sh").chmod(0o755)
        r = e.run("fs", "build", "--fast", cwd=p); self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual((p / "make-iso.sh.out").read_text().strip(), "FAST=1 EXPORT=1"); self.assertIn("did not leave", r.stdout)
        self.assertEqual(e.run("fs", "build", "--dry-run", cwd=p).returncode, 0)

    def test_fs_export(self):
        e = Env(); (e.proj / "out").mkdir(); (e.proj / "out/x.iso").write_text("i")
        r = e.run("fs", "export", cwd=e.proj); self.assertEqual(r.returncode, 0, r.stderr)
        c = e.calls(); self.assertIn("docker run --rm -v", c); self.assertIn("x.iso:/iso.iso:ro", c); self.assertIn("unsquashfs -f -d /out/rootfs", c); self.assertIn("arch/x86_64/airootfs.sfs", c)
        self.assertIn(f"chown -R {os.getuid()}:{os.getgid()} /out/rootfs", c)
        self.rootfs(e); self.assertEqual(e.run("fs", "export", cwd=e.proj).returncode, 1)
        e.log.unlink(); self.assertEqual(e.run("fs", "export", "--force", "--keep-owner", cwd=e.proj).returncode, 0); self.assertNotIn("chown", e.calls())

    def test_fs_initramfs(self):
        e = Env(); self.rootfs(e, kernel=False)
        r = e.run("fs", "initramfs", cwd=e.proj, extra={}); self.assertEqual(r.returncode, 0, r.stderr)
        c = e.calls()
        self.assertIn("mkinitcpio -r /rootfs -k 6.9.1-arch1 -c /devroot/mkinitcpio-devroot.conf -g /out/initramfs.img", c)
        self.assertIn("cp -r /devroot/initcpio/. /usr/lib/initcpio/", c)
        self.assertIn(f"{e.proj}/out/rootfs:/rootfs:ro", c); self.assertIn(f"{e.proj}/out/rootfs-boot:/out", c); self.assertIn(f"{DATA}:/devroot:ro", c)
        self.assertEqual((e.proj / "out/rootfs-boot/vmlinuz").read_text(), "K")

    def test_devroot_files(self):
        for f in ("install/sunshine-devroot", "hooks/sunshine-devroot"):
            self.assertEqual(subprocess.run(["bash", "-n", str(DATA / "initcpio" / f)]).returncode, 0)
        conf = (DATA / "mkinitcpio-devroot.conf").read_text()
        for m in ("virtio_pci", "virtio_blk", "virtio_net", "virtiofs", "9p", "9pnet_virtio", "overlay", "sunshine-devroot"):
            self.assertIn(m, conf)
        self.assertEqual(subprocess.run(["bash", "-n", str(SRC / "bin/sunshine-devsync")]).returncode, 0)

    def test_devsync_refuses_outside_vm(self):
        e = Env(tools=()); (e.bin / "systemd-detect-virt").write_text("#!/bin/sh\necho none\nexit 1\n"); (e.bin / "systemd-detect-virt").chmod(0o755)
        r = subprocess.run(["bash", str(SRC / "bin/sunshine-devsync")], capture_output=True, text=True, env={"PATH": f"{e.bin}:/usr/bin"})
        self.assertEqual(r.returncode, 1); self.assertIn("not a virtual machine", r.stderr)

    def test_devsync_keeps_guest_ownership(self):
        self.assertIn("rsync -a --no-owner --no-group", (SRC / "bin/sunshine-devsync").read_text())

    def test_iso_with_live_has_the_share_or_says_why(self):
        e = Env(); iso = e.tmp / "a.iso"; iso.write_text("x")
        (e.proj / "components.toml").write_text("".join(f'[[component]]\nid="{c}"\nkind="tree"\ndefault="{c}"\n' for c in ("overlay-system", "overlay-skel")))
        for c in ("overlay-system", "overlay-skel"):
            (e.proj / c).mkdir()
        r = e.run("vm", "--iso", str(iso), "--bios", "--live", "--dry-run", cwd=e.proj)
        self.assertEqual(r.returncode, 0, r.stderr); self.assertIn("sunshine_overlay", r.stdout)
        r = e.run("vm", "--iso", str(iso), "--bios", "--live", "--dry-run", cwd=(e.proj / "make-iso.sh").unlink() or e.tmp)
        self.assertIn("without the live share", r.stderr)

    def test_component_wraps_script(self):
        e = Env(); (e.proj / "tools").mkdir()
        (e.proj / "tools/apply-components.sh").write_text(f'#!/bin/sh\necho "components $*" >> "{e.log}"\n')
        self.assertEqual(e.run("component", "list", cwd=e.proj).returncode, 0)
        self.assertEqual(e.run("component", "swap", "app-catalogue", "/x/c.toml", cwd=e.proj).returncode, 0)
        self.assertEqual(e.run("component", "swap", "overlay-system", "git+https://h/r.git#v1", "--exclusive", "--no-apply", cwd=e.proj).returncode, 0)
        self.assertEqual(e.run("component", "reset", "all", cwd=e.proj).returncode, 0); self.assertEqual(e.run("component", "apply", cwd=e.proj).returncode, 0)
        c = e.calls().splitlines()
        self.assertEqual(c, ["components list", "components set app-catalogue /x/c.toml", "components apply", "components set overlay-system git+https://h/r.git#v1 --exclusive",
                             "components reset all", "components apply"])
        self.assertEqual(e.run("component", "swap", "only-one", cwd=e.proj).returncode, 1)

    def test_wsl(self):
        e = Env(); p = e.proj
        (p / "sunshineos-wsl-build.sh").write_text('#!/bin/sh\nout=out; [ "$1" = --output ] && out=$2\nmkdir -p "$out"; echo z > "$out/sunshineos.rootfs.tar.zst"\n'); (p / "sunshineos-wsl-build.sh").chmod(0o755)
        r = e.run("wsl", "--output", str(e.tmp / "w"), cwd=p); self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue((e.tmp / "w/sunshineos.rootfs.tar.zst").exists()); self.assertIn("wsl --import SunshineOS", r.stdout)
        self.assertEqual(e.run("wsl", cwd=p).returncode, 0); self.assertTrue((p / "out/sunshineos.rootfs.tar.zst").exists())

    def make_store(self, e):
        s = e.tmp / "sunshine-store"; (s / "src").mkdir(parents=True); (s / "src/app.py").write_text("import sys\nprint('store', sys.argv[1:])\n"); (s / "tests").mkdir()
        (s / "tests/test_x.py").write_text("import unittest\nclass T(unittest.TestCase):\n    def test(self): pass\n"); return s

    def test_store_run_and_test(self):
        e = Env(tools=()); s = self.make_store(e)
        r = e.run("store", "run", "--source", str(s), cwd=e.proj)
        self.assertEqual(r.returncode, 0, r.stderr); self.assertIn("store []", r.stdout)
        r = e.run("store", "test", "--source", str(s), cwd=e.proj); self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(e.run("store", "run", "--source", str(e.tmp / "nothing"), cwd=e.proj).returncode, 1)

    def test_store_build_from_source(self):
        e = Env(); p = e.proj; s = self.make_store(e);
        (p / "tools").mkdir(); (p / "tools/apply-components.sh").write_text(f'#!/bin/sh\necho "components $*" >> "{e.log}"\n')
        (p / "aur/sunshine-store").mkdir(parents=True)
        (p / "aur/sunshine-store/PKGBUILD").write_text('pkgver=0.1.0\nsource=("sunshine-store-$pkgver.tar.gz::https://x/v$pkgver"\n        "uni.tar.gz::https://y")\nsha256sums=(\'3e9a\'\n            \'a38d\')\n')
        (p / "aur/sunshine-store/sunshine-store.install").write_text("")
        (p / "build-aur.sh").write_text(f'#!/bin/sh\necho "build-aur FORCE=$FORCE $*" >> "{e.log}"\n'); (p / "build-aur.sh").chmod(0o755)
        r = e.run("store", "build", "--source", str(s), cwd=p); self.assertEqual(r.returncode, 1)   # build-aur.sh has no override support
        self.assertIn("pkgs-override", r.stderr)
        (p / "build-aur.sh").write_text(f'#!/bin/sh\n# prefers /pkgs-override\necho "build-aur FORCE=$FORCE $*" >> "{e.log}"\n')
        (p / "components.local.toml").write_text('[[component]]\nid="sunshine-store"\nsource="build/store-local"\n')
        r = e.run("store", "build", "--source", str(s), cwd=p); self.assertEqual(r.returncode, 0, r.stderr)
        pk = (p / "build/store-local/PKGBUILD").read_text()
        self.assertIn('source=("sunshine-store-$pkgver.tar.gz"', pk); self.assertIn("sha256sums=('SKIP'", pk); self.assertIn("uni.tar.gz::https://y", pk)
        self.assertTrue((p / "build/store-local/sunshine-store-0.1.0.tar.gz").exists()); self.assertTrue((p / "build/store-local/sunshine-store.install").exists())
        c = e.calls(); self.assertIn(f"components set sunshine-store {p}/build/store-local", c); self.assertIn("build-aur FORCE=1 sunshine-store", c)
        import tarfile
        with tarfile.open(p / "build/store-local/sunshine-store-0.1.0.tar.gz") as t:
            self.assertIn("sunshine-store-0.1.0/src/app.py", t.getnames())

    def test_image_info_workspace_wine_access(self):
        e = Env()
        r = e.run("image", "info", cwd=e.proj); self.assertEqual(r.returncode, 0, r.stderr); self.assertIn("100 MiB", r.stdout); self.assertIn("days old", r.stdout)
        e.run("image", "--pull", cwd=e.proj); self.assertIn("docker build --pull -t sunshineos-builder .", e.calls())
        r = e.run("workspace", cwd=e.proj); self.assertEqual(r.returncode, 0)
        for s in ("sunshine-hack wsl", "out/rootfs-boot", "store build", "docs/CANOPUS.md"):
            self.assertIn(s, r.stdout)
        e2 = Env(tools=("wine", "wineboot"))
        r = e2.run("wine", "--dry-run", "run", "setup.exe", extra={"SUNSHINE_WINEPREFIX": str(e2.tmp / "pfx")}); self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn(f"WINEPREFIX={e2.tmp}/pfx", r.stdout); self.assertIn("wine setup.exe", r.stdout); self.assertEqual(e2.calls(), "")
        r = e2.run("wine", "prefix", extra={"SUNSHINE_WINEPREFIX": str(e2.tmp / "pfx")}); self.assertIn("wineboot --init", e2.calls())
        r = e.run("access"); self.assertIn("/dev/kvm", r.stdout); self.assertIn("group libvirt", r.stdout); self.assertIn("usermod -aG kvm,libvirt tester", r.stdout)


    def test_release_check(self):
        e = Env()
        r = e.run("release-check", cwd=e.proj)
        self.assertIn("1. Bump.", r.stdout); self.assertNotIn("ignored", r.stdout); self.assertIn("1.2", r.stdout)
        (e.proj / "docs/RELEASING.md").unlink()
        self.assertIn("Release checklist", e.run("release-check", cwd=e.proj).stdout)

    def test_access_changes_nothing(self):
        e = Env(); r = e.run("access")
        self.assertEqual(r.returncode, 0); self.assertIn("usermod -aG docker tester", r.stdout); self.assertNotIn("sudo -n", e.calls())

    def test_envrc(self):
        e = Env()
        self.assertIn("sync-overlay.sh", e.run("envrc").stdout)
        self.assertEqual(e.run("envrc", "--install", cwd=e.proj).returncode, 0)
        self.assertEqual(e.run("envrc", "--install", cwd=e.proj).returncode, 1)
        self.assertEqual(subprocess.run(["bash", "-n", str(e.proj / ".envrc")]).returncode, 0)

    def test_envrc_syncs_only_when_overlay_newer(self):
        e = Env(); p = e.proj
        (p / "tools").mkdir(); (p / "overlay/system").mkdir(parents=True); (p / "profile/airootfs").mkdir(parents=True)
        (p / "tools/sync-overlay.sh").write_text(f'#!/bin/sh\necho sync >> "{e.log}"\ntouch profile/airootfs/.gitignore\n'); (p / "tools/sync-overlay.sh").chmod(0o755)
        (p / "overlay/system/f").write_text("1")
        (p / "profile/airootfs/.gitignore").write_text("")
        os.utime(p / "overlay/system/f", (1, 1))   # overlay older: no sync
        harness = f'log_status(){{ :; }}; PATH_add(){{ :; }}; watch_dir(){{ :; }}; cd {p}; . {DATA}/envrc.sample'
        subprocess.run(["bash", "-c", harness], env={"PATH": f"/usr/bin:{e.bin}"}, check=True)
        self.assertEqual(e.calls().count("sync"), 0)
        os.utime(p / "profile/airootfs/.gitignore", (1, 1)); os.utime(p / "overlay/system/f", (2, 2))   # overlay newer: sync
        subprocess.run(["bash", "-c", harness], env={"PATH": f"/usr/bin:{e.bin}"}, check=True)
        self.assertEqual(e.calls().count("sync"), 1)


if __name__ == "__main__":
    unittest.main()
