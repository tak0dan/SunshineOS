"""sunshine-kernel: a new kernel must get the driver modules the installed ones have, and a failure must be reported."""
import unittest

from test_system_tools import Case, text

# fake pacman: "installed" and "repo" are one package per line; -S adds the packages, and builds what a module package brings
PACMAN = r'''d=@D@; echo "$@" >> $d/pacman.log
has() { grep -qxF -- "$1" $d/$2; }
op=$1; shift
case "$op" in
  -Qq) [ $# = 0 ] && exec cat $d/installed; has "$1" installed && echo "$1" || exit 1 ;;
  -Q) echo "$1 1-1" ;;
  -Qi) while read -r p; do echo "Name            : $p"; if has "$p" provides; then echo "Provides        : other  NVIDIA-MODULE"; else echo "Provides        : None"; fi; done < $d/installed ;;
  -Si) has "$1" repo ;;
  -S) [ -e $d/fail ] && exit 1
      for a; do case "$a" in -*) continue;; esac; echo "$a" >> $d/installed; done
      [ -e $d/nobuild ] || { mkdir -p $d/mod/new/updates; : > $d/mod/new/updates/nvidia.ko.zst; }
      for a; do case "$a" in linux|linux-zen|linux-lts) mkdir -p $d/mod/new; echo $a > $d/mod/new/pkgbase;; esac; done ;;
  -Rns) [ -e $d/fail ] && exit 1; exit 0 ;;
esac'''


