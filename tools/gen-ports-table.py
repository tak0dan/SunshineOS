#!/usr/bin/env python3
"""Generates the tool inventory: pkgs/sunshine-ferum-tools/tools.json and the table in docs/PORTS.md.
Inventory = every executable under */usr/local/bin and pkgs/*/bin in the tree (BUILDING_MATERIALS excluded). Classification is a GREP HEURISTIC plus the
explicit lists below, not a reading of every tool: kind from the shebang, risk from privileged commands found in the text, the lists name the rest.
Run: python3 tools/gen-ports-table.py [--check]   (--check fails when the committed files are out of date)"""
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT_JSON = ROOT / "pkgs/sunshine-ferum-tools/tools.json"
OUT_MD = ROOT / "docs/PORTS.md"

RUST_DONE = {"sunshine-clock": "pkgs/sunshine-clock-rust", "sunshine-conflicts": "pkgs/sunshine-conflicts-rust",
             "sunshine-update-space": "pkgs/sunshine-update-space-rust", "sunshine-prompt": "pkgs/sunshine-prompt-rust",
             "sunshine-gpu-order": "pkgs/sunshine-gpu-order-rust"}
# Blood ports in this tree (Sangvinius; its chain "blood rust" makes each one override the Rust port of the same tool)
BLOOD = {t: f"pkgs/{t}-blood" for t in ("sunshine-clock", "sunshine-conflicts", "sunshine-update-space", "sunshine-prompt", "sunshine-gpu-order")}
BLOOD_PENDING = {}

# boot path / bootloader / initramfs / installer / disk: a mistake can leave a machine unbootable
BOOT = {"sunshine-bootguard", "sunshine-boot-repair", "sunshine-kernel", "sunshine-secureboot", "sunshine-rescue", "sunshine-rescue-boot",
        "sunshine-grub-sync", "sunshine-esp-fallback", "sunshine-nixos-grub", "grub-install", "sunshine-repair-mode", "sunshine-crypt-setup",
        "sunshine-ucode-images", "sunshine-nvidia-initramfs", "sunshine-swap", "sunshine-calamares-bootguard", "sunshine-calamares-dual-grub",
        "sunshine-install", "sunshine-installer", "sunshine-install-tidy", "sunshine-eirwen-install", "sunshine-midra-install", "sunshine-midra-rollback",
        "sunshine-hyprland-install", "sunshine-temple-install", "sunshine-post-install", "sunshine-flavor-install", "sunshine-sources-install",
        "sunshine-factory-reset", "sunshine-live-setup", "sunshine-migrate", "sunshine-btrfs-timers", "sunshine-trust-repair", "sunshine-keyring-ensure",
        "sunshine-fix-pacman", "sunshine-selfheal", "sunshine-doctor", "sunshine-update-run", "sunshine-register-base"}
# called by pacman hooks or services without a person watching
HOOK = {"sunshine-state-hook", "sunshine-reboot-recommended", "sunshine-health-hook", "sunshine-hold-explicit", "sunshine-update-notify",
        "sunshine-update-notifier", "sunshine-session-notice", "sunshine-update-check", "sunshine-toolsync"}
PRIV = re.compile(r"\b(sudo|pkexec|mkfs|efibootmgr|grub-|mkinitcpio|dracut|chattr|usermod|useradd|passwd|mount|umount|pacman\s+-[SRUDy]|systemctl\s+(enable|disable|start|stop|restart|mask|set-)|rm\s+-rf?\s+/|sed\s+-i|tee\s+/(etc|usr|var|boot))")
ETC = re.compile(r">>?\s*\"?/(etc|usr|var|boot)/")
GUI = re.compile(r"(PyQt|PySide|from gi|import gi|tkinter|QApplication|zenity|kdialog|yad\b)")
THIRD_PARTY_PY = re.compile(r"^\s*(?:import|from)\s+(requests|yaml|psutil|gi|PyQt\d|PySide\d|dbus|pyudev|toml|jinja2|numpy|PIL)\b", re.M)


def inventory():
    files = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split("\n")
    seen = {}
    for f in files:
        if f.startswith("BUILDING_MATERIALS/") or "/tests/" in f or "/fixtures/" in f:
            continue
        if not re.search(r"(^|/)usr/local/bin/[^/]+$|^pkgs/[^/]+/bin/[^/]+$|^pkgs/[^/]+/engine/", f) or f.endswith((".md", ".png", ".svg", ".json", ".desktop", ".toml", ".lock")):
            continue
        p = ROOT / f
        if not p.is_file() or "/engine/" in f:
            continue
        # one entry per name; the system overlay is the reference copy, the live profile's copy is the same tool
        pref = (0 if f.startswith("overlay/system") else 1 if f.startswith("profile/") else 2)
        name = p.name
        if name not in seen or pref < seen[name][0]:
            seen[name] = (pref, f)
    return {n: f for n, (_, f) in sorted(seen.items())}


