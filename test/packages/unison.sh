# real run of sunshine-unison in an installed Sunshine userland (root in a container); LUA=0|1 picks the Hyprland config style
export LANG=en_US.UTF-8
cat > /tmp/u.sh <<'U'
fail=0; ok(){ echo "  ok   $*"; }; bad(){ echo "  FAIL $*"; fail=1; }
export XDG_RUNTIME_DIR=/tmp/rt-u; mkdir -p -m700 $XDG_RUNTIME_DIR; cd ~
mkdir -p .config/hypr .config/gtk-3.0
if [ "$LUA" = 1 ]; then printf -- '-- user file\nhl.config({ general = { gaps_in = 3 } })\n' > .config/hypr/hyprland.lua
else printf '# user file\ngeneral {\n  gaps_in = 3\n}\n' > .config/hypr/hyprland.conf; fi
printf '[Settings]\n# keep me\ngtk-theme-name=Adwaita\n' > .config/gtk-3.0/settings.ini
kwriteconfig6 --file kdeglobals --group Icons --key Theme breeze
xfconf-query -c xsettings -p /Net/IconThemeName --create -t string -s Adwaita
xfconf-query -c thunar -p /misc-single-click --create -t bool -s false
snap(){ { cat .config/gtk-3.0/settings.ini; kreadconfig6 --file kdeglobals --group Icons --key Theme; kreadconfig6 --file kdeglobals --group General --key AccentColor; xfconf-query -c xsettings -lv | sort; xfconf-query -c thunar -lv | sort; } 2>&1; }
snap > /tmp/before
sunshine-unison programs
S=Desktops; sunshine-unison member add $S thunar >/dev/null; sunshine-unison member add $S gtk >/dev/null
while IFS='=' read -r k v; do sunshine-unison set $S "$k" "$v" >/dev/null || bad "set $k"; done <<'KV'
appearance.color_scheme=dark
appearance.accent_color=#3366cc
appearance.icon_theme=Papirus
appearance.cursor_size=32
appearance.font=Noto Sans
appearance.font_size=11
windows.gaps=8
windows.corner_radius=9
windows.border_width=2
windows.inactive_opacity=0.9
windows.blur=on
windows.shadows=off
windows.workspaces=5
motion.animations=on
input.keyboard_layouts=us,es
input.repeat_rate=30
input.natural_scroll=on
files.single_click=on
files.show_hidden=on
KV
echo "--- plan"; sunshine-unison plan
echo "--- apply"; sunshine-unison apply -y && ok "apply" || bad "apply rc=$?"
echo "--- after"; snap | head -30; tail -n +1 .config/hypr/*
for f in .config/hypr/hyprland.conf .config/hypr/hyprland.lua; do [ -f $f ] || continue
  Hyprland --verify-config -c $PWD/$f > /tmp/v.log 2>&1; rc=$?; tail -6 /tmp/v.log
  [ $rc = 0 ] && ok "Hyprland accepts $f" || bad "Hyprland rejects $f (rc=$rc)"; done
sunshine-unison plan | tee /tmp/p2; grep -q 'Nothing to change' /tmp/p2 && ok idempotent || bad "second plan has changes"
sunshine-unison undo && ok undo || bad undo
snap > /tmp/post; diff /tmp/before /tmp/post && ok "undo restored every native value" || bad "undo left differences"
ls .config/hypr
sunshine-unison stack add Imp xfce thunar >/dev/null; sunshine-unison import Imp xfce; 
sunshine-unison design '#f5a97f' --stack Imp --write-palette /tmp/pal --report >/dev/null && ok design || bad design
QT_QPA_PLATFORM=offscreen timeout 8 sunshine-unison gui 2>&1 | tail -5; [ ${PIPESTATUS[0]} = 124 ] && ok "gui runs 8 s offscreen" || bad "gui exited early"
exit $fail
U
chmod 644 /tmp/u.sh; rc=0
for lua in ${LUAS:-1 0}; do echo "=========== hyprland config: lua=$lua"; userdel -r u >/dev/null 2>&1; useradd -m u
  runuser -u u -- env HOME=/home/u LANG=$LANG LUA=$lua dbus-run-session -- bash /tmp/u.sh || rc=1; done
exit $rc
