"""Post-install boot probe for a positive QEMU matrix case.

This module is deliberately separate from run_install_matrix.py so it can be
tested and reviewed before the matrix adopts it.
"""
from __future__ import annotations

import os
import pathlib
import shlex
import subprocess
import time

import boot_metrics


CHAIN_SUNS = {
    # sun: (repo order of the sunshine* sections in pacman.conf, ports first-choice word, ports in the chain that must be installed)
    "ferruginea": ("sunshine-ferum sunshine-sangvine sunshine", "rust", ("rust",)),
    "sangvinius": ("sunshine-sangvine sunshine-ferum sunshine", "blood", ("blood", "rust")),
}


def chain_checks(sun: str) -> list[str]:
    """Ferruginea/Sangvinius: repository order, the ports chain, `sunshine-rust-switch status`, and a Rust/Blood tool really running."""
    if sun not in CHAIN_SUNS:
        return []
    order, first, ports = CHAIN_SUNS[sun]
    lines = [
        f'order=$(sed -n \'s/^\\[\\(sunshine[a-z-]*\\)\\]$/\\1/p\' /etc/pacman.conf | tr \'\\n\' \' \' | sed \'s/ $//\'); '
        f'[ "$order" = {shlex.quote(order)} ] || {{ echo "repo order: $order (want {order})" >&2; exit 1; }}',
        'chain=$(cat /etc/sunshine/ports.chain /etc/sunshine/ports.chain.d/*.chain 2>/dev/null | grep -v "^#" | tr -s " \\n" " ")',
        f'case "$chain" in {first}*|*" {first}"*) ;; *) echo "ports chain: $chain" >&2; exit 1;; esac',
        "sunshine-rust-switch status",
    ]
    for port in ports:
        lines.append(f"test -x /usr/lib/sunshine/{port}/sunshine-clock || {{ echo 'missing {port} sunshine-clock' >&2; exit 1; }}")
    lines.append("rc=0; /usr/lib/sunshine/%s/sunshine-clock check >/dev/null 2>&1 || rc=$?; "
                 "[ \"$rc\" -le 2 ] || { echo \"%s sunshine-clock exit $rc\" >&2; exit 1; }" % (ports[0], ports[0]))
    return lines


def package_set_check(sun: str) -> str:
    """The Sun's delta over Sol is its own flavor JSON (`packages` + `sunshine`): every name in it must be installed or provided.
    `pacman -T` lists what no installed package satisfies, provides included; the JSON ships with sunshine-starmap, so no list is kept here."""
    path = shlex.quote(f"/usr/share/sunshine/flavors/{sun}.json")
    return (f"missing=$(pacman -T $(python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); "
            f"print(*d.get(\"packages\", []), *d.get(\"sunshine\", []))' {path}) || true); "
            f'[ -z "$missing" ] || {{ echo "{sun}: flavor packages not installed: $missing" >&2; exit 1; }}')


SUN_CHECKS = {
    # sun: (log name, commands that must exit 0; output of all of them goes to one log that is scanned for tracebacks)
    # Sirius (docs/ALTAIR.md section 8): doctor and health clean; the declare cycle after its first-boot Nix channel step settled; no raw errors.
    "sirius": ("sirius", (
        "timeout 600 sunshine-doctor",
        # Health: nothing above "low" and every check ran. Low items (an unmerged .pacnew, a repo sunshine-base newer than the image's) are normal on an image older than the repo; exit 1 alone would fail them.
        "timeout 600 sunshine-health --json | python3 -c 'import json,sys; s=json.load(sys.stdin)[\"summary\"]; bad={k: v for k, v in s[\"by_severity\"].items() if v and k not in (\"low\", \"info\")}; print(\"health:\", s, flush=True); sys.exit(1 if bad or s[\"could-not-run\"] else 0)'",
        "for i in $(seq 1 120); do [ \"$(systemctl is-active sunshine-declare.service)\" = activating ] || break; sleep 5; done",
        "timeout 900 sunshine-declare plan",
        "timeout 900 sunshine-declare apply",
        "timeout 300 sunshine-declare status --quiet",
        # A fresh system has one declaration and so nothing to go back to; like `nixos-rebuild --rollback` without a previous generation, `rollback` then fails on purpose. Make a generation first: declare a package every Sirius already has (bash), then roll that back.
        "timeout 900 sunshine-declare add pacman bash",
        "timeout 900 sunshine-declare rollback",
        "timeout 900 sunshine-declare apply",
        "timeout 300 sunshine-declare status --quiet",
    )),
}


