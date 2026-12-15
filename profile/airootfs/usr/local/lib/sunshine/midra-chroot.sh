#!/usr/bin/env bash
# Midra: runs INSIDE the unpacked Gentoo stage3 (chroot). Usage: midra-chroot.sh [all | STEP...]
# Each step is idempotent and leaves a stamp; re-running after an interruption skips finished steps and resumes emerge.
# Settings come from $MIDRA_ENV (default /root/.midra-install.env): MIDRA_USER MIDRA_HASHFILE CPU_FLAGS MAKEOPTS JOBS BOOT_MODE(uefi|bios) BOOT_DISK LUKS(0|1) ROOTFS
set -uo pipefail
ENVF=${MIDRA_ENV:-/root/.midra-install.env}; [ -f "$ENVF" ] && . "$ENVF"
P=${MIDRA_PORTAGE:-/etc/portage}                 # overridable so unit tests run on a fake root
STATE=${MIDRA_STATE:-/var/lib/sunshine/midra}
LOG=${MIDRA_LOG:-/var/log/sunshine-midra.log}
STEPS=(portage_conf sync profile binhost kernel boot_tools network plasma sddm user services sunshine_tools update_tools)
mkdir -p "$STATE/stamps" "$(dirname "$LOG")" 2>/dev/null
say() { echo "Midra [$1]: $2" | tee -a "$LOG"; }
die() { say "$1" "FAILED: $2" >&2; exit 1; }

# emerge with resume: a killed or failed emerge continues where it stopped (3 tries, then fail loudly)
emerge_retry() {
  local n=0
  emerge "$@" >>"$LOG" 2>&1 && return 0
  while [ $n -lt 3 ]; do
    n=$((n+1)); say emerge "retry $n: emerge --resume (keeps what is already installed)"
    emerge --resume --skipfirst=n >>"$LOG" 2>&1 && return 0
    emerge --resume >>"$LOG" 2>&1 && return 0
    sleep "${MIDRA_RETRY_SLEEP:-5}"
  done
  return 1
}
EM=(--getbinpkg --usepkg --quiet-build=y --with-bdeps=n)

step_portage_conf() {
  local mk=$P/make.conf
  install -d "$P/package.use" "$P/package.accept_keywords" "$P/package.license" "$P/repos.conf" "$P/binrepos.conf"
  # generic -O2: the binary host builds for x86-64, so only the CPU_FLAGS_X86 hint is machine specific (no -march=native, no rebuilds)
  python3 - "$mk" "${CPU_FLAGS:-}" "${MAKEOPTS:--j2}" "${JOBS:-1}" <<'PY' 
import re,sys
mk,flags,mo,jobs=sys.argv[1:5]
t=open(mk).read() if __import__('os').path.exists(mk) else ""
t=re.sub(r"# sunshine-midra begin.*?# sunshine-midra end\n","",t,flags=re.S)
t+=f'''# sunshine-midra begin
MAKEOPTS="{mo}"
EMERGE_DEFAULT_OPTS="--jobs={jobs} --load-average={mo[2:] if mo.startswith("-j") else 2}"
FEATURES="${{FEATURES}} getbinpkg binpkg-request-signature"
CPU_FLAGS_X86="{flags}"
GRUB_PLATFORMS="efi-64 pc"
ACCEPT_LICENSE="-* @FREE @BINARY-REDISTRIBUTABLE"
VIDEO_CARDS="amdgpu intel nouveau radeon virgl vesa fbdev"
INPUT_DEVICES="libinput"
# sunshine-midra end
'''
open(mk,"w").write(t)
PY
  grep -q 'sunshine-midra begin' "$mk" || die portage_conf "cannot write make.conf"
  printf 'sys-kernel/installkernel dracut grub\nsys-boot/grub mount device-mapper\nsys-fs/cryptsetup -argon2-openssl\nsys-apps/systemd boot\n' > "$P/package.use/sunshine-midra"
  printf 'sys-kernel/linux-firmware linux-fw-redistributable no-source-code\nsys-firmware/intel-microcode intel-ucode\n' > "$P/package.license/sunshine-midra"
}

