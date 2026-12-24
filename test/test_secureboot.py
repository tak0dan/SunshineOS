"""research/550 #4: sunshine-secureboot sets up sbctl keys, a GRUB that starts under Secure Boot and the signing hook, in the right order and honestly."""
import os, pathlib, re, subprocess, tempfile, unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
TOOL = ROOT / "overlay/system/usr/local/bin/sunshine-secureboot"
HOOK = ROOT / "overlay/system/usr/share/libalpm/hooks/94-sunshine-secureboot.hook"
GUID = "8be4df61-93ca-11d2-aa0d-00e098032b8c"


class Fake(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.d = pathlib.Path(t.name)
        self.root, self.bin, self.calls = self.d / "root", self.d / "bin", self.d / "calls"
        self.bin.mkdir()
        self.calls.touch()
        self.put("boot/vmlinuz-linux", "k"); self.put("boot/vmlinuz-linux-lts", "k")
        self.put("boot/efi/EFI/SunshineOS/grubx64.efi", "MZ grub"); self.put("boot/efi/EFI/BOOT/BOOTX64.EFI", "MZ grub")
        self.put("boot/grub/grub.cfg", "insmod part_gpt\ninsmod btrfs\ninsmod lonely_unknown\n")
        for m in "part_gpt btrfs normal linux cryptodisk luks fat".split():
            self.put(f"usr/lib/grub/x86_64-efi/{m}.mod", "")
        self.firmware(secure=0, setup=0)
        self.stub("sudo", "echo 'tests never use sudo' >&2; exit 97")
        self.stub("sbctl", f'echo "sbctl $*" >>{self.calls}\n[ "$1" = sign ] && exit ${{SBCTL_FAIL:-0}}\ncase "$1" in create-keys) mkdir -p "$SUNSHINE_ROOT/var/lib/sbctl/keys/db"; echo k >"$SUNSHINE_ROOT/var/lib/sbctl/keys/db/db.key";; esac\nexit 0')
        self.stub("grub-install", f'echo "grub-install $*" >>{self.calls}\nexit ${{GRUB_FAIL:-0}}')

    def put(self, rel, text=""):
        f = self.root / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(text)

    def stub(self, name, body):
        (self.bin / name).write_text(f"#!/bin/bash\n{body}\n")
        (self.bin / name).chmod(0o755)

    def firmware(self, secure, setup):
        v = self.root / "sys/firmware/efi/efivars"
        v.mkdir(parents=True, exist_ok=True)
        (v / f"SecureBoot-{GUID}").write_bytes(bytes([6, 0, 0, 0, secure]))
        (v / f"SetupMode-{GUID}").write_bytes(bytes([6, 0, 0, 0, setup]))

    def run_tool(self, *argv, **env):
        e = {"PATH": f"{self.bin}:/usr/bin:/bin", "SUNSHINE_ROOT": str(self.root), "SUNSHINE_I18N": "/nonexistent", "NO_COLOR": "1", **env}
        return subprocess.run(["bash", str(TOOL), *argv], env=e, capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)

    def log(self):
        return self.calls.read_text().splitlines()


class Status(Fake):
    def test_bios_is_not_applicable(self):
        import shutil
        shutil.rmtree(self.root / "sys")
        r = self.run_tool("status")
        self.assertEqual(r.returncode, 0)
        self.assertIn("BIOS", r.stdout)

    def test_on_without_signing_says_what_to_do(self):
        self.firmware(secure=1, setup=0)
        out = self.run_tool("status").stdout
        self.assertIn("is ON but Sunshine OS does not sign", out)
        self.assertIn("sunshine-secureboot setup", out)

    def test_off_and_the_honest_limits_are_stated(self):
        out = self.run_tool("status").stdout
        self.assertIn("Secure Boot is OFF", out)
        self.assertIn("initramfs", out)
        self.assertIn("virtual machine", out)

    def test_off_after_setup_does_not_say_to_run_setup_again(self):
        # break-7: with signing already set up and the firmware still off, status told the user to run `setup` (which answers "already set up")
        self.put("etc/sunshine/secureboot/enabled")
        out = self.run_tool("status").stdout
        self.assertIn("already signs", out)
        self.assertIn("sunshine-secureboot enroll", out)
        self.assertNotIn("To use it with your own keys: sudo sunshine-secureboot setup", out)

    def test_status_changes_nothing(self):
        self.run_tool("status")
        self.assertEqual(self.log(), [])


class Setup(Fake):
    def test_order_is_keys_then_grub_then_signing_and_enrolling_last(self):
        self.firmware(secure=0, setup=1)
        r = self.run_tool("setup", "--yes")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        verbs = [l.split()[0] + " " + l.split()[1] for l in self.log()]
        self.assertEqual(verbs[0], "sbctl create-keys")
        self.assertEqual(verbs[1], "grub-install --target=x86_64-efi")
        self.assertEqual(verbs[-1], "sbctl enroll-keys")
        self.assertTrue(all(v == "sbctl sign" for v in verbs[3:-1]), verbs)
        self.assertIn("sbctl enroll-keys -m", self.log()[-1])
        self.assertTrue((self.root / "etc/sunshine/secureboot/enabled").exists())

    def test_grub_gets_only_the_modules_it_has_and_no_shim_lock(self):
        self.run_tool("setup", "--yes")
        line = next(l for l in self.log() if l.startswith("grub-install"))
        self.assertIn("--disable-shim-lock", line)
        mods = re.search(r"--modules=(.*?) --disable", line).group(1).split()
        self.assertEqual(mods, sorted(mods))
        self.assertIn("btrfs", mods); self.assertIn("cryptodisk", mods); self.assertIn("part_gpt", mods)
        self.assertNotIn("lonely_unknown", mods)

    def test_every_kernel_and_grub_copy_is_signed_and_saved(self):
        self.run_tool("setup", "--yes")
        signed = [l.split()[-1].removeprefix(str(self.root)) for l in self.log() if l.startswith("sbctl sign -s")]
        self.assertEqual(sorted(signed), sorted(["/boot/efi/EFI/SunshineOS/grubx64.efi", "/boot/efi/EFI/BOOT/BOOTX64.EFI", "/boot/vmlinuz-linux", "/boot/vmlinuz-linux-lts"]))

    def test_outside_setup_mode_it_signs_but_does_not_enrol_and_says_how(self):
        self.firmware(secure=0, setup=0)
        r = self.run_tool("setup", "--yes")
        self.assertFalse(any(l.startswith("sbctl enroll-keys") for l in self.log()))
        self.assertIn("Setup Mode", r.stdout)
        self.assertIn("sunshine-secureboot enroll", r.stdout)

    def test_a_failed_signing_never_enrols(self):
        self.firmware(secure=0, setup=1)
        r = self.run_tool("setup", "--yes", SBCTL_FAIL="1")
        self.assertNotEqual(r.returncode, 0)
        self.assertFalse(any(l.startswith("sbctl enroll-keys") for l in self.log()))
        self.assertIn("NOT enrolled", r.stdout)

    def test_a_failed_grub_install_signs_and_enrols_nothing(self):
        self.firmware(secure=0, setup=1)
        r = self.run_tool("setup", "--yes", GRUB_FAIL="1")
        self.assertNotEqual(r.returncode, 0)
        self.assertEqual([l for l in self.log() if l.startswith("sbctl") and "create-keys" not in l], [])

    def test_dry_run_prints_the_plan_and_changes_nothing(self):
        self.firmware(secure=0, setup=1)
        r = self.run_tool("setup", "--dry-run")
        self.assertEqual(self.log(), [])
        self.assertIn("[dry run] grub-install", r.stdout)
        self.assertIn("[dry run] sbctl enroll-keys -m", r.stdout)
        self.assertFalse((self.root / "etc/sunshine/secureboot/enabled").exists())
        self.assertFalse((self.root / "var/lib/sbctl").exists())

    def test_without_a_terminal_and_without_yes_it_asks_and_does_nothing(self):
        r = self.run_tool("setup")
        self.assertEqual(r.returncode, 2)
        self.assertEqual(self.log(), [])

    def test_it_refuses_on_bios(self):
        import shutil
        shutil.rmtree(self.root / "sys")
        r = self.run_tool("setup", "--yes")
        self.assertEqual(r.returncode, 3)
        self.assertEqual(self.log(), [])

    def test_the_foreign_fallback_loader_is_left_alone(self):
        self.put("boot/efi/EFI/BOOT/BOOTX64.EFI", "MZ windows")
        self.stub("sunshine-esp-fallback", "exit 1")
        self.run_tool("setup", "--yes")
        self.assertFalse(any("--removable" in l for l in self.log()))
        self.assertNotIn("/boot/efi/EFI/BOOT/BOOTX64.EFI", " ".join(l for l in self.log() if "sign" in l))


class OwnFallbackSurvivesTheFirstInstall(Fake):
    """break-7: setup -> undo -> setup left EFI/BOOT/BOOTX64.EFI signed with the OLD keys. fallback_is_ours compared the fallback with
    grubx64.efi AFTER grub-install had rewritten grubx64.efi, so our own fallback no longer looked like ours and was skipped."""

    def writing_grub_install(self):
        # the real grub-install writes the image named by --bootloader-id or, with --removable, the fallback
        self.stub("grub-install", f'echo "grub-install $*" >>{self.calls}\n'
                  f'case "$*" in *--removable*) f={self.root}/boot/efi/EFI/BOOT/BOOTX64.EFI;; *) f={self.root}/boot/efi/EFI/SunshineOS/grubx64.efi;; esac\n'
                  'echo "MZ image $RANDOM" > "$f"')
        # no sunshine-esp-fallback on the PATH: only the byte comparison with our own loader can tell the fallback is ours

    def test_reinstall_rewrites_both_copies_when_the_fallback_was_ours(self):
        self.writing_grub_install()
        r = self.run_tool("reinstall")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        installs = [l for l in self.log() if l.startswith("grub-install")]
        self.assertEqual(len(installs), 2, installs)
        self.assertTrue(any("--removable" in l for l in installs), installs)

    def test_a_foreign_fallback_is_still_left_alone(self):
        self.writing_grub_install()
        self.put("boot/efi/EFI/BOOT/BOOTX64.EFI", "MZ windows")
        self.assertEqual(self.run_tool("reinstall").returncode, 0)
        self.assertFalse(any("--removable" in l for l in self.log() if l.startswith("grub-install")))


class AfterwardsAndUndo(Fake):
    def enabled(self):
        self.put("etc/sunshine/secureboot/enabled"); self.put("var/lib/sbctl/keys/db/db.key", "k")

    def test_sign_hook_is_silent_and_harmless_before_setup(self):
        r = self.run_tool("sign", "--hook")
        self.assertEqual((r.returncode, r.stdout, r.stderr, self.log()), (0, "", "", []))

    def test_sign_hook_signs_after_a_kernel_update_and_never_fails_the_update(self):
        self.enabled()
        r = self.run_tool("sign", "--hook")
        self.assertEqual(r.returncode, 0)
        self.assertEqual(len([l for l in self.log() if l.startswith("sbctl sign -s")]), 4)
        r = self.run_tool("sign", "--hook", SBCTL_FAIL="1")
        self.assertEqual(r.returncode, 0)
        self.assertIn("Do not restart", r.stderr)

    def test_reinstall_keeps_grub_secure_when_signing_is_on(self):
        self.enabled()
        self.run_tool("reinstall")
        self.assertIn("--disable-shim-lock", next(l for l in self.log() if l.startswith("grub-install")))
        self.assertTrue(any(l.startswith("sbctl sign") for l in self.log()))

    def test_reinstall_is_plain_when_signing_is_off(self):
        self.run_tool("reinstall")
        self.assertNotIn("--disable-shim-lock", self.calls.read_text())

    def test_undo_refuses_while_secure_boot_is_on(self):
        self.enabled(); self.firmware(secure=1, setup=0)
        r = self.run_tool("undo")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("switch it off", r.stdout)
        self.assertEqual(self.log(), [])
        self.assertTrue((self.root / "etc/sunshine/secureboot/enabled").exists())

    def test_undo_yes_does_not_override_the_refusal_while_secure_boot_is_on(self):
        """--yes only skips prompts; plain GRUB under enabled Secure Boot would not start, so it needs the explicit --even-if-enabled."""
        self.enabled(); self.firmware(secure=1, setup=0)
        r = self.run_tool("undo", "--yes")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("switch it off", r.stdout)
        self.assertIn("--even-if-enabled", r.stdout)
        self.assertEqual(self.log(), [])
        self.assertTrue((self.root / "etc/sunshine/secureboot/enabled").exists())

    def test_undo_even_if_enabled_is_the_explicit_override(self):
        self.enabled(); self.firmware(secure=1, setup=0)
        r = self.run_tool("undo", "--even-if-enabled")
        self.assertEqual(r.returncode, 0)
        self.assertFalse((self.root / "etc/sunshine/secureboot/enabled").exists())

    def test_undo_makes_grub_plain_and_moves_the_keys_aside(self):
        self.enabled()
        self.run_tool("undo")
        self.assertFalse((self.root / "etc/sunshine/secureboot/enabled").exists())
        self.assertNotIn("--disable-shim-lock", self.calls.read_text())
        self.assertFalse((self.root / "var/lib/sbctl/keys").exists())
        self.assertTrue(list((self.root / "var/lib/sbctl").glob("keys.undo-*")))

    def test_enroll_outside_setup_mode_explains_the_firmware_step(self):
        self.enabled()
        r = self.run_tool("enroll")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("firmware-setup", r.stdout)
        self.assertEqual(self.log(), [])


class Hook(unittest.TestCase):
    def test_the_hook_runs_after_kernel_and_grub_changes(self):
        text = HOOK.read_text()
        self.assertIn("Target = usr/lib/modules/*/vmlinuz", text)
        self.assertIn("Target = grub", text)
        self.assertIn("When = PostTransaction", text)
        self.assertIn("-- /usr/local/bin/sunshine-secureboot sign --hook", text)   # wrapped by hook-run: it can never fail the transaction


class Shipped(unittest.TestCase):
    def test_the_live_medium_carries_sbctl_for_an_offline_setup(self):
        pk = (ROOT / "profile/packages.x86_64").read_text().split()
        self.assertIn("sbctl", pk)

    def test_the_tool_is_executable(self):
        self.assertTrue(os.access(TOOL, os.X_OK))


if __name__ == "__main__":
    unittest.main()


class Wrapper(Fake):
    """/usr/local/bin/grub-install is GRUB's own, plus Secure Boot arguments and signing while signing is on."""
    WRAP = ROOT / "overlay/system/usr/local/bin/grub-install"

    def wrapped(self, *argv):
        src = self.WRAP.read_text().replace("real=/usr/bin/grub-install", f"real={self.bin}/real-grub-install").replace("/etc/sunshine", f"{self.root}/etc/sunshine")
        (self.bin / "grub-install").write_text(src)
        (self.bin / "grub-install").chmod(0o755)
        self.stub("real-grub-install", f'echo "real $*" >>{self.calls}')
        self.stub("sunshine-secureboot", f'exec bash {TOOL} "$@"')
        e = {"PATH": f"{self.bin}:/usr/bin:/bin", "SUNSHINE_ROOT": str(self.root), "NO_COLOR": "1", "SUNSHINE_I18N": "/nonexistent"}
        return subprocess.run(["bash", str(self.bin / "grub-install"), *argv], env=e, capture_output=True, text=True, timeout=30)

    def test_untouched_while_signing_is_off(self):
        self.wrapped("--target=x86_64-efi", "--efi-directory=/boot/efi")
        self.assertEqual(self.log(), ["real --target=x86_64-efi --efi-directory=/boot/efi"])

    def test_bios_installs_are_untouched_even_when_signing_is_on(self):
        self.put("etc/sunshine/secureboot/enabled")
        self.wrapped("--target=i386-pc", "/dev/vda")
        self.assertEqual(self.log(), ["real --target=i386-pc /dev/vda"])

    def test_uefi_install_gets_the_secure_arguments_and_is_signed(self):
        self.put("etc/sunshine/secureboot/enabled"); self.put("var/lib/sbctl/keys/db/db.key", "k")
        r = self.wrapped("--target=x86_64-efi", "--efi-directory=/boot/efi", "--removable")
        self.assertEqual(r.returncode, 0, r.stderr)
        real = next(l for l in self.log() if l.startswith("real"))
        self.assertIn("--disable-shim-lock", real); self.assertIn("--modules=", real)
        self.assertTrue(any(l.startswith("sbctl sign -s") for l in self.log()))

    def test_the_separate_word_form_of_the_target_gets_the_secure_arguments_too(self):
        self.put("etc/sunshine/secureboot/enabled"); self.put("var/lib/sbctl/keys/db/db.key", "k")
        r = self.wrapped("--target", "x86_64-efi", "--efi-directory=/boot/efi")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("--disable-shim-lock", next(l for l in self.log() if l.startswith("real")))

    def test_the_two_word_form_of_the_target_is_treated_the_same(self):
        # break-7: `--target x86_64-efi` (a space instead of =) skipped the wrapper and left an unsigned GRUB that Secure Boot refuses
        self.put("etc/sunshine/secureboot/enabled"); self.put("var/lib/sbctl/keys/db/db.key", "k")
        r = self.wrapped("--target", "x86_64-efi", "--efi-directory=/boot/efi")
        self.assertEqual(r.returncode, 0, r.stderr)
        real = next(l for l in self.log() if l.startswith("real"))
        self.assertIn("--disable-shim-lock", real)
        self.assertTrue(any(l.startswith("sbctl sign -s") for l in self.log()))

    def test_a_bios_target_in_two_word_form_is_untouched(self):
        self.put("etc/sunshine/secureboot/enabled")
        self.wrapped("--target", "i386-pc", "/dev/vda")
        self.assertEqual(self.log(), ["real --target i386-pc /dev/vda"])

    def test_a_failed_install_is_not_signed(self):
        self.put("etc/sunshine/secureboot/enabled")
        self.wrapped("--version")
        self.calls.write_text("")
        self.stub("real-grub-install", f'echo "real $*" >>{self.calls}; exit 4')
        e = {"PATH": f"{self.bin}:/usr/bin:/bin", "SUNSHINE_ROOT": str(self.root), "SUNSHINE_I18N": "/nonexistent"}
        r = subprocess.run(["bash", str(self.bin / "grub-install"), "--target=x86_64-efi"], env=e, capture_output=True, text=True)
        self.assertEqual(r.returncode, 4)
        self.assertEqual([l for l in self.log() if l.startswith("sbctl")], [])


class Doctor(unittest.TestCase):
    def test_doctor_checks_the_signatures_only_when_signing_was_set_up_and_fixes_with_sign(self):
        text = (ROOT / "profile/airootfs/usr/local/bin/sunshine-doctor").read_text()
        self.assertIn("/etc/sunshine/secureboot/enabled", text)
        self.assertIn("sbctl verify", text)
        self.assertIn("sunshine-secureboot sign", text)
