#!/usr/bin/env bash
# Fast boot check of an ISO (about 2 minutes, no installation, throwaway VM). Run it on a FAST=1 build before spending an hour on
# the release build.   Usage: test/smoke.sh [iso]     (default: newest of out/fast/*.iso, out/*.iso)
#
# The VM has NO network on purpose: an ISO must boot to a login prompt on an offline machine. Checks:
#   - reaches the login prompt (a boot that waits for a time server for ever fails here)
#   - no failed systemd units (a broken dbus-broker/polkit/networkd shows up here)
#   - installed binaries are runnable by non-root services (host umask / ACL leaking into the image)
#   - dbus, NetworkManager and the display manager are active
# The kernel is started directly from the ISO, so GRUB is not exercised (see test/headless.sh for that).
set -uo pipefail
cd "$(dirname "$0")/.."
iso=${1:-$(ls -t out/fast/*.iso out/*.iso 2>/dev/null | head -1)}
[ -f "$iso" ] || { echo "no ISO found (FAST=1 ./build.sh first)"; exit 2; }
STARMAP_MIN_VERSION=$(bash -c 'source pkgs/sunshine-starmap/PKGBUILD; printf "%s-%s" "$pkgver" "$pkgrel"')
export STARMAP_MIN_VERSION
for t in qemu-system-x86_64 bsdtar blkid python3; do command -v $t >/dev/null || { echo "missing tool: $t"; exit 2; }; done
T=test/tmp/smoke; rm -rf "$T"; mkdir -p "$T"
label=$(blkid -o value -s LABEL "$iso")
bsdtar -xf "$iso" -C "$T" arch/boot/x86_64/vmlinuz-linux arch/boot/x86_64/initramfs-linux.img || { echo "cannot read kernel from $iso"; exit 2; }
accel=(); [ -w /dev/kvm ] && accel=(-enable-kvm -cpu host) || accel=(-cpu max)
network=(-nic none); [ "${SMOKE_NETWORK:-0}" = 1 ] && network=(-nic user,model=virtio-net-pci)
qemu-system-x86_64 "${accel[@]}" -smp 4 -m "${SMOKE_MEM:-4096}" -machine q35 -name sunshine-smoke \
  -cdrom "$iso" -kernel "$T/arch/boot/x86_64/vmlinuz-linux" -initrd "$T/arch/boot/x86_64/initramfs-linux.img" \
  -append "archisobasedir=arch archisolabel=$label console=tty0 console=ttyS0 cow_spacesize=${SMOKE_COWSIZE:-4G}" \
  -vga virtio -display none "${network[@]}" -monitor "unix:$T/mon.sock,server,nowait" -serial "unix:$T/ser.sock,server,nowait" \
  -daemonize -pidfile "$T/qemu.pid" >"$T/qemu.out" 2>&1 || { cat "$T/qemu.out"; exit 2; }
trap 'kill $(cat "$T/qemu.pid" 2>/dev/null) 2>/dev/null' EXIT
echo "booting $(basename "$iso") ($label), network=${SMOKE_NETWORK:-0} ..."
SMOKE_BOOT_TIMEOUT=${SMOKE_BOOT_TIMEOUT:-240} SMOKE_IGNORE=${SMOKE_IGNORE:-} python3 -u -I - "$T/ser.sock" <<'PY'
import os,re,socket,sys,time
sock,boot_to,ignore=sys.argv[1],int(os.environ["SMOKE_BOOT_TIMEOUT"]),os.environ.get("SMOKE_IGNORE","")
for _ in range(50):
    try:
        s=socket.socket(socket.AF_UNIX); s.connect(sock); break
    except OSError: time.sleep(0.2)
else: print("FAIL  cannot reach the VM serial console"); sys.exit(1)
s.settimeout(1); ansi=re.compile(r"\x1b\[[0-9;?]*[a-zA-Z]|\x1b[()][B0]")
def read_until(pat,timeout):
    end=time.time()+timeout; buf=""
    while time.time()<end:
        try: d=s.recv(65536)
        except socket.timeout: d=b""
        buf+=ansi.sub("",d.decode(errors="replace"))
        if re.search(pat,buf): return buf
    return None
t0=time.time(); res=[]
def check(name,ok,detail=""):
    res.append(ok); print(("PASS  " if ok else "FAIL  ")+name+(("  -> "+detail) if detail and not ok else ""))
out=read_until(r"login: ",boot_to)
check("boots to a login prompt without network (%ds)"%(time.time()-t0) if out else "boots to a login prompt without network (not reached in %ds)"%boot_to,out is not None,
      "still waiting for something at boot; look at the VM screen / journal (a time-sync wait is the usual cause)")
if out is None: sys.exit(1)
s.sendall(b"root\n"); o=read_until(r"Password|# ",8)
if o and "Password" in o: s.sendall(b"\n"); read_until(r"# ",8)
# plain shell without line editing, so the captured output has no terminal escape codes
s.sendall(b"exec env -i TERM=dumb HOME=/root PATH=/usr/bin:/bin bash --norc --noprofile\n"); time.sleep(2)
s.sendall(b"stty -echo; PS1=; PS2=\n"); time.sleep(1)
try: s.recv(65536)
except socket.timeout: pass
n=[0]
def run(cmd,timeout=40):
    """Output of cmd, or None if it did not finish in time (a timeout must never look like 'nothing wrong')."""
    s.settimeout(0.3)
    try:
        while s.recv(65536): pass          # drop anything left over from the previous command
    except socket.timeout: pass
    s.settimeout(1)
    n[0]+=1; tag="@@E%d@@"%n[0]
    s.sendall(("%s; echo %s\n"%(cmd,tag)).encode())
    o=read_until(r"(^|\n)"+re.escape(tag)+r"\r?\n",timeout)
    if o is None: return None
    return o.split(tag)[0].replace("\r","").strip()
run("true")
# did the boot finish? (a start job that never ends, e.g. a wait for a time server, keeps the state at 'starting')
t1=time.time(); state=""
while time.time()-t1<float(os.environ.get("SMOKE_SETTLE","90")):
    state=run("systemctl is-system-running")
    if state in ("running","degraded"): break
    time.sleep(3)
jobs=run("systemctl list-jobs --no-legend | head -4 | tr -s ' ' | tr '\\n' ';'") if state not in ("running","degraded") else ""
check("boot settles without network (system state: %s)"%(state or "unknown"),state in ("running","degraded"),"unfinished jobs: "+jobs)
failed_out=run("systemctl --failed --no-legend --plain | awk '{print $1}'")
failed=[u for u in (failed_out or "").split() if not (ignore and re.search(ignore,u))]
check("no failed systemd units",failed_out is not None and not failed,", ".join(failed) or "command timed out")
# Host umask/ACL damage hits every file, so a sample of packages is enough (the whole system takes minutes in the VM).
# Files the profile changes on purpose (shadow, sudoers.d, ...) are not in the sample.
sample="dbus-broker polkit networkmanager sddm systemd openssh imagemagick coreutils util-linux libutempter"
# known and harmless: libutempter's setgid bit is dropped while the image is built (only utmp records of terminals are affected)
ignore_perm=os.environ.get("SMOKE_PERM_IGNORE","libutempter")
bad=run("pacman -Qkk %s 2>&1 | grep -i 'permissions' | grep -Ev '%s' | head -6"%(sample,ignore_perm),timeout=180)
check("file permissions match what the packages ship (sample of %d packages)"%len(sample.split()),bad=="",("command timed out" if bad is None else bad.replace("\n"," | ")))
bad=run("find /etc/dbus-1 /etc/polkit-1 /etc/pam.d /etc/NetworkManager /usr/share/dbus-1 /usr/share/polkit-1 -xdev -type f ! -perm -004 2>/dev/null | head -5",timeout=120)
check("service config files are readable by other users",bad=="",("command timed out" if bad is None else bad.replace("\n"," ")))
for unit in ("dbus-broker","NetworkManager","sddm"):
    st=run("systemctl is-active %s"%unit)
    check("%s is active"%unit,st=="active",st or "no answer")
# Nix is available in the live installer for Eirwen; the live config must still keep flakes off.
ed=run("grep -qi Sirius /etc/calamares/branding/sunshine/branding.desc && echo sirius || echo sol")
check("edition branding is readable",ed in ("sol","sirius"),ed or "no answer")
starmap_min_version=os.environ["STARMAP_MIN_VERSION"]
if ed=="sirius":
    o=run("nix --version 2>&1 | head -1"); check("nix runs in Sirius",bool(o) and "nix" in o,o or "no output")
    st=run("systemctl is-active nix-daemon.socket"); check("Nix daemon socket is active in Sirius",st=="active",st or "no answer")
    o=run("! grep -Eq '(^|[[:space:]])flakes([[:space:]]|$)' /etc/nix/nix.conf && ! grep -Eq 'nix profile|nixpkgs#' /usr/local/bin/sunshine-declare && echo yes")
    check("Sirius uses Nix channels without flakes",o=="yes",o or "flake command or setting found")
    o=run("mkdir -p /run/systemd/system/sunshine-declare.service.d; printf '[Unit]\\nConditionPathExists=\\n[Service]\\nExecStart=\\nExecStart=/usr/local/bin/sunshine-declare apply\\n' > /run/systemd/system/sunshine-declare.service.d/live-test.conf; systemctl daemon-reload; systemctl start --no-block sunshine-declare.service; for i in $(seq 1 60); do service_state=$(systemctl is-active sunshine-declare.service); [ \"$service_state\" = activating ] || break; sleep 5; done; echo service_state=$service_state; systemctl status sunshine-declare.service --no-pager -l; journalctl -u sunshine-declare.service --no-pager -n 80; ps -eo pid,etime,cmd | grep -E 'nix-channel|nix-env|nix-store' | grep -v grep; timeout 15 nix-channel --list; timeout 30 nix-env --query --installed --profile /nix/var/nix/profiles/sunshine; timeout 30 /usr/local/bin/sunshine-declare status --quiet; echo declare_status_rc=$?",timeout=360)
    check("Sirius applies its declaration through Nix channels",bool(o) and "service_state=inactive" in o and "hello-" in o and "declare_status_rc=0" in o,o[-1800:] if o else "declaration diagnostics timed out")
else:
    o=run("! grep -Eq '(^|[[:space:]])flakes([[:space:]]|$)' /etc/nix/nix.conf && echo yes")
    check("Sol live environment does not enable Nix flakes",o=="yes",o or "flakes are enabled")
    o=run("v=$(pacman -Q sunshine-starmap 2>/dev/null | awk '{print $2}') && [ $(vercmp \"$v\" '%s') -ge 0 ] && ! grep -Eq 'flakes|nix profile|nixpkgs#' /usr/share/sunshine/flavors/sirius/root/usr/local/bin/sunshine-declare && ! grep -Eq '(^|[[:space:]])flakes([[:space:]]|$)' /usr/share/sunshine/flavors/sirius/root/etc/nix/nix.conf && python3 -c 'import json; p=json.load(open(\"/usr/share/sunshine/flavors/midra.json\")); assert p[\"available\"] is True and p[\"stability\"] == \"beta\" and p.get(\"packages\", []) == []' && echo yes" % starmap_min_version)
    check("ISO carries published flake-free Sirius and the beta Midra metadata",o=="yes",o or "Starmap payload is stale, Sirius enables flakes, or Midra is not the beta Sun")
o=run("command -v uni || echo missing"); check("uni is installed",o=="/usr/bin/uni",o or "no answer")
o=run("timeout 30 uni detect 2>&1 | head -4 | tr '\\n' ' '; echo rc=$?",timeout=60); check("uni runs (uni detect)",bool(o) and "Native manager" in o,o or "timed out")
o=run("pacman -Qoq /usr/bin/sunshine-store; QT_QPA_PLATFORM=offscreen timeout 8 sunshine-store >/dev/null 2>&1; echo rc=$?",timeout=60); check("Sunshine Store is the package and starts",bool(o) and "sunshine-store" in o and "rc=124" in o,o or "timed out")
o=run("""base=$(ls /usr/share/sunshine/pkgs/sunshine-base-*.pkg.tar.zst | head -1); test -n $base && mkdir -p /tmp/sunshine-base-check && bsdtar -xf $base -C /tmp/sunshine-base-check && b=/tmp/sunshine-base-check && cp -a /usr/share/sunshine/flavors $b/usr/share/sunshine/ && test -L $b/etc/skel/.config/fastfetch/logo/current && readlink $b/etc/skel/.config/fastfetch/logo/current | grep -qx /etc/sunshine/edition-logo.png && test -L $b/etc/sunshine/edition-logo.png && test -f $b/usr/share/sunshine/editions/sol/logo.png && for sun in sol sirius betelgeuse capella polaris canopus eirwen eliz; do test -L $b/usr/share/sunshine/fastfetch/logos/$sun.png && test -r $b/usr/share/sunshine/fastfetch/logos/$sun.png || exit 1; done && test -L $b/usr/share/sunshine/fastfetch/logos/sunshineos.txt && test -r $b/usr/share/sunshine/fastfetch/logos/sunshineos.txt && echo yes""")
check("Sunshine base package has the default logo and all eight Fastfetch aliases",o=="yes",o or "missing logo link")
o=run("b=/tmp/sunshine-base-check; FASTFETCH_LOGO_ALIAS_DIR=$b/usr/share/sunshine/fastfetch/logos fastfetch --logo-type auto --logo SunshineOS --structure Title --pipe --show-errors >/tmp/fastfetch-sunshineos.out 2>/tmp/fastfetch-sunshineos.err; rc=$?; test $rc = 0 && test -s /tmp/fastfetch-sunshineos.out && ! grep -qi error /tmp/fastfetch-sunshineos.err && echo yes")
check("fastfetch --logo SunshineOS renders the ASCII alias",o=="yes",o or "ASCII alias did not render")
o=run("b=/tmp/sunshine-base-check; FASTFETCH_LOGO_ALIAS_DIR=$b/usr/share/sunshine/fastfetch/logos fastfetch --logo-type auto --logo Sol --structure Title --pipe --show-errors >/tmp/fastfetch-sol.out 2>/tmp/fastfetch-sol.err; rc=$?; test $rc = 0 && ! grep -qi error /tmp/fastfetch-sol.err && echo yes")
check("fastfetch --logo Sol resolves the PNG alias",o=="yes",o or "PNG alias did not resolve")
o=run("b=/tmp/sunshine-base-check; FASTFETCH_LOGO_ALIAS_DIR=$b/usr/share/sunshine/fastfetch/logos /usr/lib/sunshine-fastfetch/wrapper --list-logos >/tmp/fastfetch-logo-list.out && grep -Fq 'SunshineOS logos (use with --logo NAME):' /tmp/fastfetch-logo-list.out && grep -Eq '^  SunshineOS( |$)' /tmp/fastfetch-logo-list.out && for sun in Sol Sirius Betelgeuse Capella Polaris Canopus Eirwen Eliz; do grep -Eq \"^  $sun( |\\$)\" /tmp/fastfetch-logo-list.out || exit 1; done && echo yes")
check("fastfetch --list-logos includes every installed Sun and SunshineOS",o=="yes",o or "custom logos are missing from the list")
o=run("b=/tmp/sunshine-base-check; FASTFETCH_LOGO_ALIAS_DIR=$b/usr/share/sunshine/fastfetch/logos /usr/lib/sunshine-fastfetch/wrapper --list-logos autocompletion >/tmp/fastfetch-logo-completions.out && for sun in Sol Sirius Betelgeuse Capella Polaris Canopus Eirwen Eliz SunshineOS; do grep -Fxq \"$sun\" /tmp/fastfetch-logo-completions.out || exit 1; done && ! grep -Fq 'SunshineOS logos' /tmp/fastfetch-logo-completions.out && echo yes")
check("Fastfetch completion list exposes each Sun as one alias",o=="yes",o or "completion aliases are missing or not machine-readable")
o=run("timeout -k 3 12 runuser -u sunshine -- env HOME=/home/sunshine QT_QPA_PLATFORM=offscreen XDG_RUNTIME_DIR=/tmp calamares -d >/tmp/calamares-smoke.log 2>&1; r=$?; echo rc=$r; grep -Ei 'sunshineswap|sunshinedbpass|failed to load|cannot load|not found' /tmp/calamares-smoke.log | tail -20",timeout=40)
bad=o and re.search(r"failed to load|cannot load|module .*not found",o,re.I)
check("Calamares starts and loads both custom view modules",bool(o) and "sunshineswap" in o and "sunshinedbpass" in o and not bad,o or "timed out")
# grub.d scripts print into grub.cfg: a stray line (a mount warning for the already mounted EFI partition) made every installation fail at the bootloader
o=run("truncate -s 16M /tmp/e.img && mkfs.fat /tmp/e.img >/dev/null 2>&1 && L=$(losetup -f --show /tmp/e.img) && mkdir -p /tmp/esp && mount $L /tmp/esp && /etc/grub.d/42_nixos 2>/dev/null | wc -c; umount /tmp/esp 2>/dev/null; losetup -D 2>/dev/null",timeout=60)
check("42_nixos prints nothing when an EFI partition is mounted",o=="0",o or "no answer")
o=run("command -v grub-mkconfig >/dev/null && command -v grub-script-check >/dev/null && echo yes")
check("GRUB config tools are present",o=="yes",o or "missing")
o=run("for p in timeshift snapper sunshine-snapshot; do pacman -Qq $p >/dev/null 2>&1 || exit 1; done; echo yes"); check("snapper, timeshift and sunshine-snapshot packages are installed",o=="yes",o or "no answer")
o=run("store=$(timeout 8 pacman -Q sunshine-store 2>/dev/null | awk '{print $2}'); uni=$(timeout 8 pacman -Q uni-pkg-git 2>/dev/null | awk '{print $2}'); printf 'versions=%s/%s ' \"$store\" \"$uni\"; [ -n \"$store\" ] && [ -n \"$uni\" ] && [ $(vercmp \"$store\" 0.12.3) -ge 0 ] && [ $(vercmp \"$uni\" 0.8.2.r54.g68ee616-1) -ge 0 ] && echo OK",timeout=20)
check("current Sunshine Store and UNI are in the ISO",bool(o) and "OK" in o,o or "version query timed out")
o=run("sunshine-crypto status 2>&1 | grep -qx 'profile: hybrid' && test ! -e /etc/ssh/ssh_config.d/10-sunshine-crypto.conf && test ! -e /etc/ssh/sshd_config.d/10-sunshine-crypto.conf && echo yes",timeout=60)
check("post-quantum profile is hybrid by default and does not restrict SSH",o=="yes",o or "package missing, another profile, or SSH drop-ins present")
o=run("if runuser -u sunshine -- sunshine-crypto set strict --yes >/tmp/pqc-negative.log 2>&1; then exit 1; else grep -q 'requires root' /tmp/pqc-negative.log && test ! -e /etc/ssh/ssh_config.d/10-sunshine-crypto.conf && echo yes; fi")
check("an unprivileged user cannot change the crypto profile",o=="yes",o or "non-root profile change was accepted or modified SSH configuration")
o=run("f=D529E172B85954614BE625CDA74372511A583EBA; pacman -Q sunshine-keyring 2>/dev/null | grep -q '2026.12.15-1' && pacman-key --finger $f 2>&1 | tr -d '[:space:]' | grep -q $f && p=$(find /usr/share/sunshine/pkgs -maxdepth 1 -name 'sunshine-update-*.pkg.tar.zst' -print -quit) && test -n \"$p\" && pacman -Qp $p 2>/dev/null | grep -qE '1[.]0[.]0-(1[1-9]|[2-9][0-9])' && pacman-key --verify $p.sig $p 2>&1 | grep -q 'Good signature from \"SunshineOS Repository Signing 2026-D\"' && bsdtar -xOf $p usr/bin/sunshine-update | grep -q -- --repair-current-repo-trust && echo yes")
check("current signer is trusted and the recovery-capable updater package is signed",o=="yes",o or "key fingerprint, package version, signature or recovery mode is missing")
o=run("sunshine-snapshot backend"); check("sunshine-snapshot backend command runs in the live session",o=="unconfigured" or o in ("snapper","timeshift","none"),o or "no answer")
o=run("test -x /etc/grub.d/42_nixos && test -f /usr/share/libalpm/hooks/90-sunshine-nixos-grub.hook && sh -n /etc/grub.d/42_nixos && echo yes"); check("NixOS GRUB hook is installed",o=="yes",o or "missing")
# graphical session: the live user is logged in automatically; wait for the desktop, then look at the screen
t2=time.time(); up=""
while time.time()-t2<float(os.environ.get("SMOKE_GUI","150")):
    up=run("pgrep -x plasmashell >/dev/null && echo yes")
    if up=="yes": break
    time.sleep(5)
check("graphical session starts (plasmashell running, %ds)"%(time.time()-t2) if up=="yes" else "graphical session starts (plasmashell not running)",up=="yes",
      "sddm: "+(run("systemctl is-active sddm") or "?")+"; session processes: "+(run("pgrep -a 'kwin|sddm|startplasma' | cut -c1-60 | head -3 | tr '\\n' ';'") or "?"))
time.sleep(12)
m=socket.socket(socket.AF_UNIX); m.connect(os.path.join(os.path.dirname(sock),"mon.sock")); m.settimeout(2)
ppm=os.path.abspath(os.path.join(os.path.dirname(sock),"screen.ppm"))   # QEMU is daemonized and runs from /
m.sendall(("screendump %s\n"%ppm).encode())
for _ in range(20):
    if os.path.exists(ppm) and os.path.getsize(ppm)>1000: break
    time.sleep(0.5)
mon=""
try: mon=ansi.sub("",m.recv(4096).decode(errors="replace")).strip().replace("\n"," | ")[-200:]
except Exception: pass
if not os.path.exists(ppm): print("      monitor said: "+mon)
try:
    from PIL import Image
    im=Image.open(ppm).convert("RGB"); im.save(ppm.replace(".ppm",".png"))
    px=list(im.resize((160,100)).getdata()); lit=sum(1 for p in px if max(p)>24)/len(px); colours=len(set((p[0]//32,p[1]//32,p[2]//32) for p in px))
    check("the screen shows a desktop (%.0f%% lit, %d colours; test/tmp/smoke/screen.png)"%(lit*100,colours),lit>0.25 and colours>6,"screen is (almost) black")
except Exception as e:
    check("screenshot readable",False,str(e))
print("\n%d/%d checks passed"%(sum(res),len(res))); sys.exit(0 if all(res) else 1)
PY
rc=$?
echo "(VM serial log: $T/ser.sock closed; rerun with a longer SMOKE_BOOT_TIMEOUT if the boot is only slow)"
exit $rc