step_sync() {
  # webrsync verifies the signed snapshot with Gentoo's release keys (getuto/gemato); faster and safer than a plain rsync of the full tree
  command -v getuto >/dev/null && getuto >>"$LOG" 2>&1
  [ -n "$(ls -A "${MIDRA_REPO:-/var/db/repos/gentoo}" 2>/dev/null)" ] && [ -z "${MIDRA_FORCE_SYNC:-}" ] || emerge-webrsync >>"$LOG" 2>&1 || emerge --sync >>"$LOG" 2>&1 || die sync "no snapshot could be fetched"
}

step_profile() {
  local want
  want=$(eselect profile list | awk '{print $2}' | grep -E '^default/linux/amd64/[0-9.]+/desktop/plasma/systemd$' | sort -V | tail -1)
  [ -n "$want" ] || want=$(eselect profile list | awk '{print $2}' | grep -E '^default/linux/amd64/[0-9.]+/desktop/systemd$' | sort -V | tail -1)
  [ -n "$want" ] || die profile "no Plasma/desktop systemd profile in this tree"
  eselect profile set "$want" >>"$LOG" 2>&1 || die profile "eselect failed for $want"
  say profile "$want"
}

step_binhost() {
  local f=$P/binrepos.conf/gentoobinhost.conf ver=${MIDRA_BINHOST_VER:-}
  [ -n "$ver" ] || ver=$(readlink "$P/make.profile" 2>/dev/null | grep -oE 'amd64/[0-9.]+' | head -1 | cut -d/ -f2)
  [ -n "$ver" ] || ver=23.0
  # a stage3 ships this file already; only rewrite it when it is missing so Gentoo's own choice of sub-tree stays
  [ -s "$f" ] || printf '[gentoobinhost]\npriority = 1\nsync-uri = https://distfiles.gentoo.org/releases/amd64/binpackages/%s/x86-64/\n' "$ver" > "$f"
  grep -q '^sync-uri' "$f" || die binhost "binrepos.conf has no sync-uri"
}

step_kernel() {
  emerge_retry "${EM[@]}" sys-kernel/installkernel sys-kernel/gentoo-kernel-bin sys-kernel/linux-firmware sys-firmware/intel-microcode sys-fs/btrfs-progs sys-fs/cryptsetup sys-fs/dosfstools sys-fs/e2fsprogs || die kernel "emerge failed"
}

step_boot_tools() {
  emerge_retry "${EM[@]}" sys-boot/grub sys-boot/efibootmgr sys-boot/os-prober || die boot "grub emerge failed"
  [ "${LUKS:-0}" = 1 ] && { grep -q '^GRUB_ENABLE_CRYPTODISK' /etc/default/grub 2>/dev/null || echo 'GRUB_ENABLE_CRYPTODISK=y' >> /etc/default/grub; }
  local id=${MIDRA_BOOT_ID:-Sunshine-Midra}
  if [ "${BOOT_MODE:-uefi}" = uefi ]; then
    grub-install --target=x86_64-efi --efi-directory=/boot/efi --bootloader-id="$id" --removable >>"$LOG" 2>&1 || die boot "grub-install (UEFI) failed"
  else
    [ -n "${BOOT_DISK:-}" ] || die boot "BIOS install without a target disk"
    grub-install --target=i386-pc "$BOOT_DISK" >>"$LOG" 2>&1 || die boot "grub-install (BIOS) failed"
  fi
  sed -i 's/^#\?GRUB_DISTRIBUTOR=.*/GRUB_DISTRIBUTOR="Sunshine Midra"/' /etc/default/grub 2>/dev/null || true
  grub-mkconfig -o /boot/grub/grub.cfg >>"$LOG" 2>&1 || die boot "grub-mkconfig failed"
  grep -q 'vmlinuz' /boot/grub/grub.cfg || die boot "grub.cfg lists no kernel"
}

