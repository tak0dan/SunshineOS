#!/usr/bin/env bash
# Secure Boot in a real firmware: OVMF with Secure Boot ON and only the keys that sunshine-secureboot created.
#   test/secureboot-vm.sh            (needs qemu, grub-mkimage, mtools, mkfs.fat; sbctl and virt-fw-vars from SB_TOOLS)
# SB_TOOLS=DIR holds sbctl/usr/bin/sbctl and vf/usr/bin/virt-fw-vars + vf/usr/lib/python*/site-packages (unpacked official packages, never installed).
# What it proves, with the REAL sunshine-secureboot (a scratch root, no root rights, nothing on the host changes):
#   A  GRUB (modules inside, --disable-shim-lock) + kernel, both signed by `sunshine-secureboot setup`, keys enrolled -> the kernel starts and says "Secure boot enabled"
#   B  the same GRUB unsigned -> the firmware refuses it
#   C  GRUB signed, kernel unsigned -> GRUB starts, the kernel is refused
# What it does NOT prove: grub-install itself (a grub-mkimage stand-in builds the same image: the same modules and --disable-shim-lock), LUKS prompts, real hardware.
# The VM waits for the shared slot (flock /var/tmp/sunshine-vm-slot.lock), 3 GiB, no network, about 20 s each; the work directory is deleted at the end.
set -u
here=$(cd "$(dirname "$0")/.." && pwd)
TOOLS=${SB_TOOLS:-/var/tmp/teamA-sb}
SBCTL=$TOOLS/sbctl/usr/bin/sbctl; VFW=$TOOLS/vf/usr/bin/virt-fw-vars
KERNEL=${SB_KERNEL:-$(ls /boot/vmlinuz-* 2>/dev/null | head -1)}
OVMF=/usr/share/edk2/x64
for need in "$SBCTL" "$VFW" "$KERNEL" "$OVMF/OVMF_CODE.secboot.4m.fd" "$OVMF/OVMF_VARS.4m.fd"; do [ -e "$need" ] || { echo "SKIP: $need is missing"; exit 77; }; done
for c in qemu-system-x86_64 grub-mkimage mcopy mkfs.fat flock; do command -v $c >/dev/null || { echo "SKIP: $c is missing"; exit 77; }; done
W=$(mktemp -d /var/tmp/sunshine-sbvm.XXXXXX); trap 'rm -rf "$W"' EXIT
R=$W/root; mkdir -p "$R"/{bin,boot/efi/EFI/BOOT,boot/efi/EFI/SunshineOS,boot/grub,var/lib/sbctl,sys/firmware/efi/efivars,usr/lib/grub,usr/share/grub,etc} "$W/bin"
pass=0; fail=0
check() { if eval "$2"; then pass=$((pass+1)); echo "PASS  $1"; else fail=$((fail+1)); echo "FAIL  $1"; fi; }

# the host's GRUB modules and sbat, as a "root" the tool can read
ln -s /usr/lib/grub/x86_64-efi "$R/usr/lib/grub/x86_64-efi"; cp /usr/share/grub/sbat.csv "$R/usr/share/grub/" 2>/dev/null
printf 'insmod part_gpt\ninsmod fat\n' > "$R/boot/grub/grub.cfg"
cp "$KERNEL" "$R/boot/vmlinuz-linux"
printf '\6\0\0\0\1' > "$R/sys/firmware/efi/efivars/SetupMode-8be4df61-93ca-11d2-aa0d-00e098032b8c"   # the firmware is in Setup Mode
printf '\6\0\0\0\0' > "$R/sys/firmware/efi/efivars/SecureBoot-8be4df61-93ca-11d2-aa0d-00e098032b8c"

