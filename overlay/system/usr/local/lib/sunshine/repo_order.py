#!/usr/bin/env python3
"""The one place that knows the order of the repositories in pacman.conf (and the only code that reorders them).

Order, top to bottom:  [options], repositories that sunshine-repos put on top on purpose (CachyOS optimized builds),
core, extra, multilib, chaotic-aur when present, BlackArch when present, the Sunshine family sections present (sunshine, sunshine-ferum,
sunshine-sangvine) in the order of THE SUN THIS SYSTEM IS (see repo_order_for_sun), then every other repository (garuda, athena, a user's own ...)
in the order it already had. The per-Sun order is data: the flavor JSON key `repo_order` (inherited through `parent`), else repos.toml [family].
pacman takes a package from the FIRST repository that has it, so this order decides who wins. A listed repository that is missing
stays missing (this module never adds one); the others keep the same relative order. Whole blocks move: the lines of the section
(Server, Include, SigLevel, Usage ...) and the comment lines right above its header.

  repo_order.py check [--conf FILE] [--quiet]   exit 0 when the order is right, 1 when not
  repo_order.py fix   [--conf FILE] [--quiet]   put it right: backup FILE.pre-repo-order, atomic write, pacman-conf check, undo on failure
Used by sunshine-repo (check, ensure, order), and through it by sunshine-update-run, sunshine-doctor, the health scan, the installer
and the update engine.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

CANON = ("core", "extra", "multilib", "chaotic-aur", "blackarch")
DEFAULT_FAMILY = ("sunshine", "sunshine-ferum", "sunshine-sangvine")   # shortcut: fallback when repos.toml cannot be read; the real list is [family] sections there
FLAVORS = os.environ.get("SUNSHINE_FLAVORS_DIR", "/usr/share/sunshine/flavors")
FLAVORS_D = os.environ.get("SUNSHINE_FLAVORS_D", "/etc/sunshine/flavors.d")
SUN_FILE = os.environ.get("SUNSHINE_FLAVOR_FILE", "/var/lib/sunshine/flavor")
DEFAULT_TOP = ("cachyos",)          # shortcut: fallback when repos.toml cannot be read; the real list is every place = "top" there
REPOS_TOML = "/usr/share/sunshine/repos.toml"
OLD_COMMENT = re.compile(r"^# The Sunshine repository is last[^\r\n]*", re.M)
NEW_COMMENT = ("# The Sunshine repository comes after core, extra, multilib, Chaotic-AUR and BlackArch and before any other repository: "
               "the same package name there never wins over Arch")
HEADER = re.compile(r"^\s*\[([^\]\s][^\]]*)\]\s*$")
COMMENTED_CONFIG = re.compile(r"^\s*#\s*(\[|[A-Za-z]+\s*=)")      # "#[multilib-testing]", "#Include = ..." are not a header's own comment
MARK = re.compile(r"^#\s*(>>>|<<<)\s*sunshine-repos:\s*(\S+)")


def top_ids(toml_path=REPOS_TOML):
    """Ids of the optional repositories whose place is "top" (read from repos.toml, so nothing is hardcoded here)."""
    try:
        import tomllib
        with open(toml_path, "rb") as f:
            data = tomllib.load(f)
        return tuple(r["id"] for r in data.get("repo", []) if r.get("place") == "top") or DEFAULT_TOP
    except Exception:
        return DEFAULT_TOP


def family_sections(toml_path=None):
    """The sections of the Sunshine repository family, in the default order (repos.toml [family].sections)."""
    try:
        import tomllib
        with open(toml_path or REPOS_TOML, "rb") as f:
            got = tomllib.load(f).get("family", {}).get("sections")
        if got and all(isinstance(x, str) for x in got) and len(set(got)) == len(got):
            return tuple(got)
    except Exception:
        pass
    return DEFAULT_FAMILY


def _flavor(sun, dirs):
    for d in dirs:
        try:
            with open(os.path.join(d, sun + ".json"), encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict) and data.get("id", sun) == sun:
                return data
        except (OSError, ValueError):
            continue
    return None


def sun_chain(sun, dirs=None):
    """[sun, parent, grandparent ...] by the flavor key `parent`; a missing parent or a cycle ends the chain (never an error)."""
    dirs = dirs or (FLAVORS, FLAVORS_D)
    out = []
    while sun and sun not in out and len(out) < 8:
        data = _flavor(sun, dirs)
        if data is None:
            break
        out.append(sun)
        sun = data.get("parent")
    return out


def current_sun():
    try:
        with open(SUN_FILE) as f:
            return f.readline().strip() or None
    except OSError:
        return None


def repo_order_for_sun(sun=None, toml_path=None, dirs=None):
    """Section order of the family for a Sun (first wins in pacman). The nearest flavor in the parent chain with `repo_order` decides; it must be a
    permutation of the family: a list that names an unknown or repeated section, or misses one, is ignored (the order of repos.toml is used)."""
    fam = family_sections(toml_path)
    for s in sun_chain(sun if sun is not None else current_sun(), dirs):
        want = (_flavor(s, dirs or (FLAVORS, FLAVORS_D)) or {}).get("repo_order")
        if isinstance(want, list) and len(want) == len(fam) and set(want) == set(fam):
            return tuple(want)
    return fam


def sun_repos(sun=None, dirs=None):
    """Family repositories (ids of repos.toml: ferum, sangvine) that the Sun and its parents switch on by themselves, once each."""
    out = []
    for s in sun_chain(sun if sun is not None else current_sun(), dirs):
        for r in (_flavor(s, dirs or (FLAVORS, FLAVORS_D)) or {}).get("repos", []):
            if isinstance(r, str) and r not in out:
                out.append(r)
    return out


def parse(text, tops=DEFAULT_TOP):
    """-> (preamble_lines, blocks). A block is {name, lines, top}; lines have no trailing blank lines (line ends kept, e.g. \\r)."""
    lines = text.split("\n")
    heads = [i for i, l in enumerate(lines) if HEADER.match(l.rstrip("\r"))]
    if not heads:
        return lines, []
    starts, prev = [], -1
    for i in heads:
        s = i
        while s - 1 > prev and lines[s - 1].strip().startswith("#") and not COMMENTED_CONFIG.match(lines[s - 1]):
            s -= 1
        starts.append(s)
        prev = i
    blocks, group, n = [], None, 0
    for k, i in enumerate(heads):
        for n in range(n, i):                       # which sunshine-repos group (">>> id" ... "<<< id") the header sits in
            m = MARK.match(lines[n])
            if m:
                group = m.group(2) if m.group(1) == ">>>" else None
        end = starts[k + 1] if k + 1 < len(heads) else len(lines)
        body = lines[starts[k]:end]
        while body and not body[-1].strip():
            body.pop()
        blocks.append({"name": HEADER.match(lines[i].rstrip("\r")).group(1), "lines": body, "top": group in tops})
    return lines[:starts[0]], blocks


def _merge_duplicates(blocks):
    seen, out = {}, []
    for b in blocks:
        if b["name"] in seen:
            first = seen[b["name"]]
            have = {l.strip() for l in first["lines"]}
            first["lines"] += [l for l in b["lines"][1 + _lead(b):] if l.strip() and not l.strip().startswith("#") and l.strip() not in have]
        else:
            seen[b["name"]] = b
            out.append(b)
    return out


def _lead(b):
    """Number of comment lines above the header inside a block."""
    for n, l in enumerate(b["lines"]):
        if HEADER.match(l.rstrip("\r")):
            return n
    return 0


def _rank(b, canon=CANON + DEFAULT_FAMILY):
    if b["name"] == "options":
        return -1
    if b["top"]:
        return 0
    return 1 + canon.index(b["name"]) if b["name"] in canon else 1 + len(canon)


def repo_names(text):
    return [b["name"] for b in parse(text)[1] if b["name"] != "options"]


def reorder(text, tops=DEFAULT_TOP, family=DEFAULT_FAMILY):
    """-> (new_text, changed). `family`: the Sunshine sections in the wanted order (repo_order_for_sun). Unchanged text comes back byte for byte when the order is already right (idempotent)."""
    pre, blocks = parse(text, tops)
    if not blocks:
        return text, False
    uniq = _merge_duplicates(blocks)
    canon = CANON + tuple(family)
    target = sorted(uniq, key=lambda b: _rank(b, canon))                      # sorted() is stable: the others keep their relative order
    if len(uniq) == len(blocks) and [b["name"] for b in target] == [b["name"] for b in blocks]:
        return text, False
    eol = "\r" if "\r\n" in text else ""
    out = list(pre)
    while out and not out[-1].strip():
        out.pop()
    chunks = ["\n".join(out)] if out else []
    for b in target:
        chunks.append("\n".join(b["lines"]))
    new = ("\n" + eol + "\n").join(chunks) if eol else "\n\n".join(chunks)
    new = OLD_COMMENT.sub(NEW_COMMENT, new)
    return new + "\n", True


def check_text(text, tops=DEFAULT_TOP, family=DEFAULT_FAMILY):
    return not reorder(text, tops, family)[1]


def _pacman_conf_repos(path):
    """Repository names as pacman itself reads them, or None when pacman-conf is not available."""
    exe = shutil.which("pacman-conf")
    if not exe:
        return None
    r = subprocess.run([exe, "--config", path, "--repo-list"], capture_output=True, text=True)
    if r.returncode:
        raise ValueError("pacman-conf cannot read it: " + (r.stderr.strip() or "error"))
    return r.stdout.split()


def fix_file(path, tops=None, family=None):
    """-> (changed, message). Backup, atomic write, then pacman-conf must list the repositories in the wanted order or the old file is back."""
    path = os.path.realpath(path)
    tops = tops or top_ids()
    family = family or repo_order_for_sun()
    with open(path, newline="") as f:
        text = f.read()
    new, changed = reorder(text, tops, family)
    if not changed:
        return False, "the repository order is right"
    before = repo_names(text)
    shutil.copy2(path, path + ".pre-repo-order")
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path), prefix=".repo-order-")
    try:
        with os.fdopen(fd, "w", newline="") as f:
            f.write(new)
        shutil.copymode(path, tmp)
        # checked before it replaces the real file
        try:
            _pacman_conf_repos(path)
            readable = True
        except ValueError:
            readable = False                 # it was already unreadable (a missing Include ...): reordering cannot be judged by pacman-conf
        listed = _pacman_conf_repos(tmp) if readable else None
        want = repo_names(new)
        if listed is not None and listed != want:
            raise ValueError(f"pacman reads {listed}, expected {want}")
        os.replace(tmp, path)
    except Exception as e:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise RuntimeError(f"{path} is unchanged: {e}")
    return True, "repositories reordered: " + " ".join(before) + "  ->  " + " ".join(repo_names(new))


def main(argv=None):
    ap = argparse.ArgumentParser(prog="repo_order.py")
    ap.add_argument("mode", choices=("check", "fix", "family"))
    ap.add_argument("--sun", help="the Sun whose order is meant (default: /var/lib/sunshine/flavor)")
    ap.add_argument("--conf", default=os.environ.get("SUNSHINE_PACMAN_CONF", "/etc/pacman.conf"))
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args(argv)
    say = (lambda *_: None) if a.quiet else print
    fam = repo_order_for_sun(a.sun)
    try:
        if a.mode == "family":                        # the order of the family sections for the Sun, a tab, the repositories it switches on
            print(" ".join(fam) + "\t" + " ".join(sun_repos(a.sun)))
            return 0
        if a.mode == "check":
            with open(a.conf, newline="") as f:
                text = f.read()
            tops = top_ids()
            if check_text(text, tops, fam):
                say("the repository order is right: " + " ".join(repo_names(text)))
                return 0
            say("the repository order is wrong: " + " ".join(repo_names(text)) + "  (wanted: " + " ".join(repo_names(reorder(text, tops, fam)[0])) + ")")
            return 1
        changed, msg = fix_file(a.conf, family=fam)
        if changed:
            say("pacman.conf: " + msg)
        return 0
    except (OSError, RuntimeError, ValueError) as e:
        print(f"repo_order: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
