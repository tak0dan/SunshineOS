"""Update path after a passed install (run on the kept, already booted guest): check, full pacman -Syu, package state, second boot.

Steps: sunshine-update --check; pacman -Syu with network; sunshine-base/sunshine-update at least the minimum versions and
sunshine-modules-cleanup gone; pacman -Qkk sunshine-base shows nothing but mtime differences; reboot; log in again; the usual
verifier; sunshine-kernel verify; sunshine-selfheal verify; boot time. run_install_matrix.py records the result as case id + "+update".
"""
from __future__ import annotations

import pathlib
import re
import shlex
import subprocess
import time

import boot_metrics
from installed_boot_probe import login, verifier_budget, verifier_command

# minimum versions the repo ships today; a newer release is fine (vercmp, never equality)
MINIMUM = {"sunshine-base": "0.9-107", "sunshine-update": "1.0.0-16"}
REPLACED = "sunshine-modules-cleanup"
UPDATE_TIMEOUT = 3600


def qkk_problems(text: str, package: str = "sunshine-base") -> list[str]:
    """Lines of `pacman -Qkk PACKAGE` that show more than a modification-time difference."""
    bad = []
    for line in text.splitlines():
        if not re.match(rf"(warning|error): {re.escape(package)}: ", line):
            continue
        reasons = re.findall(r"\(([^)]*)\)", line)
        if not reasons or any(r != "Modification time mismatch" for r in reasons):
            bad.append(line)
    return bad


def check_text(text: str, code: int = 0) -> bool:
    # The discovery report is JSON that legitimately quotes probe failures ("[Errno 2] No such file or directory: 'sunshine'"
    # for optional tools), so only a non-zero exit, a traceback or a shell "command not found" counts as an error.
    return code == 0 and not re.search(r"Traceback|command not found", text)


def raw_syu_ok(code: int, text: str) -> bool:
    """Contract of a plain `pacman -Syu` on a 13.4.8.1.19 image: it passes, or it stops with pacman's file-conflict message naming only
    sunshine-base files that no package owned (copied from the live root); nothing was upgraded then. sunshine-update-run adopts those files."""
    if code == 0:
        return True
    lines = [line for line in text.splitlines() if line.endswith(" exists in filesystem")]
    return "conflicting files" in text and bool(lines) and all(line.startswith("sunshine-base: /") for line in lines)


def versions_command() -> str:
    parts = []
    for name, minimum in MINIMUM.items():
        parts.append(f'v=$(pacman -Q {name} | cut -d" " -f2); echo "{name} $v"; '
                     f'[ "$(vercmp "$v" {minimum})" -ge 0 ] || {{ echo "{name} $v is older than {minimum}" >&2; exit 1; }}')
    # `pacman -Q NAME` also answers for a package that merely PROVIDES NAME (like `pacman -Q sh` prints bash), and sunshine-base provides
    # sunshine-modules-cleanup: look for the installed package of that exact name in the local database list instead
    parts.append(f'if pacman -Qq | grep -qx {REPLACED}; then echo "package {REPLACED} still installed (not replaced)" >&2; exit 1; fi')
    return "set -e\n" + "\n".join(parts)


def after_reboot_command(case: dict) -> str:
    return "\n".join((
        verifier_command(case),
        "sunshine-kernel verify",
        "sunshine-selfheal verify",
    ))


def run(env, case, password, luks_password, artifact_dir: pathlib.Path, *, qvm, sleep=time.sleep,
        boot_wait: int = 90, unlock_wait: int = 20) -> tuple[bool, str]:
    """Returns (ok, detail). Evidence goes to artifact_dir/update-*.log; never raises for a failed step."""
    artifact_dir.mkdir(parents=True, exist_ok=True)
    run.raw = None

    def step(name, command, timeout, sudo=True):
        wrapped = "sudo -n bash -lc " + shlex.quote(command) if sudo else "bash -lc " + shlex.quote(command)
        try:
            done = qvm(["ssh", wrapped], env, timeout=timeout)
            out, code = done.stdout + done.stderr, done.returncode
        except subprocess.TimeoutExpired as exc:
            out, code = f"timeout after {timeout}s\n{exc.stdout or ''}", 124
        (artifact_dir / f"update-{name}.log").write_text(f"$ {command}\nexit {code}\n{out}")
        return code, out

    try:
        code, out = step("check", "sunshine-update --check", 600)
        if not check_text(out, code):
            return False, "sunshine-update --check printed an error (update-check.log)"
        # 1. what a person running raw pacman gets (a failed transaction changes nothing), 2. the supported updater, which must succeed
        code, out = step("syu", "pacman -Syu --noconfirm", UPDATE_TIMEOUT)
        run.raw = (raw_syu_ok(code, out), f"raw pacman -Syu exit {code}" + ("" if code == 0 else ": sunshine-base file conflict, as documented"
                                                                          if raw_syu_ok(code, out) else ": unexpected failure (update-syu.log)"))
        code, out = step("update-run", "sunshine-update-run --yes", UPDATE_TIMEOUT)
        if code:
            return False, f"sunshine-update-run --yes exit {code} (update-update-run.log)"
        code, out = step("versions", versions_command(), 120)
        if code:
            return False, "package versions after update (update-versions.log)"
        code, out = step("qkk", "pacman -Qkk sunshine-base; true", 300)
        problems = qkk_problems(out)
        if problems:
            return False, "sunshine-base altered files: " + "; ".join(problems[:3])
        step("reboot", "systemctl reboot", 60)
        sleep(25)   # let the guest go down before the greeter is watched
        login(env, case, password, luks_password, artifact_dir, qvm=qvm, sleep=sleep,
              boot_wait=boot_wait, unlock_wait=unlock_wait, tag="-2nd")
        code, out = step("verify2", after_reboot_command(case), verifier_budget(case) + 300, sudo=False)
        if code:
            return False, "second boot verify (update-verify2.log)"
        code, out = step("kernel-selfheal", "sunshine-kernel verify; echo k=$?; sunshine-selfheal verify; echo s=$?", 300)
        if "k=0" not in out or "s=0" not in out:
            return False, "sunshine-kernel/selfheal verify (update-kernel-selfheal.log)"
        boot_metrics.save(qvm, env, artifact_dir / "update-metrics.json")
        return True, ""
    except (OSError, RuntimeError, subprocess.TimeoutExpired) as exc:
        return False, f"{type(exc).__name__}: {exc}"[:1800]   # the head: what failed, then the section names and first lines of the guest report
