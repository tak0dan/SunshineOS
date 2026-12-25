"""Regression tests for fixes found during the Sunshine OS VM test."""
import os
import pathlib
import re
import subprocess
import tempfile
import unittest


REPO = pathlib.Path(__file__).resolve().parent.parent
OVERLAY = REPO / "overlay/system/usr/local/bin"
PROFILE = REPO / "profile/airootfs/usr/local/bin"
UPDATE = REPO / "pkgs/sunshine-update/sunshine-update"


def tool(name, base=OVERLAY):
    # a copy of a tool cannot find common.sh next to itself: source the repo one, with ui.sh missing (the tool's own fallbacks)
    common = REPO / "overlay/system/usr/local/lib/sunshine/common.sh"
    stub = r'^\. "\$\(dirname "\$\(readlink -f "\$0"\)"\)/\.\./lib/sunshine/bootstrap\.sh".*\nsc_need common\.sh.*$'   # the tools' bootstrap stub
    return re.sub(stub, lambda m: f"SUN_UI=/nonexistent; . {common}", (base / f"sunshine-{name}").read_text(), flags=re.M)


def function(script, name):
    match = re.search(rf"^{name}\(\) *\{{(?:[^\n]*\}}[^\n]*$|.*?^\}})", script, re.M | re.S)
    if not match:
        raise AssertionError(f"function {name} not found")
    return match.group()


