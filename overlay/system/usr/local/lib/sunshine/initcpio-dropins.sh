# shellcheck shell=bash
# Makes the real /etc/mkinitcpio.conf read Sunshine's drop-ins (research/390 item 1).
# The presets pass -c /etc/mkinitcpio.conf and an explicit -c ignores /etc/mkinitcpio.conf.d, so sunshine-nvidia.conf (early NVIDIA modules)
# and zz-sunshine-bootguard.conf (the emergency hook) were dead on every pacman-driven rebuild. The block below sources them from the
# main file; arrays are de-duplicated, so a mkinitcpio that reads the directory itself changes nothing.
#   sunshine_dropins_wire ROOT     put the block at the END of ROOT/etc/mkinitcpio.conf (it must come after the last HOOKS=/MODULES= line)
#   sunshine_dropins_wired ROOT    succeeds when the block is there
#   sunshine_dropins_present ROOT  succeeds when a Sunshine drop-in file exists
SUNSHINE_DROPIN_BEGIN='# >>> sunshine drop-ins'
SUNSHINE_DROPIN_END='# <<< sunshine drop-ins'
sunshine_dropins_block() {
  cat <<'BLOCK'
# >>> sunshine drop-ins (the presets pass -c, which skips /etc/mkinitcpio.conf.d: Sunshine's own files are read here; do not edit)
for _sun_f in /etc/mkinitcpio.conf.d/sunshine-*.conf /etc/mkinitcpio.conf.d/zz-sunshine-*.conf; do
  if [ -r "$_sun_f" ]; then . "$_sun_f"; fi
done
_sun_u=(); for _sun_x in "${MODULES[@]}"; do [[ " ${_sun_u[*]} " == *" $_sun_x "* ]] || _sun_u+=("$_sun_x"); done; MODULES=("${_sun_u[@]}")
_sun_u=(); for _sun_x in "${HOOKS[@]}"; do [[ " ${_sun_u[*]} " == *" $_sun_x "* ]] || _sun_u+=("$_sun_x"); done; HOOKS=("${_sun_u[@]}")
unset _sun_f _sun_x _sun_u
# <<< sunshine drop-ins
BLOCK
}
sunshine_dropins_wired() { grep -qF "$SUNSHINE_DROPIN_BEGIN" "${1:-}/etc/mkinitcpio.conf" 2>/dev/null; }
sunshine_dropins_present() {
  local f
  for f in "${1:-}"/etc/mkinitcpio.conf.d/sunshine-*.conf "${1:-}"/etc/mkinitcpio.conf.d/zz-sunshine-*.conf; do [ -e "$f" ] && return 0; done
  return 1
}
sunshine_dropins_wire() {
  local conf=${1:-}/etc/mkinitcpio.conf tmp
  [ -f "$conf" ] || return 1
  tmp=$(mktemp "$conf.XXXXXX") || return 1
  { sed "/^$SUNSHINE_DROPIN_BEGIN/,/^$SUNSHINE_DROPIN_END/d" "$conf"; sunshine_dropins_block; } > "$tmp" &&
    chmod --reference="$conf" "$tmp" && mv -f "$tmp" "$conf" || { rm -f "$tmp"; return 1; }
}
