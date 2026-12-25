# Prefer the edition PNG. Sol has no PNG; its text logo is the default fallback.
# Repair only the broken stock PNG link from /etc/skel; preserve user-selected logos.
set -gx FASTFETCH_LOGO_ALIAS_DIR /usr/share/sunshine/fastfetch/logos
if status is-interactive; and begin; test -s /var/lib/sunshine/flavor; or test -d /run/archiso; end; and test -n "$HOME"; and test -w "$HOME"
    set -l current "$HOME/.config/fastfetch/logo/current"
    set -l logo /etc/sunshine/edition-logo.png
    if not test -r "$logo"
        set logo /usr/share/sunshine/logos/fastfetch/sol.txt
    end
    if test -r "$logo"; and not test -e "$current"; and not test -L "$current"
        mkdir -p "$HOME/.config/fastfetch/logo" 2>/dev/null; and ln -s "$logo" "$current" 2>/dev/null
    else if test -r /usr/share/sunshine/logos/fastfetch/sol.txt; and test -L "$current"; and not test -e "$current"; and test (readlink "$current") = /etc/sunshine/edition-logo.png
        ln -sfn /usr/share/sunshine/logos/fastfetch/sol.txt "$current" 2>/dev/null
    end
end
