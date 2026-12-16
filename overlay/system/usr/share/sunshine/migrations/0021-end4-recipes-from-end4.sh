#!/usr/bin/env bash
# The list of preinstalled packages sent the illogical-impulse ones to copies of the recipes in the SunshineOS repository. They are
# end-4's project: the entries now point at end-4's repository. Only the exact shipped lines are changed.
f=${SUNSHINE_ROOT:-}/usr/share/sunshine/preinstalled.toml
[ -f "$f" ] && grep -q '^subdir = "pkgs/illogical-impulse-' "$f" || exit 0
sed -i '/^name = "illogical-impulse-/,/^$/ {
  s|^subdir = "pkgs/|subdir = "sdata/dist-arch/|
}
/^name = "illogical-impulse-/,/^$/ s|^git = "https://github.com/tak0dan/SunshineOS.git"$|git = "https://github.com/end-4/dots-hyprland.git"|' "$f" || exit 1
echo "illogical-impulse packages now come from end-4's repository"
