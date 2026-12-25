# Prefer the edition PNG. Sol has no PNG; its text logo is the default fallback.
# Repair only the broken stock PNG link from /etc/skel; preserve user-selected logos.
export FASTFETCH_LOGO_ALIAS_DIR=/usr/share/sunshine/fastfetch/logos
case $- in *i*)
  if { [ -s /var/lib/sunshine/flavor ] || [ -d /run/archiso ]; } && [ -n "${HOME:-}" ] && [ -w "$HOME" ]; then
    current=$HOME/.config/fastfetch/logo/current
    logo=/etc/sunshine/edition-logo.png
    [ -r "$logo" ] || logo=/usr/share/sunshine/logos/fastfetch/sol.txt
    if [ -r "$logo" ] && [ ! -e "$current" ] && [ ! -L "$current" ]; then
      mkdir -p "${current%/*}" 2>/dev/null && ln -s "$logo" "$current" 2>/dev/null
    elif [ -r /usr/share/sunshine/logos/fastfetch/sol.txt ] && [ -L "$current" ] && [ ! -e "$current" ] && [ "$(readlink "$current")" = /etc/sunshine/edition-logo.png ]; then
      ln -sfn /usr/share/sunshine/logos/fastfetch/sol.txt "$current" 2>/dev/null
    fi
  fi ;;
esac