step_network() {
  emerge_retry "${EM[@]}" net-misc/networkmanager net-misc/chrony app-admin/sudo sys-apps/man-db sys-process/cronie app-shells/bash-completion || die network "emerge failed"
  systemctl enable NetworkManager.service chronyd.service >>"$LOG" 2>&1 || true
}

step_plasma() {
  emerge_retry "${EM[@]}" kde-plasma/plasma-meta kde-apps/dolphin kde-apps/konsole kde-apps/kate kde-apps/ark www-client/firefox-bin media-fonts/noto media-fonts/noto-emoji || die plasma "emerge failed"
}

step_sddm() {
  emerge_retry "${EM[@]}" gui-apps/sddm || true     # already a plasma-meta dependency; the call only makes sure
  systemctl enable sddm.service >>"$LOG" 2>&1 || ln -sf /usr/lib/systemd/system/sddm.service /etc/systemd/system/display-manager.service
  install -d /etc/sddm.conf.d
  printf '[Theme]\nCurrent=sunrise\n' > /etc/sddm.conf.d/sunshine.conf
}

step_user() {
  [ -n "${MIDRA_USER:-}" ] && [ -s "${MIDRA_HASHFILE:-/nonexistent}" ] || die user "no user or password hash was handed over"
  [[ $MIDRA_USER =~ ^[a-z_][a-z0-9_-]{0,31}$ ]] || die user "invalid user name"
  getent group wheel >/dev/null || groupadd wheel
  for g in video audio input users; do getent group $g >/dev/null || groupadd -r $g; done
  id "$MIDRA_USER" >/dev/null 2>&1 || useradd -m -s /bin/bash -G wheel,video,audio,input,users "$MIDRA_USER" || die user "useradd failed"
  usermod -p "$(head -1 "$MIDRA_HASHFILE")" "$MIDRA_USER" || die user "setting the password hash failed"
  install -d -m750 /etc/sudoers.d; echo '%wheel ALL=(ALL:ALL) ALL' > /etc/sudoers.d/10-wheel; chmod 440 /etc/sudoers.d/10-wheel
  passwd -l root >>"$LOG" 2>&1 || true
}

step_services() {
  systemd-machine-id-setup >>"$LOG" 2>&1 || true
  [ -s /etc/hostname ] || echo midra > /etc/hostname
  echo "NAME=\"Sunshine OS (Midra)\"" > /etc/sunshine-edition 2>/dev/null
  install -d /etc/sunshine /var/lib/sunshine; echo midra > /var/lib/sunshine/flavor; echo Midra > /etc/sunshine/edition
  systemctl set-default graphical.target >>"$LOG" 2>&1 || ln -sf /usr/lib/systemd/system/graphical.target /etc/systemd/system/default.target
  systemctl preset-all >>"$LOG" 2>&1 || true
}

# the Sunshine tools were copied from the live ISO by sunshine-midra-install (scripts and data only); here: make them usable
step_sunshine_tools() {
  [ -x /usr/local/bin/sunshine-portage ] && ln -sf sunshine-portage /usr/local/bin/pacman
  say sunshine_tools "interpreter: $( [ -x /usr/local/bin/sunshine-portage ] && echo sunshine-portage || echo 'not provided by this ISO (use emerge directly)')"
}

step_update_tools() {
  install -d /usr/local/sbin
  install -m755 /usr/local/lib/sunshine/midra-update.sh /usr/local/sbin/sunshine-midra-update 2>/dev/null || die update_tools "midra-update.sh is missing"
}

run_step() {
  local s=$1
  [ -e "$STATE/stamps/$s" ] && { say "$s" "already done, skipping"; return 0; }
  say "$s" "start $(date +%T)"
  "step_$s" || die "$s" "step returned an error"
  : > "$STATE/stamps/$s"; say "$s" "done $(date +%T)"
}

if [ "${1:-}" = source ]; then return 0 2>/dev/null || exit 0; fi
want=("$@"); { [ ${#want[@]} -eq 0 ] || [ "${want[0]}" = all ]; } && want=("${STEPS[@]}")
for s in "${want[@]}"; do declare -F "step_$s" >/dev/null || die "$s" "unknown step"; run_step "$s"; done