def sun_checks(sun: str) -> list[str]:
    if sun not in SUN_CHECKS:
        return []
    name, commands = SUN_CHECKS[sun]
    log = f"/tmp/{name}-checks.log"
    lines = [f": >{log}"]
    for command in commands:
        label = shlex.quote(command[:60])
        lines.append(f"printf '$ %s\\n' {label} >>{log}; ( {command} ) >>{log} 2>&1 || "
                     f"{{ echo \"{name}: failed: \"{label}\" (see {log}); last lines:\" >&2; tail -n 20 {log} >&2; exit 1; }}")
    lines.append(f"! grep -Eq 'Traceback|nix-env: error' {log} || {{ echo '{name}: raw error in output:' >&2; "
                 f"grep -En 'Traceback|nix-env: error' {log} >&2; exit 1; }}")
    return lines


def verifier_budget(case: dict) -> int:
    """Seconds the whole verifier may run over ssh: the 20-minute settle wait inside it plus its checks (after a kernel update the first
    boot can still be rebuilding things for minutes; s2-eliz-ext4-bios: a flat 300 s ended the step in the settle wait, not in sunshine-kernel verify),
    and the Sirius declare cycle (nine commands with their own timeouts)."""
    return 1200 + 120 + 300 + (2700 if case["sun"] in SUN_CHECKS else 0)


def verifier_command(case: dict, failed_unit_allowlist: frozenset[str] = frozenset()) -> str:
    sun = shlex.quote(case["sun"])
    moons = "" if case["moons"] == "none" else " ".join(case["moons"].split(","))
    expected_moons = shlex.quote(moons)
    allowed = " ".join(sorted(failed_unit_allowlist))
    allow_expr = shlex.quote(allowed)
    return "\n".join((
        "set -eu",
        'test -f /var/lib/sunshine/install-complete',
        f"test \"$(cat /var/lib/sunshine/flavor)\" = {sun}",
        f"test \"$(tr '\\n' ' ' </var/lib/sunshine/moons | sed 's/ $//')\" = {expected_moons}",
        "pacman -Dk",
        # Wait for the system to settle (a slow first boot, LUKS, first-boot services): up to 20 minutes, then judge what is left.
        'state=$(timeout 1200 systemctl is-system-running --wait 2>/dev/null || true); [ -n "$state" ] || state=$(systemctl is-system-running 2>/dev/null || true)',
        '[ "$state" = running ] || [ "$state" = degraded ] || '
        '{ echo "systemd state: $state (not settled after 20 minutes; jobs still running or waiting, by name:)" >&2; systemctl list-jobs --no-pager >&2 || true; exit 1; }',
        # With --no-legend the unit name remains the first field.
        "failed=$(systemctl --failed --no-legend --plain | awk '{print $1}')",
        f"allowed={allow_expr}",
        'for unit in $failed; do case " $allowed " in *" $unit "*) ;; *) echo "failed unit: $unit" >&2; exit 1 ;; esac; done',
        'test -d /home/tester',
        package_set_check(case["sun"]),
        *chain_checks(case["sun"]),
        *sun_checks(case["sun"]),
    ))


def user_ssh_budget(env: dict[str, str], attempts: int = 3) -> int:
    """Seconds user-ssh may take. qvm types the ~170-character bootstrap command key by key (QVM_KEY_DELAY seconds each, 0.6 on a loaded host:
    ~100 s per attempt), then waits 15 s for the host to see the request; a flat 180 s ended s2-02e's second login after two attempts."""
    delay = float(env.get("QVM_KEY_DELAY", "0.05") or 0.05)
    per_attempt = 40 + 170 * delay + 45 + 90   # + the host-request wait (45) and the shell settling (up to 90) of the text-console path
    return int(attempts * per_attempt + 45 + 60 + 30)   # + completion wait, sshd wait, slack


def greeter_shown(png: pathlib.Path) -> bool:
    """True when the screenshot is the graphical greeter: the text console (boot messages) and a black screen have a handful of colours, the greeter's wallpaper thousands.
    Without Pillow or a readable file nothing can be judged, and the fixed boot wait stands alone (True)."""
    try:
        from PIL import Image
        with Image.open(png) as image:
            return image.convert("RGB").getcolors(256) is None
    except ImportError:
        return True
    except OSError:
        return True


