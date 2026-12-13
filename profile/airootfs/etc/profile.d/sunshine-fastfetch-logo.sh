# fastfetch reads the edition PNG from ~/.config/fastfetch/logo/current; existing user choices are never replaced
case $- in *i*)
  if [ -n "${HOME:-}" ] && [ -w "$HOME" ] && [ ! -e "$HOME/.config/fastfetch/logo/current" ] && [ ! -L "$HOME/.config/fastfetch/logo/current" ]; then
    mkdir -p "$HOME/.config/fastfetch/logo" 2>/dev/null && ln -s /etc/sunshine/edition-logo.png "$HOME/.config/fastfetch/logo/current" 2>/dev/null
  fi ;;
esac