# sbctl pointed at the scratch root; enrolling goes into a copy of the firmware variables instead of efivarfs
cat > "$W/sbctl.conf" <<EOF
keydir: $R/var/lib/sbctl/keys
guid: $R/var/lib/sbctl/GUID
files_db: $R/var/lib/sbctl/files.json
bundles_db: $R/var/lib/sbctl/bundles.json
landlock: false
EOF
cat > "$W/bin/sbctl" <<EOF
#!/bin/bash
if [ "\$1" = enroll-keys ]; then touch "$W/enrolled"; exit 0; fi
exec "$SBCTL" --config "$W/sbctl.conf" --disable-landlock "\$@"
EOF
# grub-install stand-in: the image grub-install builds, from the arguments the tool passes
cat > "$W/bin/grub-install" <<EOF
#!/bin/bash
mods=; for a in "\$@"; do case "\$a" in --modules=*) mods=\${a#--modules=};; esac; done
[ -n "\$mods" ] || { echo "no --modules: not the Secure Boot image" >&2; exit 1; }
echo "grub-install \$*" >> "$W/grub-install.calls"
grub-mkimage -O x86_64-efi -o "$R/boot/efi/EFI/SunshineOS/grubx64.efi" -p /boot/grub -c "$W/emb.cfg" --disable-shim-lock \$mods serial terminal efi_gop 2>/dev/null || exit 1
cp "$R/boot/efi/EFI/SunshineOS/grubx64.efi" "$R/boot/efi/EFI/BOOT/BOOTX64.EFI"
EOF
cat > "$W/emb.cfg" <<'EOF'
set timeout=0
serial --unit=0 --speed=115200
terminal_input serial
terminal_output serial
search --file --set=root /vmlinuz
echo "SUNSHINE-GRUB-RUNNING"
linux /vmlinuz console=ttyS0 panic=-1 loglevel=7
boot
EOF
chmod +x "$W/bin/"*
export PATH="$W/bin:$PATH" SUNSHINE_ROOT="$R" SUNSHINE_I18N=/nonexistent NO_COLOR=1
out=$(bash "$here/overlay/system/usr/local/bin/sunshine-secureboot" setup --yes 2>&1); rc=$?
echo "$out" | sed 's/^/  | /'
check "setup ran to the end" "[ $rc = 0 ]"
check "the keys were handed to the firmware step (enroll-keys -m)" "[ -e $W/enrolled ]"
check "GRUB was installed with its modules and without shim lock" "grep -q -- '--disable-shim-lock' $W/grub-install.calls && grep -q 'cryptodisk' $W/grub-install.calls"
check "sbctl sees GRUB and the kernel signed" "$W/bin/sbctl verify 2>&1 | grep -c 'is signed' | grep -qE '^[2-9]'"

# the firmware variables with these keys (what 'sbctl enroll-keys -m' writes; Microsoft's are left out here: nothing in this test needs them)
export PYTHONPATH=$(echo "$TOOLS"/vf/usr/lib/python*/site-packages)
guid=$(cat "$R/var/lib/sbctl/GUID")
python "$VFW" -i "$OVMF/OVMF_VARS.4m.fd" -o "$W/vars.fd" --set-pk "$guid" "$R/var/lib/sbctl/keys/PK/PK.pem" --add-kek "$guid" "$R/var/lib/sbctl/keys/KEK/KEK.pem" --add-db "$guid" "$R/var/lib/sbctl/keys/db/db.pem" --secure-boot >/dev/null 2>&1
check "firmware variables built with Secure Boot on" "[ -s $W/vars.fd ]"

disk() {   # disk NAME GRUB KERNEL: a FAT disk with the EFI loader and the kernel at /vmlinuz
  truncate -s 128M "$W/$1.img"; mkfs.fat -F32 "$W/$1.img" >/dev/null
  mcopy -i "$W/$1.img" -s "$R/boot/efi/EFI" ::/EFI 2>/dev/null
  [ "$2" = unsigned ] && { cp "$W/unsigned.efi" "$W/u.efi"; mcopy -o -i "$W/$1.img" "$W/u.efi" ::/EFI/BOOT/BOOTX64.EFI; }
  if [ "$3" = unsigned ]; then mcopy -i "$W/$1.img" "$KERNEL" ::/vmlinuz; else mcopy -i "$W/$1.img" "$R/boot/vmlinuz-linux" ::/vmlinuz; fi
}
boot() {   # boot NAME: the serial log goes to $W/NAME.log
  cp "$W/vars.fd" "$W/$1.vars"
  flock /var/tmp/sunshine-vm-slot.lock timeout 75 qemu-system-x86_64 -machine q35,smm=on -m 3072 -smp 2 -display none -no-reboot -net none \
    -global driver=cfi.pflash01,property=secure,value=on \
    -drive if=pflash,format=raw,unit=0,file=$OVMF/OVMF_CODE.secboot.4m.fd,readonly=on -drive if=pflash,format=raw,unit=1,file="$W/$1.vars" \
    -drive file="$W/$1.img",format=raw,if=virtio -serial file:"$W/$1.log" >/dev/null 2>&1
}
# the same GRUB image, never signed
grub-mkimage -O x86_64-efi -o "$W/unsigned.efi" -p /boot/grub -c "$W/emb.cfg" --disable-shim-lock part_gpt fat normal linux search search_fs_file echo serial terminal configfile test efi_gop gzio 2>/dev/null

disk a signed signed; boot a
check "A: signed GRUB and kernel start under Secure Boot" "grep -q SUNSHINE-GRUB-RUNNING $W/a.log && grep -q 'Linux version' $W/a.log"
check "A: the kernel reports Secure Boot enabled" "grep -qiE 'secure boot enabled' $W/a.log"
disk b unsigned signed; boot b
check "B: an unsigned GRUB is refused by the firmware" "! grep -q SUNSHINE-GRUB-RUNNING $W/b.log"
disk c signed unsigned; boot c
check "C: GRUB starts but an unsigned kernel does not" "grep -q SUNSHINE-GRUB-RUNNING $W/c.log && ! grep -q 'Linux version' $W/c.log"
[ -z "${SB_EVIDENCE:-}" ] || { mkdir -p "$SB_EVIDENCE" && cp "$W"/*.log "$SB_EVIDENCE/"; }
echo "$pass passed, $fail failed"
[ $fail = 0 ]