def wait_for_greeter(env, artifact_dir, *, qvm, sleep=time.sleep, limit=None, step=10):
    """The fixed boot wait is a guess: a slow first boot (AppArmor profile load, first-boot services, a loaded host) was still on the text console after
    90 s in s2-10a/s2-11a, and the password was typed into it. Poll screenshots until the greeter shows, for at most `limit` seconds (SUNSHINE_GREETER_WAIT, 600)."""
    limit = int(os.environ.get("SUNSHINE_GREETER_WAIT", "600")) if limit is None else limit
    probe_png = artifact_dir / "installed-greeter-wait.png"
    waited = 0
    while waited < limit:
        shot = qvm(["shot", str(probe_png)], env, timeout=30)
        if not shot.returncode and greeter_shown(probe_png):
            return True
        sleep(step)
        waited += step
    return False


def login(env, case, password, luks_password, artifact_dir, *, qvm, sleep=time.sleep, boot_wait=90, unlock_wait=20, tag=""):
    """From a freshly started installed guest to a root SSH channel: unlock LUKS, wait, log in on the greeter, run user-ssh.
    tag ("" or e.g. "-2nd") names the evidence files. Raises RuntimeError / TimeoutExpired on failure."""
    if case["encryption"] == "on":
        sleep(unlock_wait)
        typed = qvm(["type", luks_password + "\n"], env, timeout=30)
        if typed.returncode:
            raise RuntimeError(typed.stderr or "could not type LUKS passphrase")
    sleep(boot_wait)
    wait_for_greeter(env, artifact_dir, qvm=qvm, sleep=sleep)
    # sunshine-sddm-sunrise hides its controls after inactivity. Wake the
    # greeter over an empty corner before saving evidence and typing.
    awakened = qvm(["click", "20", "20"], env, timeout=30)
    if awakened.returncode:
        raise RuntimeError(awakened.stderr or "could not wake the login screen")
    sleep(3)
    # Capture the login screen, then enter only the password. Sunshine's
    # SDDM theme preselects the installed user and focuses passField.
    screen = qvm(["shot", str(artifact_dir / f"installed{tag}-login.png")], env, timeout=30)
    if screen.returncode:
        raise RuntimeError(screen.stderr or "could not capture installed login screen")
    entered = qvm(["type", password], env, timeout=30)
    if entered.returncode:
        raise RuntimeError(entered.stderr or "could not enter installed password")
    # Click the visible login button. Tab navigation also reaches power
    # controls in the greeter's custom focus chain and is unsafe to probe.
    submitted = qvm(["key", "ret"], env, timeout=30)   # the arrow button's place depends on the theme and the screen size; Enter always submits
    if submitted.returncode:
        raise RuntimeError(submitted.stderr or "could not submit installed login")
    immediate = qvm(["shot", str(artifact_dir / f"installed{tag}-submitted.png")], env, timeout=30)
    if immediate.returncode:
        (artifact_dir / f"installed{tag}-submitted-capture.log").write_text(immediate.stderr or immediate.stdout)
    sleep(int(os.environ.get("SUNSHINE_AFTER_LOGIN_WAIT", "30")))   # a heavier desktop (Plasma with a big payload) needs longer before a typed terminal command is received
    checkpoint = artifact_dir / f"installed{tag}-after-login.png"
    try:
        captured = qvm(["shot", str(checkpoint)], env, timeout=30)
        if captured.returncode:
            (artifact_dir / f"installed{tag}-after-login-capture.log").write_text(captured.stderr or captured.stdout)
    except (OSError, subprocess.TimeoutExpired) as capture_error:
        (artifact_dir / f"installed{tag}-after-login-capture.log").write_text(f"{type(capture_error).__name__}: {capture_error}\n")
    # First-login windows (Sunshine Store's "What are you into?", Welcome) take the focus, and the KRunner/Konsole typing then goes into them.
    for _ in range(2):
        qvm(["key", "alt-f4"], env, timeout=30)
        sleep(2)
    login = qvm(["user-ssh", password], env, timeout=user_ssh_budget(env))
    if login.returncode:
        # what the bootstrap left on screen (the text console it typed into): the update path's second boot had no evidence of this (s2-02h/s2-03i)
        try:
            qvm(["shot", str(artifact_dir / f"installed{tag}-bootstrap-fail.png")], env, timeout=30)
        except (OSError, subprocess.TimeoutExpired):
            pass
        kept = pathlib.Path(env.get("SUNSHINE_QVM", "")) / "bootstrap-diag.txt"   # the qvm dir is deleted after the case: keep the guest's report
        if kept.is_file():
            (artifact_dir / f"installed{tag}-bootstrap-diag.txt").write_text(kept.read_text(errors="replace"))
        raise RuntimeError(login.stderr or login.stdout or "installed user login/SSH setup failed")


