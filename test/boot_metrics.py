"""Boot time and memory of a test VM, read over ssh (live or installed) and saved as numbers.

  COMMAND   a read-only shell command for the guest; its output goes to collect()
  collect() the numbers: seconds per boot stage, MiB of memory, and for a Hyprland session whether the Quickshell desktop shell is running
"""
import json
import re

COMMAND = ("echo --analyze; systemd-analyze 2>/dev/null | head -1; "
           "echo --meminfo; grep -E '^(MemTotal|MemAvailable|SwapTotal|SwapFree):' /proc/meminfo; "
           "echo --processes; ps -eo comm= | grep -E '^(quickshell|qs|Hyprland|plasmashell|sddm)$' | sort -u")


def _seconds(text):
    total = 0.0
    for number, unit in re.findall(r"([\d.]+)(min|ms|s)", text):
        total += float(number) * {"min": 60, "s": 1, "ms": 0.001}[unit]
    return round(total, 3)


def boot_seconds(text):
    """{'firmware': 3.5, ..., 'total': 32.7} from the first line of `systemd-analyze`; {} while the boot is not finished."""
    line = next((l for l in text.splitlines() if l.startswith("Startup finished in")), "")
    if not line:
        return {}
    body, _, total = line[len("Startup finished in"):].partition(" = ")
    out = {name: _seconds(value) for value, name in re.findall(r"((?:[\d.]+(?:min|ms|s)\s*)+)\((\w+)\)", body)}
    out["total"] = _seconds(total)
    return out


def memory_mb(meminfo):
    kb = {k: int(v) for k, v in re.findall(r"^(\w+):\s+(\d+) kB", meminfo, re.M)}
    mb = lambda key: kb.get(key, 0) // 1024
    return {"total": mb("MemTotal"), "available": mb("MemAvailable"), "used": mb("MemTotal") - mb("MemAvailable"),
            "swap_used": mb("SwapTotal") - mb("SwapFree")}


def collect(output):
    parts = dict(re.findall(r"^--(\w+)\n(.*?)(?=^--\w+\n|\Z)", output, re.M | re.S))
    procs = set(parts.get("processes", "").split())
    shell = None
    if "Hyprland" in procs:
        shell = bool(procs & {"quickshell", "qs"})
    return {"boot": boot_seconds(parts.get("analyze", "")), "memory_mb": memory_mb(parts.get("meminfo", "")),
            "session": sorted(procs), "shell_running": shell}


def save(qvm, env, path):
    """Measure the running guest and write the numbers to `path`; a failed measurement never fails the test it belongs to."""
    try:
        result = qvm(["ssh", COMMAND], env, timeout=60)
        numbers = collect(result.stdout)
    except Exception as error:  # evidence only
        numbers = {"error": f"{type(error).__name__}: {error}"}
    path.write_text(json.dumps(numbers, indent=1, sort_keys=True) + "\n")
    return numbers