class KernelModules(Case):
    def kernel(self, *args, installed=(), repo=(), provides=()):
        self.put("provides", "".join(f"{p}\n" for p in provides))
        self.put("installed", "".join(f"{p}\n" for p in installed))
        self.put("repo", "".join(f"{p}\n" for p in repo))
        self.stub("pkexec", "exit 1")   # like sudo (stubbed by Case): a test must never reach the real one
        self.stub("uname", "echo 6.1.0-arch1-1")
        self.stub("pacman", PACMAN.replace("@D@", str(self.d)))
        script = (text("kernel").replace("/run/archiso", "/nonexistent").replace("/usr/lib/modules", str(self.d / "mod"))
                  .replace("/usr/bin/grub-mkconfig", "/nonexistent").replace("/proc/cmdline", "/nonexistent"))
        return self.sh(script, *args)

    def calls(self, op):
        log = self.d / "pacman.log"
        return [l.split()[1:] for l in log.read_text().splitlines() if l.split()[0] == op] if log.exists() else []

    def transaction(self):
        (call,) = self.calls("-S")
        return sorted(a for a in call if not a.startswith("-")), "--noconfirm" in call

    def test_the_prebuilt_module_comes_with_the_kernel(self):
        run = self.kernel("install", "linux-lts", installed=["linux", "nvidia-open", "nvidia-utils"],
                          repo=["linux-lts", "linux-lts-headers", "nvidia-open-lts", "nvidia-open-dkms"])
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertEqual(self.transaction(), (["linux-lts", "linux-lts-headers", "nvidia-open-lts"], True))

    def test_without_a_prebuilt_module_dkms_replaces_it_and_pacman_asks(self):
        run = self.kernel("install", "linux-zen", installed=["linux", "nvidia-open"],
                          repo=["linux-zen", "linux-zen-headers", "linux-headers", "nvidia-open-dkms"])
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertEqual(self.transaction(), (["linux-headers", "linux-zen", "linux-zen-headers", "nvidia-open-dkms"], False))

    def test_companion_packages_of_another_kernel_are_translated(self):
        run = self.kernel("install", "linux-zen", installed=["linux-cachyos", "linux-cachyos-nvidia-open"],
                          repo=["linux-zen", "linux-zen-headers", "linux-zen-nvidia-open"])
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertEqual(self.transaction()[0], ["linux-zen", "linux-zen-headers", "linux-zen-nvidia-open"])

    def test_the_legacy_driver_of_the_stock_kernel_has_a_prefixed_name(self):
        self.put("nobuild")
        self.kernel("install", "linux", installed=["linux-zen", "linux-zen-nvidia-580xx"],
                    repo=["linux", "linux-headers", "linux-nvidia-580xx"])
        self.assertEqual(self.transaction()[0], ["linux", "linux-headers", "linux-nvidia-580xx"])

    def test_a_kernel_that_would_have_no_driver_is_refused(self):
        for installed, repo in ((["linux", "nvidia-open"], ["linux-zen", "linux-zen-headers"]),
                                (["linux", "nvidia-open-dkms"], ["linux-zen", "nvidia-open-dkms"])):   # no headers: DKMS cannot build
            run = self.kernel("install", "linux-zen", installed=installed, repo=repo)
            self.assertEqual(run.returncode, 1, run.stdout + run.stderr)
            self.assertEqual(self.calls("-S"), [])

    def test_a_module_that_did_not_build_is_reported(self):
        self.put("nobuild")
        run = self.kernel("install", "linux-zen", installed=["linux", "nvidia-open-dkms"], repo=["linux-zen", "linux-zen-headers"])
        self.assertEqual(run.returncode, 1, run.stdout + run.stderr)
        self.assertIn("no NVIDIA module", run.stdout)

    def test_without_extra_modules_nothing_more_is_installed(self):
        self.put("nobuild")
        run = self.kernel("install", "linux-zen", installed=["linux", "nvidia-utils", "linux-firmware"], repo=["linux-zen", "linux-zen-headers"])
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertEqual(self.transaction(), (["linux-zen", "linux-zen-headers"], True))

    def test_removal_takes_the_modules_of_that_kernel_along(self):
        run = self.kernel("remove", "linux-lts", installed=["linux", "linux-lts", "linux-lts-headers", "nvidia-open", "nvidia-open-lts"])
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertEqual(self.calls("-Rns"), [["--noconfirm", "linux-lts", "linux-lts-headers", "nvidia-open-lts"]])

    def test_a_suffixed_prebuilt_module_is_recognised_by_what_it_provides(self):
        run = self.kernel("install", "linux-lts", installed=["linux-zen", "nvidia-open-zen"], provides=["nvidia-open-zen"],
                          repo=["linux-lts", "linux-lts-headers", "nvidia-open-lts"])
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertEqual(self.transaction()[0], ["linux-lts", "linux-lts-headers", "nvidia-open-lts"])

    def test_the_suffixed_name_is_preferred_to_dkms(self):
        run = self.kernel("install", "linux-zen", installed=["linux", "nvidia-open"], provides=["nvidia-open"],
                          repo=["linux-zen", "linux-zen-headers", "nvidia-open-zen", "nvidia-open-dkms"])
        self.assertEqual(self.transaction()[0], ["linux-zen", "linux-zen-headers", "nvidia-open-zen"], run.stdout)

    def test_a_suffixed_module_goes_with_its_kernel(self):
        run = self.kernel("remove", "linux-zen", installed=["linux", "linux-zen", "nvidia-open", "nvidia-open-zen"],
                          provides=["nvidia-open", "nvidia-open-zen"])
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertEqual(self.calls("-Rns"), [["--noconfirm", "linux-zen", "nvidia-open-zen"]])

    def test_a_provider_with_an_unknown_name_is_still_a_driver(self):
        run = self.kernel("install", "linux-zen", installed=["linux", "geforce-mod"], provides=["geforce-mod"],
                          repo=["linux-zen", "linux-zen-headers"])
        self.assertEqual(run.returncode, 1, run.stdout + run.stderr)
        self.assertEqual(self.calls("-S"), [])

    def test_a_failed_removal_is_not_a_success(self):
        self.put("fail")
        run = self.kernel("remove", "linux-lts", installed=["linux", "linux-lts"])
        self.assertEqual(run.returncode, 1, run.stdout + run.stderr)
        self.assertNotIn("linux-lts removed", run.stdout)
        self.assertIn("could not be removed", run.stdout)


if __name__ == "__main__":
    unittest.main()
