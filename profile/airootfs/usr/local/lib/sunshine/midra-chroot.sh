#!/usr/bin/env bash
# Midra: runs INSIDE the unpacked Gentoo stage3 (chroot). Usage: midra-chroot.sh [all | STEP...]
# Each step is idempotent and leaves a stamp; re-running after an interruption skips finished steps and resumes emerge.
# Settings come from $MIDRA_ENV (default /root/.midra-install.env): MIDRA_USER MIDRA_HASHFILE CPU_FLAGS MAKEOPTS JOBS BOOT_MODE(uefi|bios) BOOT_DISK LUKS(0|1) ROOTFS
set -uo pipefail
ENVF=${MIDRA_ENV:-/root/.midra-install.env}; [ -f "$ENVF" ] && . "$ENVF"
P=${MIDRA_PORTAGE:-/etc/portage}                 # overridable so unit tests run on a fake root
STATE=${MIDRA_STATE:-/var/lib/sunshine/midra}
LOG=${MIDRA_LOG:-/var/log/sunshine-midra.log}
STEPS=(portage_conf sync profile binhost precheck locale kernel initramfs boot_tools network plasma nvidia sddm user services sunshine_tools update_tools verify)
# the whole package set in one place: the precheck, the install steps and `plan` all use it
K_PKGS=(sys-kernel/installkernel sys-kernel/gentoo-kernel-bin sys-kernel/dracut sys-kernel/linux-firmware sys-firmware/intel-microcode)
F_PKGS=(sys-fs/btrfs-progs sys-fs/cryptsetup sys-fs/dosfstools sys-fs/e2fsprogs)   # before the kernel: its postinst runs dracut and the initramfs needs these
B_PKGS=(sys-boot/grub sys-boot/efibootmgr sys-boot/os-prober)
N_PKGS=(net-misc/networkmanager net-misc/chrony app-admin/sudo sys-apps/man-db sys-process/cronie app-shells/bash-completion)
P_PKGS=(kde-plasma/plasma-meta kde-apps/dolphin kde-apps/konsole kde-apps/kate kde-apps/ark www-client/firefox-bin media-fonts/noto media-fonts/noto-emoji)
# packages whose source build takes hours: the precheck refuses the install when the binary host does not carry them
HEAVY='(sys-devel/(gcc|llvm|clang)|dev-lang/(rust|go)|dev-qt/qtwebengine|net-libs/nodejs|sys-kernel/gentoo-kernel[^-]|www-client/firefox[^-])'
[ "${1:-}" = source ] && return 0   # `. midra-chroot.sh source` only reads STEPS and the package lists
mkdir -p "$STATE/stamps" "$(dirname "$LOG")" 2>/dev/null
say() { echo "Midra [$1]: $2" | tee -a "$LOG"; }
die() { say "$1" "FAILED: $2" >&2; exit 1; }