def classify(name, path):
    text = (ROOT / path).read_text(errors="replace")
    first = text.split("\n", 1)[0]
    lines = text.count("\n")
    kind = "python" if "python" in first else "shell" if re.search(r"\b(ba)?sh\b", first) else "other"
    gui = bool(GUI.search(text)) or name.endswith(("-gui", "-tray"))
    if gui:
        kind += "+gui"
    privileged = bool(PRIV.search(text) or ETC.search(text) or "id -u" in text)
    if name in BOOT:
        risk = "boot"
    elif name in HOOK:
        risk = "hook"
    elif privileged:
        risk = "root-writing"
    else:
        risk = "user"
    launcher = lines <= 12 and re.search(r"^\s*exec\s", text, re.M) is not None
    if name in RUST_DONE:
        status, reason = "exists", "ported, differential-tested against the shell original (preview until a VM run)"
    elif gui:
        status, reason = "blocked", "graphical (Qt/GTK/dialog): std-only Rust has no toolkit; a Qt crate would be a large vendored dependency"
    elif launcher:
        status, reason = "never", "thin launcher (exec of another program): nothing to port"
    elif kind.startswith("python") and THIRD_PARTY_PY.search(text):
        status, reason = "blocked", "uses third-party Python libraries (Rust would need crates or bindings)"
    elif risk in ("boot", "hook", "root-writing"):
        status, reason = "portable", f"{risk}: port only with restore-point protection, shell fallback and VM evidence, marked preview"
    else:
        status, reason = "portable", "no privileged commands found by grep: candidate for the next round"
    return {"id": name, "kind": kind, "risk": risk, "lines": lines, "status": status, "reason": reason}


def main():
    rows = []
    for name, path in inventory().items():
        c = classify(name, path)
        c["original"] = path
        c["rust"] = {"package": f"sunshine-{name.removeprefix('sunshine-')}-rust" if name.startswith("sunshine-") else f"{name}-rust",
                     "installed_as": f"/usr/lib/sunshine/rust/{name}", "built_from": RUST_DONE.get(name)} if name in RUST_DONE else None
        c["blood"] = {"package": f"{name}-blood", "source": BLOOD[name]} if name in BLOOD else (
            {"package": BLOOD_PENDING[name], "source": None} if name in BLOOD_PENDING else None)
        # Sangvinius: a Blood port of a tool that also has a Rust port overrides it (effective through ports.chain "blood rust")
        c["blood_override"] = f"overrides ferruginea:{name}-rust with {name}-blood" if name in BLOOD and c.get("rust") and name in RUST_DONE else None
        rows.append({k: c[k] for k in ("id", "kind", "risk", "lines", "status", "reason", "original", "rust", "blood", "blood_override")})
    js = json.dumps({"schema": 1, "note": "generated by tools/gen-ports-table.py; classification is a grep heuristic plus explicit lists",
                     "tools": rows}, indent=1, ensure_ascii=False) + "\n"
    cnt = {}
    for r in rows:
        cnt[r["status"]] = cnt.get(r["status"], 0) + 1
    md = ["<!-- generated by tools/gen-ports-table.py from pkgs/sunshine-ferum-tools/tools.json: edit the generator, not this table -->",
          "| tool | kind | risk | lines | rust | blood | reason |", "|---|---|---|---|---|---|---|"]
    for r in rows:
        b = "exists" if r["blood"] and r["blood"]["source"] else ("pending" if r["blood"] else "none")
        md.append(f"| `{r['id']}` | {r['kind']} | {r['risk']} | {r['lines']} | {r['status']} | {b} | {r['reason']} |")
    md.append("")
    md.append("Totals (rust status): " + ", ".join(f"{k} {v}" for k, v in sorted(cnt.items())) + f"; {len(rows)} tools.")
    table = "\n".join(md) + "\n"
    if "--check" in sys.argv:
        ok = OUT_JSON.read_text() == js and TABLE_MARK(OUT_MD) == table
        sys.exit(0 if ok else 1)
    OUT_JSON.write_text(js)
    head = OUT_MD.read_text().split("<!-- table -->")[0] if OUT_MD.exists() else ""
    OUT_MD.write_text(head + "<!-- table -->\n" + table)
    print(cnt, len(rows))


def TABLE_MARK(p):
    return p.read_text().split("<!-- table -->\n", 1)[1] if p.exists() and "<!-- table -->" in p.read_text() else ""


main()