class VMFixes(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.d = pathlib.Path(tmp.name)
        self.bin = self.d / "bin"
        self.bin.mkdir()

    def put(self, name, content=""):
        path = self.d / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
        return path

    def stub(self, name, body="exit 0"):
        path = self.bin / name
        path.write_text(f"#!/bin/bash\n{body}\n")
        path.chmod(0o755)
        return path

    def sh(self, code, *args, **extra_env):
        env = {
            "PATH": f"{self.bin}:/usr/bin:/bin",
            "HOME": str(self.d / "home"),
            **extra_env,
        }
        return subprocess.run(
            ["bash", "-c", code, "tool", *args],
            capture_output=True,
            text=True,
            env=env,
            timeout=30,
        )

    def test_text_installer_releases_target_before_partitioning(self):
        for script in (PROFILE / "sunshine-install",):
            text = script.read_text()
            partition = text[text.index("# ---------- partition ----------"):text.index("if [ \"$ENCRYPT\" = yes ]", text.index("# ---------- partition ----------"))]
            self.assertIn("release_disk()", partition)
            self.assertIn("umount -R", partition)
            self.assertIn("swapoff", partition)
            self.assertNotIn("swapoff -a", text)   # other disks keep their swap
            self.assertIn("cryptsetup close", partition)
            self.assertIn("dmsetup remove", partition)
            self.assertIn("btrfs device scan --forget", partition)
            self.assertIn("nsenter --target", partition)
            self.assertIn("wipefs -a", partition)
            self.assertIn("blockdev --rereadpt", partition)
            self.assertIn("partx -d", partition)
            self.assertIn("udevadm settle", partition)
            self.assertNotIn("reboot the live session", text)

    def test_installers_enable_the_current_boot_guard_not_the_packaged_one(self):
        # /usr/bin/sunshine-bootguard (sunshine-base) is older: it does not write the initramfs hook or the deadline service
        for script in (PROFILE / "sunshine-install",):
            line = next(l for l in script.read_text().splitlines() if "sunshine-bootguard" in l and "enable" in l)
            self.assertLess(line.index("/usr/local/bin/sunshine-bootguard"), line.index("/usr/bin/sunshine-bootguard"))
        conf = (REPO / "profile/airootfs/etc/calamares/modules/shellprocess-bootguard.conf").read_text()
        self.assertIn("sunshine-calamares-bootguard ${ROOT}", conf)
        helper = (PROFILE / "sunshine-calamares-bootguard").read_text()
        self.assertLess(helper.index("/usr/local/bin/sunshine-bootguard"), helper.index("/usr/bin/sunshine-bootguard"))

    def test_boot_guard_documents_that_it_is_btrfs_uefi_only(self):
        tool_text = (OVERLAY / "sunshine-bootguard").read_text()
        self.assertIn('"the system is not on btrfs"', tool_text)
        self.assertIn('"it needs UEFI"', tool_text)
        self.assertIn("UEFI and btrfs only", tool_text)
        plan = (REPO / "docs/TEST-PLAN-1.16.md").read_text()
        self.assertIn("ext4 and BIOS installs are refused by design", plan)

    def test_calamares_does_not_wipe_unselected_disks_before_partitioning(self):
        settings = (REPO / "profile/airootfs/etc/calamares/settings.conf").read_text()
        self.assertNotIn("shellprocess@liveleftovers", settings)
        self.assertFalse((REPO / "profile/airootfs/etc/calamares/modules/shellprocess-liveleftovers.conf").exists())
        exec_sequence = settings[settings.index("- exec:\n"):settings.index("- show:\n  - finished")]
        self.assertLess(exec_sequence.index("shellprocess@eirwen-preflight"), exec_sequence.index("  - partition"))

    def test_update_defaults_to_full_runner_and_uses_engine_for_modes_trust_and_fallback(self):
        engine = self.d / "engine"
        core = engine / "src/engine.py"
        core.parent.mkdir(parents=True)
        core.touch()
        calls = self.d / "engine-calls"
        self.stub("id", "echo 0")
        self.stub("python3", f'echo "$*" >> "{calls}"; printf \'{{"decisions":[]}}\\n\'')
        bootstrap = engine / "bootstrap-rust/sunshine-bootstrap"
        bootstrap.parent.mkdir(parents=True)
        bootstrap.write_text(
            f'#!/bin/bash\necho "$*" >> "{calls}"\nprintf \'{{"decisions":[]}}\\n\'\n'
        )
        bootstrap.chmod(0o755)
        runner_calls = self.d / "runner-calls"
        runner = self.stub("update-run", f'echo "$*" >> "{runner_calls}"')
        script = UPDATE.read_text()

        # The default command goes directly to the complete update runner.
        run = self.sh(
            script,
            SUNSHINE_ENGINE_DIR=str(engine),
            SUNSHINE_UPDATE_RUN=str(runner),
        )
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertEqual(runner_calls.read_text(), "\n")
        self.assertFalse(calls.exists())

        # Explicit engine modes stay on the Evolution Engine.
        run = self.sh(
            script,
            "--check",
            SUNSHINE_ENGINE_DIR=str(engine),
            SUNSHINE_UPDATE_RUN=str(runner),
            CALLS=str(calls),
        )
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertIn(f"{core} --check", calls.read_text())

        # Complete trust data selects the bootstrap rather than the update runner.
        trust = {
            "/etc/sunshine/trust/trust-policy.json": self.put("trust/policy.json", "{}"),
            "/var/lib/sunshine/trust/index.json": self.put("trust/index.json", "{}"),
            "/usr/share/sunshine/trust/repository-root.gpg": self.put("trust/root.gpg"),
        }
        trusted_script = script
        for fixed, fake in trust.items():
            trusted_script = trusted_script.replace(fixed, str(fake))
        trusted_script = trusted_script.replace(
            "/run/sunshine", str(self.d / "run/sunshine")
        )
        before = calls.read_text()
        run = self.sh(
            trusted_script,
            "--check",
            SUNSHINE_ENGINE_DIR=str(engine),
            SUNSHINE_UPDATE_RUN=str(runner),
            CALLS=str(calls),
        )
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertIn("handoff --policy", calls.read_text()[len(before):])
        self.assertEqual(runner_calls.read_text(), "\n")

        # If the runner is missing, the default path falls back to the engine.
        plan = self.d / "plan.json"
        self.stub(
            "mktemp",
            f'printf "%s\\n" "{plan}"; : > "{plan}"',
        )
        self.stub("rm", "exit 0")
        before = calls.read_text()
        run = self.sh(
            script,
            SUNSHINE_ENGINE_DIR=str(engine),
            SUNSHINE_UPDATE_RUN=str(self.d / "missing-runner"),
            CALLS=str(calls),
        )
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        fallback_calls = calls.read_text()[len(before):]
        self.assertIn(f"{core} --plan", fallback_calls)
        self.assertIn(f"{core} --apply", fallback_calls)
        self.assertIn(f"{core} --verify", fallback_calls)

    def test_fix_pacman_recreates_missing_core_and_extra_sections(self):
        script = tool("fix-pacman")
        block = script[
            script.index('sec "pacman.conf"'):
            script.index("command -v faillock")
        ]
        conf = self.put("etc/pacman.conf", "[options]\nBroken = true\n")
        backup = self.d / "etc/pacman.conf.broken"
        block = block.replace("/etc/pacman.conf.pacnew", str(self.d / "etc/pacman.conf.pacnew"))
        block = block.replace("/etc/pacman.conf", str(conf))
        block = block.replace("/var/cache/pacman/pkg", str(self.d / "cache"))
        self.stub("mktemp", f'printf "%s\\n" "{self.d / "generated.conf"}"')

        run = self.sh(block)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        restored = conf.read_text()
        self.assertIn("[core]", restored)
        self.assertIn("[extra]", restored)
        self.assertTrue(backup.exists())

    def test_snapshot_config_keeps_pre_update_assignment_free_of_inline_comments(self):
        config = (
            REPO / "profile/airootfs/etc/sunshine/snapshots.conf"
        ).read_text()
        assignments = [
            line for line in config.splitlines()
            if line.startswith(("PRE_UPDATE=", "KEEP_PRE="))
        ]
        self.assertEqual(assignments, ["PRE_UPDATE=yes", "KEEP_PRE=3"])
        self.assertNotRegex("\n".join(assignments), r"=\S+\s+#")

    def test_sanity_accepts_shadow_mode_400_and_ignores_icon_theme_cache(self):
        script = tool("sanity")
        check_integrity = function(script, "check_package_integrity")
        self.stub(
            "paccheck",
            "echo \"'/usr/share/icons/hicolor/icon-theme.cache' sha256sum mismatch\"; exit 1",
        )
        run = self.sh(
            'pass() { echo PASS "$*"; }; fail() { echo FAIL "$*"; }; '
            + check_integrity
            + "\ncheck_package_integrity",
        )
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertIn("PASS installed package files match", run.stdout)
        self.assertNotIn("FAIL", run.stdout)

        shadow = self.put("etc/shadow", "root:hash:1:2:3:4:5:6:7\n")
        shadow.chmod(0o400)
        shadow_check = next(
            line for line in script.splitlines()
            if 'stat -c %a /etc/shadow' in line
        ).replace("/etc/shadow", str(shadow))
        run = self.sh(
            'fail() { echo FAIL "$*"; }; loc() { printf "%s" "$*"; }; '
            + shadow_check
            + "\necho SHADOW_CHECKED",
        )
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertIn("SHADOW_CHECKED", run.stdout)
        self.assertNotIn("FAIL", run.stdout)

    def test_secureboot_reports_firmware_without_secureboot_as_disabled(self):
        efi = self.d / "sys/firmware/efi"
        (efi / "efivars").mkdir(parents=True)
        (efi / "efivars/BootOrder-test").write_bytes(b"")
        self.stub("mokutil", "exit 1")
        run = self.sh(tool("secureboot"), SUNSHINE_ROOT=str(self.d))   # the tool reads the firmware under SUNSHINE_ROOT
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertIn("Secure Boot is OFF", run.stdout)
        self.assertNotIn("unknown", run.stdout.lower())

    def test_info_disables_inxi_colour_when_piped(self):
        os_release = self.put(
            "etc/os-release",
            'PRETTY_NAME="Test OS"\nID=test\nID_LIKE=arch\nBUILD_ID=test\n',
        )
        identity = self.stub("identity", "exit 0")
        args = self.d / "inxi-args"
        self.stub(
            "inxi",
            f'echo "$*" > "{args}"; case " $* " in *" -c 0 "*) echo plain;; *) printf "\\00304red\\003\\n";; esac',
        )
        self.stub("uname", "echo test-kernel")
        self.stub("findmnt", "echo ext4")
        self.stub("pacman", 'case "$1" in -Qq) echo pkg;; esac')
        script = (
            tool("info", PROFILE)
            .replace("/etc/os-release", str(os_release))
            .replace("/usr/local/bin/sunshine-identity", str(identity))
        )
        run = self.sh(script)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertIn("-c 0", args.read_text())
        self.assertNotIn("\x03", run.stdout)

    def test_doctor_rejects_a_corrupt_initramfs(self):
        script = tool("doctor", PROFILE)
        block = re.search(r"^boot_kernels\(\) \{.*?^\}$", script, re.M | re.S).group(0)
        kernel = self.d / "usr/lib/modules/test-kernel"
        kernel.mkdir(parents=True)
        (kernel / "vmlinuz").write_text("kernel")
        (kernel / "pkgbase").write_text("linux\n")
        boot = self.d / "boot"
        (boot).mkdir()
        (boot / "vmlinuz-linux").write_text("kernel")
        (boot / "initramfs-linux.img").write_text("truncated")
        self.stub("lsinitcpio", "exit 1")
        self.stub("pacman", "exit 1")   # nothing owned: the newest directory stands in
        lib = REPO / "overlay/system/usr/local/lib/sunshine/kernel-dirs.sh"
        run = self.sh(
            f'. {lib}; FIX=0; nk=0; ok() {{ echo OK "$*"; }}; bad() {{ echo BAD "$*"; }}; '
            + block + "; boot_kernels",
            SUNSHINE_ROOT=str(self.d),
        )
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertIn("BAD", run.stdout)
        self.assertIn("missing, empty or damaged", run.stdout)
        self.assertNotIn("OK initramfs present", run.stdout)

    def test_apps_waiting_for_password_are_accepted_by_the_boot_service(self):
        root = self.d
        self.put(
            "usr/share/sunshine/catalogue.toml",
            '[[app]]\nid = "x"\naur = ["x-bin"]\n',
        )
        queued = self.put("var/lib/sunshine/pending/x")
        self.stub("getent", "echo root:x:0:0::/root:/bin/bash")
        self.stub("curl", "exit 0")
        self.stub("sudo", "exit 1")
        self.stub("paru")
        run = subprocess.run(
            ["bash", str(PROFILE / "sunshine-apps"), "apply"],
            capture_output=True,
            text=True,
            stdin=subprocess.DEVNULL,
            timeout=30,
            env={
                "PATH": f"{self.bin}:/usr/bin:/bin",
                "HOME": str(root / "home"),
                "SUNSHINE_APPS_ROOT": str(root),
                "APPS_USER": "root",
            },
        )
        service = (
            REPO
            / "profile/airootfs/usr/lib/systemd/system/sunshine-apps.service"
        ).read_text()
        self.assertEqual(run.returncode, 75, run.stdout + run.stderr)
        self.assertIn("SuccessExitStatus=75", service)
        self.assertTrue(queued.exists())
        self.assertIn("wait", run.stdout)

    def test_text_installer_only_adds_encrypt_hook_for_encrypted_installs(self):
        hooks = PROFILE.parent / "lib/sunshine/hooks.sh"
        script = (PROFILE / "sunshine-install").read_text()
        self.assertIn("sunshine_hooks \"$MNT\" encrypt udev", script)
        self.assertIn("sunshine_hooks \"$MNT\" \"\" udev", script)
        snippet = '. "' + str(hooks) + '"; if [ "$ENCRYPT" = yes ]; then sunshine_hooks "$MNT" encrypt udev; else sunshine_hooks "$MNT" "" udev; fi'
        outputs = {}
        for encrypted in ("no", "yes"):
            mount = self.d / encrypted
            (mount / "etc/mkinitcpio.conf.d").mkdir(parents=True)
            run = self.sh(
                f'MNT="{mount}"; ENCRYPT={encrypted}\n{snippet}\ntrue'
            )
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
            outputs[encrypted] = (
                mount / "etc/mkinitcpio.conf"
            ).read_text()
        self.assertNotIn(" encrypt ", outputs["no"])
        self.assertIn(" block encrypt filesystems ", outputs["yes"])


if __name__ == "__main__":
    unittest.main()
