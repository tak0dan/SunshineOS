#!/usr/bin/env bash
# sunshine-autorotate against a fake accelerometer and a fake hyprctl: every orientation turns screen + touch + pen, the pen pad is left alone,
# a lock stops it, and GNOME/Plasma/COSMIC (which rotate natively) make it exit without touching anything.
cd "$(dirname "$0")/.."; A=$PWD/overlay/system/usr/local/bin/sunshine-autorotate; pass=0; fail=0
check() { local n=$1; shift; if "$@" >/dev/null 2>&1; then pass=$((pass+1)); else fail=$((fail+1)); echo "FAIL: $n"; fi; }
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT; mkdir -p "$T/bin" "$T/state"
cat > "$T/bin/monitor-sensor" <<'SH'
#!/bin/sh
echo "=== Has accelerometer (orientation: normal, tilt: tilted-down)"
for o in left-up right-up bottom-up normal; do echo "    Accelerometer orientation changed: $o"; sleep 1; done
SH
cat > "$T/bin/hyprctl" <<SH
#!/bin/sh
case "\$1" in
  keyword) if [ -e $T/classic ]; then echo "\$*" >> $T/kcalls; echo ok; else echo "unknown request"; fi;;
  monitors) echo "[{\"name\":\"eDP-1\",\"width\":1920,\"height\":1080,\"refreshRate\":60.001,\"scale\":1,\"x\":0,\"y\":0,\"transform\":\$(cat $T/tf 2>/dev/null || echo 0),\"availableModes\":[\"1920x1080@60.00Hz\"]}]";;
  devices) echo '{"touch":[{"name":"finger"}],"tablets":[{"name":"pen"},{"name":"pen-pad"}]}';;
  eval) echo "\$2" >> $T/calls; case "\$2" in *hl.monitor*) echo "\$2" | grep -o "transform=[0-9]" | cut -d= -f2 > $T/tf;; esac; echo ok;;
