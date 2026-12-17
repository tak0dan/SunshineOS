# shellcheck shell=bash
# The one list of the files Sunshine writes for the NVIDIA driver and their contents: sunshine-drivers writes them with nv_write,
# nv_reconcile removes them when no NVIDIA kernel module is left. sunshine-hwdetect (data/profiles.toml) writes the same contents.
R=${SUNSHINE_ROOT:-}   # tests only
NV_FILES=(/etc/modprobe.d/sunshine-nvidia.conf /etc/modprobe.d/sunshine-nouveau.conf /etc/modprobe.d/sunshine-nvidia-pm.conf
          /etc/mkinitcpio.conf.d/sunshine-nvidia.conf)

nv_content() {
  case "$1" in
    /etc/modprobe.d/sunshine-nvidia.conf) printf 'options nvidia_drm modeset=1 fbdev=1\noptions nvidia NVreg_PreserveVideoMemoryAllocations=1\n' ;;
    /etc/modprobe.d/sunshine-nouveau.conf) printf 'blacklist nouveau\n' ;;
    /etc/modprobe.d/sunshine-nvidia-pm.conf) printf 'options nvidia NVreg_DynamicPowerManagement=0x02\n' ;;
    /etc/mkinitcpio.conf.d/sunshine-nvidia.conf) printf 'MODULES+=(nvidia nvidia_modeset nvidia_uvm nvidia_drm)\n' ;;
  esac
}
# shellcheck source=/dev/null
. "$(dirname "${BASH_SOURCE[0]}")/initcpio-dropins.sh" 2>/dev/null || true
# the presets pass -c /etc/mkinitcpio.conf, which skips the drop-in directory: the main file has to read the drop-in (research/390)
nv_write() {
  mkdir -p "$R${1%/*}" && nv_content "$1" >"$R$1" || return 1
  case "$1" in /etc/mkinitcpio.conf.d/*) declare -F sunshine_dropins_wire >/dev/null && sunshine_dropins_wire "$R" ;; esac
  return 0
}

# package names on stdin; succeeds when one of them ships an NVIDIA kernel module (utilities and firmware do not)
nv_has_module_package() {
  grep -vx 'linux-firmware-nvidia' |
    grep -qE '^(linux(-[a-z0-9_]+)*-)?nvidia(-(open|beta|vulkan|[0-9]+xx|lts|zen|hardened|rt|dkms|git|tkg))*$'
}

# 0: a driver is present (names the kernels that lack the module), 1: none, 2: cannot tell
nv_present() {
  local pkgs base version built=0 lacking=()
  pkgs=$(pacman -Qq) && [ -n "$pkgs" ] || return 2
  for base in "$R"/usr/lib/modules/*/pkgbase; do
    [ -f "$base" ] || continue
    version=${base%/pkgbase}; version=${version##*/}
    if modinfo -k "$version" nvidia >/dev/null 2>&1; then built=1; else lacking+=("$version"); fi
  done
  [ $built = 1 ] || nv_has_module_package <<<"$pkgs" || return 1
  [ ${#lacking[@]} -eq 0 ] || echo "sunshine: NVIDIA settings kept; no NVIDIA module for kernel: ${lacking[*]}"
}

# Removes our files when there is no driver; an edited one is renamed, so its text survives but no longer applies.
# NV_CHANGED counts the files taken out of use; a rebuild of the initramfs is then marked as pending. Fails when one could not be handled.
nv_reconcile() {
  local file found=() saved n rc=0
  NV_CHANGED=0
  [ -d "$R/run/archiso" ] && return 0
  for file in "${NV_FILES[@]}"; do [ -e "$R$file" ] && found+=("$file"); done
  [ ${#found[@]} -gt 0 ] || return 0
  nv_present
  case $? in
    0) return 0 ;;
    2) echo "sunshine: cannot list the installed packages; NVIDIA settings left in place" >&2; return 1 ;;
  esac
  for file in "${found[@]}"; do
    if nv_content "$file" | cmp -s - "$R$file"; then
      rm -f "$R$file" && echo "sunshine: removed $file (no NVIDIA driver)" || { echo "sunshine: could not remove $file" >&2; rc=1; continue; }
    else
      saved=$file.sunshine-saved; n=0
      while [ -e "$R$saved" ]; do n=$((n+1)); saved=$file.sunshine-saved.$n; done
      mv "$R$file" "$R$saved" && echo "sunshine: you had changed $file; kept as $saved" || { echo "sunshine: could not rename $file" >&2; rc=1; continue; }
    fi
    NV_CHANGED=$((NV_CHANGED+1))
    nv_mark_rebuild
  done
  return $rc
}

# A rebuild that is still owed survives a failure or an interruption: the marker goes only when a rebuild succeeds.
NV_PENDING=$R/var/lib/sunshine/nvidia-rebuild-pending
nv_mark_rebuild() { mkdir -p "${NV_PENDING%/*}" && : >"$NV_PENDING"; }
nv_rebuild_pending() { [ -e "$NV_PENDING" ]; }

# rebuilds every initramfs; on failure says how to repair
nv_rebuild() {
  nv_mark_rebuild
  if command -v mkinitcpio >/dev/null; then mkinitcpio -P && { rm -f "$NV_PENDING"; return 0; }
  elif command -v dracut-rebuild >/dev/null; then dracut-rebuild && { rm -f "$NV_PENDING"; return 0; }
  fi
  echo "sunshine: could not rebuild every initramfs image (run: sudo sunshine-boot-rebuild)" >&2
  return 1
}