def probe(env: dict[str, str], case: dict, password: str, luks_password: str,
          artifact_dir: pathlib.Path, *, qvm, sleep=time.sleep,
          boot_wait: int = 90, unlock_wait: int = 20,
          failed_unit_allowlist: frozenset[str] = frozenset(), firmware: str | None = None) -> bool:
    """Boot the already-installed disk and verify it; capture evidence on any failure."""
    artifact_dir.mkdir(parents=True, exist_ok=True)
    boot_firmware = firmware or case["firmware"]
    args = ["disk"]
    if boot_firmware == "bios":
        args.append("--bios")
    error = ""
    try:
        # End the live installer before starting the already-installed disk in
        # the same QEMU directory. This keeps its target qcow2 and OVMF vars.
        stopped = qvm(["stop"], env, timeout=30)
        if stopped.returncode:
            raise RuntimeError(stopped.stderr or stopped.stdout or "could not stop live VM")
        sleep(1)
        started = qvm(args, env, timeout=120)
        if started.returncode:
            raise RuntimeError(started.stderr or started.stdout or "QEMU disk boot failed")
        login(env, case, password, luks_password, artifact_dir, qvm=qvm, sleep=sleep, boot_wait=boot_wait, unlock_wait=unlock_wait)
        verified = qvm(["ssh", "bash -lc " + shlex.quote(verifier_command(case, failed_unit_allowlist))], env, timeout=verifier_budget(case))
        (artifact_dir / "installed-verify.log").write_text(verified.stdout + verified.stderr)
        if verified.returncode:
            details = qvm(["ssh", "for u in $(systemctl --failed --no-legend --plain | awk '{print $1}') sunshine-apps.service; do "
                           "echo \"=== $u\"; systemctl status \"$u\" --no-pager --full 2>&1; "
                           "journalctl -b -u \"$u\" --no-pager -n 200 2>&1; done; "
                           "cat /var/log/sunshine/apps.log 2>&1; "
                           "find /var/lib/sunshine/pending /var/lib/sunshine/apps-done -maxdepth 1 -type f -printf '%p\\n' 2>&1"],
                          env, timeout=60)
            (artifact_dir / "installed-service-details.log").write_text(details.stdout + details.stderr)
            raise RuntimeError("installed verifier failed")
        boot_metrics.save(qvm, env, artifact_dir / "installed-metrics.json")
        deep = os.environ.get("SUNSHINE_DEEP_SCRIPT")   # extra read-only checks (doctor, pacman -Qkk, features, update dry run)
        if deep:
            try:
                out = qvm(["ssh", "sudo -n bash -c " + shlex.quote(pathlib.Path(deep).read_text())], env, timeout=900)
                (artifact_dir / "deep.log").write_text(out.stdout + out.stderr)
            except subprocess.TimeoutExpired as exc:   # the extra checks are advisory: keep what they printed, do not fail the install
                part = exc.stdout or b""
                (artifact_dir / "deep.log").write_text((part.decode(errors="replace") if isinstance(part, bytes) else part) + "\n[deep checks timed out]\n")
            qvm(["shot", str(artifact_dir / "installed-final.png")], env, timeout=30)
        return True
    except (OSError, RuntimeError, subprocess.TimeoutExpired) as exc:
        error = f"{type(exc).__name__}: {exc}\n"
        for cmd, name in ((["shot", str(artifact_dir / "installed-failure.png")], "screenshot"),
                          (["ssh", "journalctl -b --no-pager -n 250; systemctl --failed --no-legend --plain"], "boot-log")):
            try:
                result = qvm(cmd, env, timeout=60)
                (artifact_dir / f"installed-{name}.log").write_text(result.stdout + result.stderr)
            except Exception as capture_error:  # evidence collection must not hide the original failure
                (artifact_dir / f"installed-{name}.log").write_text(f"capture failed: {capture_error}\n")
        (artifact_dir / "installed-probe-error.log").write_text(error)
        return False
