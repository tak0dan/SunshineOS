#!/usr/bin/env bash
# Collects evidence about the new tools from a running VM into OUTDIR (one file per area), for testers to judge. Runs the commands over ssh
# (SSH_PORT), never judges anything itself.   usage: test/evidence.sh VM OUTDIR live|installed
cd "$(dirname "$0")/.."
VM=$1; OUT=$2; MODE=${3:-live}; mkdir -p "$OUT"
r() { echo "\$ $1"; test/dev-vm.sh ssh "$VM" "$1; echo \"[exit \$?]\"" 2>&1 | grep -v "Permanently added\|Warning: Permanently"; echo; }
{ r 'cat /proc/cmdline'; r 'pacman -Q sunshine-snapshot sunshine-pacman-guard sunshine-preflight sunshine-mirrors sunshine-handoff sunshine-toolbox sunshine-evolution sunshine-plasma-theme calamares windfall sunshine-base 2>&1';
  r 'systemctl --failed --no-legend --plain'; r 'journalctl -b -p err --no-pager | tail -25'; r 'ls /usr/local/bin/sunshine-snapshot /usr/local/bin/sunshine-toolbox /usr/share/libalpm/hooks/01-sunshine-timeshift-pre.hook 2>&1';
  r 'ls /usr/share/libalpm/hooks | grep -i sunshine'; r 'cat /var/lib/sunshine/tools-version; cat /etc/sunshine/snapshots.conf 2>&1'; r 'grep -n "ProgressBar\|ILoveCandy" /etc/pacman.conf'; } > "$OUT/01-system.txt"
{ r 'sunshine-snapshot status'; r 'sunshine-snapshot check'; r 'sunshine-preflight'; r 'sunshine-handoff status'; r 'sunshine-mirrors status'; r 'sudo sunshine-pacman-guard report'; r 'sudo sunshine-pacman-guard snapshot-reject'; } > "$OUT/02-new-tools.txt"
{ r 'sunshine-toolbox --check'; r 'sunshine-toolbox --list | wc -l'; r 'sunshine-toolbox --run diag.info diag.failed diag.pacmanlog 2>&1 | tail -30';
  r "sunshine-toolbox --run 'service.stop' 'unit=x;rm -rf /' --dry-run"; r "sunshine-toolbox --run package.install packages=--overwrite --dry-run";
  r 'echo "{\"queue\":[{\"id\":\"diag.info\"}]}" | sudo /usr/lib/sunshine-toolbox/sunshine-toolbox-helper'; r 'echo "{\"queue\":[{\"id\":\"clean.journal\"},{\"id\":\"nope.x\"}]}" | sudo /usr/lib/sunshine-toolbox/sunshine-toolbox-helper';
  r 'echo "{\"queue\":[{\"id\":\"clean.journal\"},{\"id\":\"diag.dmesg\"}]}" | sudo /usr/lib/sunshine-toolbox/sunshine-toolbox-helper | grep -E "SUNSHINE-STEP|^\$"'; r 'sudo tail -3 /var/log/sunshine/toolbox.log'; } > "$OUT/03-toolbox.txt"
{ r 'sudo timeout 200 sunshine-evolve --check --unverified 2>&1 | head -30'; r 'sudo timeout 200 sunshine-evolve --plan --unverified 2>/dev/null | python3 -c "import json,sys; d=json.load(sys.stdin); print(len(d.get(\"operations\",[])), \"operations\"); print([(x[\"id\"], x.get(\"selected\"), x.get(\"requires_user_input\")) for x in d.get(\"decisions\",[])])"';
  r 'sudo timeout 100 sunshine-evolve --apply --unverified 2>&1 | tail -3'; r 'sudo sunshine-toolsync update 2>&1 | tail -4'; } > "$OUT/04-migration-sync.txt"
if [ "$MODE" = installed ]; then
  { r 'sunshine-snapshot status'; r 'findmnt -no FSTYPE /'; r 'ls /var/lib/sunshine/migrations; sudo cat /var/log/sunshine/migrations.log | tail -12'; r 'sudo pacman -S --noconfirm tree 2>&1 | tail -25'; r 'sudo snapper -c root list 2>/dev/null | tail -6; sudo timeshift --list 2>/dev/null | tail -6';
    r 'sudo sunshine-doctor 2>&1 | tail -30'; r 'sudo sunshine-handoff apply; cat /var/lib/sunshine/handoff.json'; r 'systemd-analyze; systemd-analyze blame --no-pager | head -8'; } > "$OUT/05-installed.txt"
fi
wc -l "$OUT"/*.txt