# the long install must not look frozen: a line every minute with the number of installed packages, also written to $STATE/progress for a watcher
pkgs_installed() { ls -d /var/db/pkg/*/* 2>/dev/null | wc -l; }
heartbeat() {
  while kill -0 "$1" 2>/dev/null; do
    sleep "${MIDRA_BEAT:-60}"; kill -0 "$1" 2>/dev/null || break
    say progress "$(pkgs_installed) packages installed ($(date +%T))"; write_progress
  done
}
write_progress() { printf 'step=%s index=%s/%s packages=%s time=%s\n' "${CUR:-}" "${IDX:-0}" "${#STEPS[@]}" "$(pkgs_installed)" "$(date +%T)" > "$STATE/progress"; }

# emerge, then rerun the same command up to 3 times: --noreplace skips what is already installed, so only the missing part is fetched again
emerge_retry() {
  local n=0
  while :; do
    emerge --noreplace "$@" >>"$LOG" 2>&1 & local ep=$!
    heartbeat $ep & local hp=$!
    wait $ep; local rc=$?; pkill -P $hp 2>/dev/null; kill $hp 2>/dev/null
    [ $rc -eq 0 ] && return 0
    [ $n -lt 3 ] || return 1
    n=$((n+1)); say emerge "retry $n (what is already installed is kept)"
    sleep "${MIDRA_RETRY_SLEEP:-5}"
  done
}
EM=(--getbinpkg --usepkg --quiet-build=y --with-bdeps=n)
[ -n "${MIDRA_DRY:-}" ] && EM+=(--pretend)   # dry run: resolve and print, install nothing

step_portage_conf() {
  local mk=$P/make.conf
  install -d "$P/package.use" "$P/package.license" "$P/repos.conf" "$P/binrepos.conf"
  # Measured (research/410-midra.md): CPU_FLAGS_X86 or extra USE flags make the binary host's packages mismatch and turn
  # 11 source builds into 20+, so make.conf only gets jobs, licences and the binary-package features. The stage3's CFLAGS stay.
  python3 - "$mk" "${MAKEOPTS:--j2}" "${JOBS:-1}" <<'PY'
import os,re,sys
mk,mo,jobs=sys.argv[1:4]
t=open(mk).read() if os.path.exists(mk) else ""
t=re.sub(r"# sunshine-midra begin.*?# sunshine-midra end\n","",t,flags=re.S)
t+=f"""# sunshine-midra begin
MAKEOPTS="{mo}"
EMERGE_DEFAULT_OPTS="--jobs={jobs} --load-average={mo[2:] if mo.startswith("-j") else 2}"
FEATURES="${{FEATURES}} getbinpkg binpkg-request-signature parallel-fetch"
ACCEPT_LICENSE="-* @FREE @BINARY-REDISTRIBUTABLE"
GRUB_PLATFORMS="efi-64 pc"
# sunshine-midra end
"""
open(mk,"w").write(t)
PY
  grep -q 'sunshine-midra begin' "$mk" || die portage_conf "cannot write make.conf"
  # installkernel: dracut builds the initramfs, grub gets the entry; minizip-ng compat is the one change Plasma's dependency tree needs
  printf 'sys-kernel/installkernel dracut grub\nsys-boot/grub mount device-mapper\n>=sys-libs/minizip-ng-4.2.1 compat\n' > "$P/package.use/sunshine-midra"
  printf 'sys-kernel/linux-firmware linux-fw-redistributable no-source-code\nsys-firmware/intel-microcode intel-ucode\n' > "$P/package.license/sunshine-midra"
}

step_sync() {
  # webrsync verifies the signed snapshot (getuto/gemato keys); the stage3 already carries a tree, so this only refreshes it
  command -v getuto >/dev/null && getuto >>"$LOG" 2>&1
  emerge-webrsync >>"$LOG" 2>&1 || emerge --sync >>"$LOG" 2>&1 || [ -n "$(ls -A "${MIDRA_REPO:-/var/db/repos/gentoo}" 2>/dev/null)" ] || die sync "no Portage tree available"
}

step_profile() {
  local want
  want=$(eselect profile list | awk '{print $2}' | grep -E '^default/linux/amd64/[0-9.]+/desktop/plasma/systemd$' | sort -V | tail -1)
  [ -n "$want" ] || die profile "no Plasma/systemd profile in this tree"
  eselect profile set "$want" >>"$LOG" 2>&1 || die profile "eselect failed for $want"
  say profile "$want"
}

step_binhost() {
  local ver=${MIDRA_BINHOST_VER:-}
  # the stage3 ships binrepos.conf/gentoo.conf (with verify-signature); only write one when no file has a sync-uri
  grep -qs '^sync-uri' "$P"/binrepos.conf/*.conf && return 0
  [ -n "$ver" ] || ver=$(readlink "$P/make.profile" 2>/dev/null | grep -oE 'amd64/[0-9.]+' | head -1 | cut -d/ -f2)
  printf '[gentoo]\npriority = 1\nsync-uri = https://distfiles.gentoo.org/releases/amd64/binpackages/%s/x86-64/\nverify-signature = true\nlocation = /var/cache/binhost/gentoo\n' "${ver:-23.0}" > "$P/binrepos.conf/gentoo.conf"
}

all_pkgs() { printf '%s\n' "${F_PKGS[@]}" "${K_PKGS[@]}" "${B_PKGS[@]}" "${N_PKGS[@]}" "${P_PKGS[@]}"; }

# resolve the whole install without installing anything; refuse when the binary host would not cover a heavy package
step_precheck() {
  local out=$STATE/plan.txt bin src
  emerge --pretend --verbose --getbinpkg --usepkg --with-bdeps=n --noreplace $(all_pkgs) >"$out" 2>&1 || { tail -30 "$out" | tee -a "$LOG" >&2; die precheck "Portage cannot resolve the package set (see $out)"; }
  bin=$(grep -c '^\[binary' "$out"); src=$(grep -c '^\[ebuild' "$out")
  say precheck "$bin binary packages, $src built from source"
  if grep '^\[ebuild' "$out" | grep -Eq "$HEAVY" && [ -z "${MIDRA_ALLOW_SOURCE:-}" ]; then
    grep '^\[ebuild' "$out" | grep -E "$HEAVY" | tee -a "$LOG" >&2
    die precheck "the binary host does not carry a heavy package right now; refusing a multi-hour source build (MIDRA_ALLOW_SOURCE=1 overrides)"
  fi
}

step_locale() {
  # Calamares wrote /etc/locale.gen and /etc/locale.conf for the Arch target; Gentoo still has to generate the locales
  grep -qE '^en_US.UTF-8' /etc/locale.gen 2>/dev/null || echo 'en_US.UTF-8 UTF-8' >> /etc/locale.gen
  locale-gen >>"$LOG" 2>&1 || die locale "locale-gen failed"
  [ -s /etc/locale.conf ] || echo 'LANG=en_US.UTF-8' > /etc/locale.conf
}

step_kernel() {
  emerge_retry "${EM[@]}" "${F_PKGS[@]}" || die kernel "filesystem tools failed"
  emerge_retry "${EM[@]}" "${K_PKGS[@]}" || die kernel "kernel emerge failed"
  if [ "${LUKS:-0}" = 1 ]; then   # as oddlama/gentoo-install does: systemd needs cryptsetup support for an encrypted root
    echo 'sys-apps/systemd cryptsetup' > "$P/package.use/sunshine-midra-luks"
    emerge_retry "${EM[@]}" --changed-use --oneshot sys-apps/systemd || die kernel "systemd with cryptsetup support failed"
  fi
}

# installkernel names the image /boot/kernel-* (older layouts vmlinuz-*); grub's 10_linux knows both
have_kernel() { compgen -G '/boot/kernel-*' >/dev/null || compgen -G '/boot/vmlinuz-*' >/dev/null; }

# built after cryptsetup and btrfs-progs are installed, with the modules the Calamares layout needs
step_initramfs() {
  [ -n "${MIDRA_DRY:-}" ] && return 0
  install -d /etc/dracut.conf.d
  { echo 'hostonly="no"'; echo 'add_dracutmodules+=" btrfs "'
    if [ "${LUKS:-0}" = 1 ]; then echo 'add_dracutmodules+=" crypt "'; echo 'install_items+=" /etc/crypttab /crypto_keyfile.bin "'; fi
  } > /etc/dracut.conf.d/10-sunshine-midra.conf
  # a kernel whose postinst failed once (or ran before the tools were there) is merged but not installed into /boot: Portage's own advice is --config
  have_kernel || emerge --config sys-kernel/gentoo-kernel-bin >>"$LOG" 2>&1 || die initramfs "installing the kernel into /boot failed"
  dracut --regenerate-all --force >>"$LOG" 2>&1 || die initramfs "dracut failed"
  ls /boot/initramfs-*.img >/dev/null 2>&1 || die initramfs "no initramfs was written to /boot"
}

# encrypted root: unlock every device of crypttab inside the initramfs
midra_luks_cmdline() { awk '!/^#/ && $2 ~ /^UUID=/ {sub("UUID=","",$2); printf "rd.luks.uuid=%s ", $2}' /etc/crypttab 2>/dev/null; }

step_boot_tools() {
  emerge_retry "${EM[@]}" "${B_PKGS[@]}" || die boot "grub emerge failed"
  [ -n "${MIDRA_DRY:-}" ] && return 0
  local g=${MIDRA_GRUB_DEFAULT:-/etc/default/grub} cmd=
  [ "${LUKS:-0}" = 1 ] && cmd=$(midra_luks_cmdline)
  { echo 'GRUB_DISTRIBUTOR="Sunshine Midra"'; echo 'GRUB_TIMEOUT=5'
    [ "${LUKS:-0}" = 1 ] && echo 'GRUB_ENABLE_CRYPTODISK=y'
    echo "GRUB_CMDLINE_LINUX=\"${cmd% }\""; } > "$g"
  local id=${MIDRA_BOOT_ID:-SunshineOS}
  if [ "${BOOT_MODE:-uefi}" = uefi ]; then
    # the loader id Calamares used, so the firmware entry now starts this GRUB; the removable path is the fallback
    ${MIDRA_GRUB_INSTALL:-grub-install} --target=x86_64-efi --efi-directory=/boot/efi --bootloader-id="$id" ${MIDRA_GRUB_ARGS:-} >>"$LOG" 2>&1 || die boot "grub-install (UEFI) failed"
    ${MIDRA_GRUB_INSTALL:-grub-install} --target=x86_64-efi --efi-directory=/boot/efi --removable ${MIDRA_GRUB_ARGS:-} >>"$LOG" 2>&1 || die boot "grub-install (UEFI fallback) failed"
    [ "${BIOS_ALSO:-0}" = 1 ] && [ -n "${BOOT_DISK:-}" ] && { ${MIDRA_GRUB_INSTALL:-grub-install} --target=i386-pc ${MIDRA_GRUB_ARGS:-} "$BOOT_DISK" >>"$LOG" 2>&1 || die boot "grub-install (BIOS, hybrid layout) failed"; }
  else
    [ -n "${BOOT_DISK:-}" ] || die boot "BIOS install without a target disk"
    ${MIDRA_GRUB_INSTALL:-grub-install} --target=i386-pc ${MIDRA_GRUB_ARGS:-} "$BOOT_DISK" >>"$LOG" 2>&1 || die boot "grub-install (BIOS) failed"
  fi
  grub-mkconfig -o /boot/grub/grub.cfg >>"$LOG" 2>&1 || die boot "grub-mkconfig failed"
  { grep -qE '(vmlinuz|kernel)-' /boot/grub/grub.cfg && grep -q 'initrd' /boot/grub/grub.cfg; } || die boot "grub.cfg lists no kernel with an initramfs"
}

step_network() {
  emerge_retry "${EM[@]}" "${N_PKGS[@]}" || die network "emerge failed"
  [ -n "${MIDRA_DRY:-}" ] && return 0
  systemctl enable NetworkManager.service chronyd.service cronie.service >>"$LOG" 2>&1 || die network "enabling NetworkManager failed"
}

step_plasma() { emerge_retry "${EM[@]}" "${P_PKGS[@]}" || die plasma "emerge failed"; }

# NVIDIA: optional and never fatal. The driver is not in the Gentoo binary host (licence), so its kernel module is built here against the installed kernel (minutes, not hours);
# a failure or no internet leaves the machine on the free nouveau driver, which is only blacklisted after a successful install.
nvidia_present() {
  local d v c; for d in "${MIDRA_PCI_ROOT:-/sys/bus/pci/devices}"/*; do
    v=$(cat "$d/vendor" 2>/dev/null) c=$(cat "$d/class" 2>/dev/null); [ "$v" = 0x10de ] && [[ "$c" == 0x03* ]] && return 0
  done; return 1
}
step_nvidia() {
  nvidia_present || { say nvidia "no NVIDIA graphics card, skipped"; return 0; }
  case "$(systemd-detect-virt 2>/dev/null)" in none|"") ;; *) [ -n "${MIDRA_FORCE_NVIDIA:-}" ] || { say nvidia "virtual machine, skipped"; return 0; };; esac
  [ -n "${MIDRA_DRY:-}" ] && { say nvidia "dry run: x11-drivers/nvidia-drivers would be built"; return 0; }
  curl -fsI --max-time 15 https://distfiles.gentoo.org/ >/dev/null 2>&1 || { say nvidia "offline: skipped, install x11-drivers/nvidia-drivers later; nouveau stays in use"; return 0; }
  install -d "$P/package.license"; echo 'x11-drivers/nvidia-drivers NVIDIA-r2' > "$P/package.license/nvidia"
  if emerge_retry "${EM[@]}" x11-drivers/nvidia-drivers; then
    printf 'blacklist nouveau\noptions nouveau modeset=0\n' > /etc/modprobe.d/sunshine-nvidia.conf
    install -d /etc/dracut.conf.d; printf 'force_drivers+=" nvidia nvidia_modeset nvidia_uvm nvidia_drm "\n' > /etc/dracut.conf.d/sunshine-nvidia.conf
    dracut --force --regenerate-all >>"$LOG" 2>&1 || say nvidia "initramfs rebuild failed; remove /etc/modprobe.d/sunshine-nvidia.conf to go back to nouveau"
    say nvidia "NVIDIA driver installed, nouveau blacklisted"
  else say nvidia "the NVIDIA driver did not build; nouveau stays in use (details in $LOG)"; fi
  return 0
}

step_sddm() {
  [ -n "${MIDRA_DRY:-}" ] && return 0
  systemctl enable sddm.service >>"$LOG" 2>&1 || die sddm "enabling sddm failed"
  install -d /etc/sddm.conf.d
  # the Sunshine theme only when the live ISO shipped it (sunshine-midra-install copies it); else the Plasma default stays
  if [ -d /usr/share/sddm/themes/sunrise ]; then printf '[Theme]\nCurrent=sunrise\n' > /etc/sddm.conf.d/sunshine.conf; fi
}

step_user() {
  [ -n "${MIDRA_USER:-}" ] && [ -s "${MIDRA_HASHFILE:-/nonexistent}" ] || die user "no user or password hash was handed over"
  [[ $MIDRA_USER =~ ^[a-z_][a-z0-9_-]{0,31}$ ]] || die user "invalid user name"
  getent group wheel >/dev/null || groupadd wheel
  for g in video audio input users; do getent group $g >/dev/null || groupadd -r $g; done
  # the uid/gid Calamares gave the user: an existing /home (separate partition or subvolume) keeps matching ownership
  local ids=()
  [ -n "${MIDRA_UID:-}" ] && ids=(-u "$MIDRA_UID")
  if [ -n "${MIDRA_GID:-}" ]; then getent group "$MIDRA_GID" >/dev/null || groupadd -g "$MIDRA_GID" "$MIDRA_USER"; ids+=(-g "$MIDRA_GID"); fi
  id "$MIDRA_USER" >/dev/null 2>&1 || useradd -m -s /bin/bash "${ids[@]}" -G wheel,video,audio,input,users "$MIDRA_USER" || die user "useradd failed"
  usermod -p "$(head -1 "$MIDRA_HASHFILE")" "$MIDRA_USER" || die user "setting the password hash failed"
  install -d -m750 /etc/sudoers.d; echo '%wheel ALL=(ALL:ALL) ALL' > /etc/sudoers.d/10-wheel; chmod 440 /etc/sudoers.d/10-wheel
  passwd -l root >>"$LOG" 2>&1 || true
}

step_services() {
  [ -s /etc/machine-id ] || systemd-machine-id-setup >>"$LOG" 2>&1 || true
  [ -s /etc/hostname ] || echo midra > /etc/hostname
  install -d /etc/sunshine /var/lib/sunshine; echo midra > /var/lib/sunshine/flavor; echo Midra > /etc/sunshine/edition
  systemctl set-default graphical.target >>"$LOG" 2>&1 || ln -sf /usr/lib/systemd/system/graphical.target /etc/systemd/system/default.target
  # Gentoo's preset is "disable *": enable-only never switches off what the steps above enabled
  systemctl preset-all --preset-mode=enable-only >>"$LOG" 2>&1 || true
}

# The Sunshine tools for Portage (sunshine-tools-gentoo: update, update-check, doctor, snapshot, kernel, health, ...) and the pacman-style
# interpreter (sunshine-portage). Both are pinned: a release tag plus the SHA-256 of its tarball (as in pkgs/sunshine-tools-gentoo/PKGBUILD).
ST_URL=${MIDRA_ST_URL:-https://github.com/tak0dan/sunshine-tools-gentoo/archive/refs/tags/v0.1.1.tar.gz}
ST_SHA=${MIDRA_ST_SHA:-fe0bb51488070cef45ee9d181f0dcd4d9e627d52b24ca36f8ea302eedc89043c}
SP_VERSION=v0.3.1
SP_URL=${MIDRA_SP_URL:-https://github.com/tak0dan/sunshine-portage/archive/refs/tags/$SP_VERSION.tar.gz}
SP_SHA=${MIDRA_SP_SHA:-ddc349844572ff61b98aa7bd1a8d7bdca2f5bae9198b2b3212e9127592f801f2}

# fetch_pinned URL SHA256 DIR : download, refuse on a wrong hash, unpack into DIR (strip the top directory)
fetch_pinned() {
  local f; f=$(mktemp)
  curl -fsSL --retry 3 --max-time 120 -o "$f" "$1" && [ -z "$2" -o "$(sha256sum < "$f" | cut -d' ' -f1)" = "$2" ] && tar xzf "$f" --strip-components=1 -C "$3"
  local rc=$?; rm -f "$f"; return $rc
}

step_sunshine_tools() {
  [ -n "${MIDRA_DRY:-}" ] && return 0
  local d t UD=${MIDRA_UNITDIR:-/etc/systemd/user}
  d=$(mktemp -d)
  if fetch_pinned "$ST_URL" "$ST_SHA" "$d"; then
    make -C "$d" install PREFIX=/usr/lib/sunshine-tools-gentoo >>"$LOG" 2>&1 || die sunshine_tools "make install of the Sunshine tools failed"
    for t in /usr/lib/sunshine-tools-gentoo/bin/sunshine-*; do ln -sf "$t" "/usr/local/bin/${t##*/}"; done
    # the Sun update widget reads the state this writes; refreshed daily for every user
    install -d $UD/timers.target.wants
    printf '[Unit]\nDescription=Check for Midra updates\n[Service]\nType=oneshot\nExecStart=/usr/local/bin/sunshine-update-check --quiet\n' > $UD/sunshine-update-check.service
    printf '[Unit]\nDescription=Daily Midra update check\n[Timer]\nOnCalendar=daily\nRandomizedDelaySec=1h\nPersistent=true\n[Install]\nWantedBy=timers.target\n' > $UD/sunshine-update-check.timer
    ln -sf ../sunshine-update-check.timer $UD/timers.target.wants/sunshine-update-check.timer
    say sunshine_tools "Sunshine tools installed"
  else say sunshine_tools "WARNING: Sunshine tools not installed (download or checksum failed); the system works without them"; fi
  rm -rf "$d"
  d=${MIDRA_SP_SRC:-}
  local sp_tmp=
  # a wrong checksum is treated like a failed download: warning only, the system works without the interpreter
  if [ -z "$d" ]; then d=$(mktemp -d); sp_tmp=$d; fetch_pinned "$SP_URL" "$SP_SHA" "$d" 2>>"$LOG" || d=; fi
  if [ -n "$d" ] && [ -d "$d/sunshine_portage" ]; then
    install -d /usr/local/lib/sunshine-portage; cp -a "$d/sunshine_portage" "$d/bin" /usr/local/lib/sunshine-portage/
    ln -sf /usr/local/lib/sunshine-portage/bin/sunshine-portage /usr/local/bin/sunshine-portage
    ln -sf sunshine-portage /usr/local/bin/pacman
    say sunshine_tools "pacman-style interpreter installed ($SP_VERSION)"
  else say sunshine_tools "WARNING: pacman-style interpreter not installed (download or checksum failed): use emerge directly"; fi
  [ -n "$sp_tmp" ] && rm -rf "$sp_tmp"
  return 0
}