esac
SH
chmod +x "$T/bin/"*
mkdir -p "$T/config/autorotate"; touch "$T/config/autorotate/enabled"     # the opt-in the installers create
env_() { XDG_CONFIG_HOME=$T/config XDG_STATE_HOME=$T/state XDG_CURRENT_DESKTOP=${DESK:-Hyprland} HYPRLAND_INSTANCE_SIGNATURE=x SUNSHINE_AUTOROTATE_ALWAYS=1 AUTOROTATE_ALWAYS=1 AUTOROTATE_USE_PROXY=${USE_PROXY-1} AUTOROTATE_IIO_GLOB=$T/iio/dev* PATH=$T/bin:$PATH timeout ${TMO:-8} python3 "$A" "$@"; }
env_ run
seq=$(grep -o 'hl.monitor.*transform=[0-9]' "$T/calls" | grep -o '[0-9]$' | tr -d '\n')
check "screen follows the sensor (left, right, flipped, normal)" [ "$seq" = 1320 ]
check "touch and pen are rotated with it" [ "$(grep -c "hl.device" "$T/calls")" = 8 ]
check "rotating from a rotated state never asks for a bogus mode (1080x1920)" bash -c "! grep -q 1080x1920 $T/calls && grep -c 'mode=\"1920x1080@60.001\"' $T/calls | grep -qv ^0"
check "the pen pad is left alone" bash -c "! grep -q pad $T/calls"
rm "$T/calls"; mkdir -p "$T/state/sunshine"; touch "$T/state/autorotate/off"; env_ run
check "locked: nothing rotates" bash -c "[ ! -e $T/calls ]"
# direct accelerometer reading (no iio-sensor-proxy): a fake sysfs sensor is turned through all four orientations, with a tilt that
# stays short of the hysteresis in between (must not rotate) and a face-up phase (must be ignored)
mkdir -p "$T/iio/dev0"; for a in x y z; do echo 0 > "$T/iio/dev0/in_accel_${a}_raw"; done; echo 1 > "$T/iio/dev0/in_accel_scale"
pose() { printf '%s' "$1" > "$T/iio/dev0/in_accel_x_raw"; printf '%s' "$2" > "$T/iio/dev0/in_accel_y_raw"; printf '%s' "$3" > "$T/iio/dev0/in_accel_z_raw"; }
pose 0 -9 -2; rm -f "$T/calls" "$T/tf" "$T/state/autorotate/off"
( sleep 0.7; pose 9 -1 -2; sleep 0.7; pose 7 -6 -2; sleep 0.7; pose 0 0 -10; sleep 0.7; pose -9 1 -2; sleep 0.7; pose 0 9 -2; sleep 0.7; pose 0 -9 -2; sleep 0.7 ) &
USE_PROXY= TMO=5 env_ run; wait
seq=$(grep -o 'hl.monitor.*transform=[0-9]' "$T/calls" | grep -o '[0-9]$' | tr -d '\n')
check "direct sensor: left, (small tilt ignored, face-up ignored), right, flipped, normal" [ "$seq" = 1320 ]
# rotation switched off, the device turned meanwhile, switched back on: it must catch up at once (not wait for the next sensor event)
cat > "$T/bin/monitor-sensor" <<'SH'
#!/bin/sh
echo "    Accelerometer orientation changed: left-up"; sleep 2.5
echo "    Accelerometer orientation changed: right-up"; sleep 4
SH
rm -f "$T/calls" "$T/state/autorotate/off"
( sleep 1.2; touch "$T/state/autorotate/off"; sleep 2.5; rm -f "$T/state/autorotate/off" ) &
env_ run; wait
last=$(grep -o 'hl.monitor.*transform=[0-9]' "$T/calls" | grep -o '[0-9]$' | tail -1)
check "off while turned, back on: catches up to the current orientation" [ "$last" = 3 ]
# a Hyprland that still takes `hyprctl keyword` (no Lua config) is driven with keywords, not eval
rm -f "$T/calls" "$T/state/autorotate/off"; touch "$T/classic"; env_ run
check "classic hyprland: monitor keyword used" grep -q 'monitor eDP-1,1920x1080@60.001,0x0,1,transform,3' "$T/kcalls"
check "classic hyprland: touch rotated by device keyword" grep -q 'device\[finger\]:transform 3' "$T/kcalls"
check "classic hyprland: no Lua eval" bash -c "[ ! -e $T/calls ]"
rm -f "$T/classic" "$T/kcalls"
DESK=GNOME env_ run; check "GNOME: exits quietly" [ $? = 0 ]
check "no calls under GNOME" bash -c "[ ! -e $T/calls ]"
# opt-in: without the marker the daemon does nothing at all; enable / disable create and remove it; is-yoga reads the DMI vendor and family
rm -f "$T/calls" "$T/config/autorotate/enabled"; env_ run; check "not opted in: the daemon exits and touches nothing" bash -c "[ ! -e $T/calls ]"
env_ enable >/dev/null; check "enable creates the marker" [ -e "$T/config/autorotate/enabled" ]
env_ disable >/dev/null; check "disable removes it" [ ! -e "$T/config/autorotate/enabled" ]
dmi() { mkdir -p "$T/dmi"; printf '%s' "$1" > "$T/dmi/sys_vendor"; printf '%s' "$2" > "$T/dmi/product_family"; printf '%s' "$3" > "$T/dmi/product_name"; }
yoga() { AUTOROTATE_DMI_DIR=$T/dmi env_ is-yoga; }
dmi LENOVO "Yoga 9 15IMH5" 82DE;            check "Lenovo Yoga 9 is a Yoga" yoga
dmi LENOVO "ThinkPad X1 Yoga Gen 6" 20XY;   check "ThinkPad X1 Yoga is a Yoga" yoga
dmi LENOVO "ThinkPad T14" 20XK;             check "ThinkPad T14 is not" bash -c "! AUTOROTATE_DMI_DIR=$T/dmi XDG_CONFIG_HOME=$T/config XDG_STATE_HOME=$T/state python3 $A is-yoga"
dmi "HP" "Yoga-like" x;                     check "another vendor is not" bash -c "! AUTOROTATE_DMI_DIR=$T/dmi XDG_CONFIG_HOME=$T/config XDG_STATE_HOME=$T/state python3 $A is-yoga"
touch "$T/config/autorotate/enabled"
echo "passed $pass, failed $fail"; [ $fail = 0 ]
