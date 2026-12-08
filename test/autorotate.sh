#!/usr/bin/env bash
# sunshine-autorotate against a fake accelerometer and a fake hyprctl: every orientation turns screen + touch + pen, the pen pad is left alone,
# a lock stops it, and GNOME/Plasma/COSMIC (which rotate natively) make it exit without touching anything.
cd "$(dirname "$0")/.."; A=$PWD/overlay/system/usr/local/bin/sunshine-autorotate; pass=0; fail=0
check() { local n=$1; shift; if "$@" >/dev/null 2>&1; then pass=$((pass+1)); else fail=$((fail+1)); echo "FAIL: $n"; fi; }
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT; mkdir -p "$T/bin" "$T/state"
cat > "$T/bin/monitor-sensor" <<'SH'
#!/bin/sh
echo "=== Has accelerometer (orientation: normal, tilt: tilted-down)"
for o in left-up right-up bottom-up normal; do echo "    Accelerometer orientation changed: $o"; sleep 0.2; done
SH
cat > "$T/bin/hyprctl" <<SH
#!/bin/sh
case "\$1" in
  keyword) if [ -e $T/classic ]; then echo "\$*" >> $T/kcalls; echo ok; else echo "unknown request"; fi;;
  monitors) echo '[{"name":"eDP-1","width":1920,"height":1080,"refreshRate":60.001,"scale":1,"x":0,"y":0,"transform":0}]';;
  devices) echo '{"touch":[{"name":"finger"}],"tablets":[{"name":"pen"},{"name":"pen-pad"}]}';;
  eval) echo "\$2" >> $T/calls; echo ok;;
esac
SH
chmod +x "$T/bin/"*
env_() { XDG_STATE_HOME=$T/state XDG_CURRENT_DESKTOP=${DESK:-Hyprland} HYPRLAND_INSTANCE_SIGNATURE=x SUNSHINE_AUTOROTATE_ALWAYS=1 PATH=$T/bin:$PATH python3 "$A" "$@"; }
env_ run
seq=$(grep -o 'hl.monitor.*transform=[0-9]' "$T/calls" | grep -o '[0-9]$' | tr -d '\n')
check "screen follows the sensor (normal, left, right, flipped, normal)" [ "$seq" = 01320 ]
check "touch and pen are rotated with it" [ "$(grep -c 'hl.device' "$T/calls")" = 10 ]
check "the pen pad is left alone" bash -c "! grep -q pad $T/calls"
rm "$T/calls"; mkdir -p "$T/state/sunshine"; touch "$T/state/sunshine/autorotate-lock"; env_ run
check "locked: nothing rotates" bash -c "[ ! -e $T/calls ]"
# a Hyprland that still takes `hyprctl keyword` (no Lua config) is driven with keywords, not eval
rm -f "$T/calls" "$T/state/sunshine/autorotate-lock"; touch "$T/classic"; env_ run
check "classic hyprland: monitor keyword used" grep -q 'monitor eDP-1,1920x1080@60.001,0x0,1,transform,3' "$T/kcalls"
check "classic hyprland: touch rotated by device keyword" grep -q 'device\[finger\]:transform 3' "$T/kcalls"
check "classic hyprland: no Lua eval" bash -c "[ ! -e $T/calls ]"
rm -f "$T/classic" "$T/kcalls"
DESK=GNOME env_ run; check "GNOME: exits quietly" [ $? = 0 ]
check "no calls under GNOME" bash -c "[ ! -e $T/calls ]"
echo "passed $pass, failed $fail"; [ $fail = 0 ]
