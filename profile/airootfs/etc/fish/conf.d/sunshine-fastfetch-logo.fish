# fastfetch reads its logo from ~/.config/fastfetch/logo/current; accounts older than the link get it here (never replaced if present)
if status is-interactive; and test -n "$HOME"; and test -w "$HOME"; and not test -e "$HOME/.config/fastfetch/logo/current"; and not test -L "$HOME/.config/fastfetch/logo/current"
    mkdir -p "$HOME/.config/fastfetch/logo" 2>/dev/null; and ln -s /etc/sunshine/edition-logo.txt "$HOME/.config/fastfetch/logo/current" 2>/dev/null
end
