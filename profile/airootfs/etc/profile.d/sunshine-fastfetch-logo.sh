# fastfetch reads its logo from ~/.config/fastfetch/logo/current; accounts older than the link get it here (never replaced if present)
case $- in *i*)
  if [ -n "${HOME:-}" ] && [ -w "$HOME" ] && [ ! -e "$HOME/.config/fastfetch/logo/current" ] && [ ! -L "$HOME/.config/fastfetch/logo/current" ]; then
    mkdir -p "$HOME/.config/fastfetch/logo" 2>/dev/null && ln -s /etc/sunshine/edition-logo.txt "$HOME/.config/fastfetch/logo/current" 2>/dev/null
  fi ;;
esac