step_update_tools() {
  install -d /usr/local/sbin
  install -m755 /usr/local/lib/sunshine/midra-update.sh /usr/local/sbin/sunshine-midra-update 2>/dev/null || die update_tools "midra-update.sh is missing"
}

# the last step checks the result instead of trusting the earlier ones
step_verify() {
  [ -n "${MIDRA_DRY:-}" ] && return 0
  local bad=() f
  have_kernel || bad+=(kernel)
  ls /boot/initramfs-*.img >/dev/null 2>&1 || bad+=(initramfs)
  grep -q initrd /boot/grub/grub.cfg 2>/dev/null || bad+=(grub.cfg)
  [ -e /etc/systemd/system/multi-user.target.wants/NetworkManager.service ] || bad+=(NetworkManager-not-enabled)
  [ -e /etc/systemd/system/display-manager.service ] || bad+=(sddm-not-enabled)
  id "$MIDRA_USER" >/dev/null 2>&1 || bad+=(user)
  [ -e /usr/lib/locale/locale-archive ] || ls /usr/lib/locale/*/LC_CTYPE >/dev/null 2>&1 || bad+=(locale)
  [ -x /usr/bin/startplasma-wayland ] || [ -x /usr/bin/startplasma-x11 ] || bad+=(plasma)
  [ ${#bad[@]} -eq 0 ] || die verify "missing: ${bad[*]}"
}

run_step() {
  local s=$1
  [ -z "${MIDRA_DRY:-}" ] && [ -e "$STATE/stamps/$s" ] && { say "$s" "already done, skipping"; return 0; }
  [ -n "${MIDRA_DRY:-}" ] && case $s in locale|user|services|update_tools|sunshine_tools) say "$s" "dry run: skipped"; return 0;; esac
  CUR=$s; say "$s" "step $IDX of ${#STEPS[@]} start $(date +%T)"; write_progress
  "step_$s" || die "$s" "step returned an error"
  [ -n "${MIDRA_DRY:-}" ] || : > "$STATE/stamps/$s"   # a dry run never marks a step as done
  say "$s" "done $(date +%T)"
}

want=("$@"); { [ ${#want[@]} -eq 0 ] || [ "${want[0]}" = all ]; } && want=("${STEPS[@]}")
IDX=0
for s in "${want[@]}"; do IDX=$((IDX+1)); declare -F "step_$s" >/dev/null || die "$s" "unknown step"; run_step "$s"; done
