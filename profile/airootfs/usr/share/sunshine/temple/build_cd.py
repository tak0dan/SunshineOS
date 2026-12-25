#!/usr/bin/env python3
"""Build the Temple conversion CD from the fetched sources. Source files are copied, never run."""
import fnmatch
import json
import pathlib
import re
import shutil
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import redsea   # noqa: E402  (works both as temple.build_cd and as a script)

MAX_NAME = 37   # TempleOS directory entries
BAD_CHARS = re.compile(r'[^ !#&-),-.0-9@-\[\]-{}~]')  # TempleOS char_bmp_filename, ASCII part, without /; also no $ (DolDoc) or %
STATE = "/temple"       # where the converter keeps Undo.HC and the backups: payload must not touch it


def plan(manifest, sources_dir):
    """Return sorted (host file, target path under C:) pairs, or raise ValueError."""
    out, seen = [], {}
    for c in manifest:
        base = (HERE / "payload" if c["source"] == "local" else pathlib.Path(sources_dir) / c["source"]) / c["from"]
        if not base.is_dir():
            raise ValueError(f"{c['name']}: no directory {base}")
        for f in sorted(base.rglob("*")):
            rel = f.relative_to(base)
            if any(fnmatch.fnmatch(part, pat) for part in rel.parts for pat in c["exclude"]):
                continue
            if f.is_symlink():
                raise ValueError(f"{c['name']}: {rel} is a symlink")
            if f.is_dir():
                continue
            target = f"{c['to'].rstrip('/')}/{rel.as_posix()}"
            long = [p for p in target.split("/") if len(p) > MAX_NAME]
            if long:
                raise ValueError(f"{c['name']}: name over {MAX_NAME} characters: {long[0]}")
            if BAD_CHARS.search(target.replace("/", "")):
                raise ValueError(f"{c['name']}: TempleOS cannot hold the name {target}")
            low = target.lower()
            if low == STATE or low.startswith(STATE + "/"):
                raise ValueError(f"{c['name']}: {target} is in the converter's own directory")
            if low in seen:
                raise ValueError(f"{c['name']} and {seen[low]} both write {target}")
            parts = low.split("/")
            for i in range(2, len(parts)):      # a file and a directory cannot share a name
                if "/".join(parts[:i]) in seen:
                    raise ValueError(f"{c['name']}: {target} needs a directory where {seen['/'.join(parts[:i])]} has a file")
            if any(k.startswith(low + "/") for k in seen):
                raise ValueError(f"{c['name']}: {target} is a file where another component has a directory")
            seen[low] = c["name"]
            out.append((f, target))
    return sorted(out, key=lambda pair: pair[1])


def build(manifest, sources_dir, out_iso):
    files = plan(manifest, sources_dir)
    out_iso = pathlib.Path(out_iso)
    out_iso.parent.mkdir(parents=True, exist_ok=True)
    for c in manifest:
        if c["license"] == "none":
            print(f"warning: {c['name']} has no licence: keep this CD local, do not publish it", file=sys.stderr)
    with tempfile.TemporaryDirectory() as d:
        stage = pathlib.Path(d)
        for f in sorted((HERE / "cd").glob("*.HC")):
            shutil.copyfile(f, stage / f.name)
        for f, target in files:
            dest = stage / "Payload" / target.lstrip("/")
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(f, dest)
        (stage / "Files.TXT").write_text("".join(f"{t}\n" for _, t in files))
        redsea.build(stage, out_iso)
    return out_iso


if __name__ == "__main__":
    import fetch
    manifest = json.loads((HERE / "components.json").read_text())
    args = sys.argv[1:]
    only = args[args.index("--only") + 1].split(",") if "--only" in args else None
    if "--with-toom" not in args:   # TOOM has no licence: only on request, fetched from its author's repository
        manifest = [c for c in manifest if c["license"] != "none"]
    if only:    # shortcut: development builds
        manifest = [c for c in manifest if c["name"] in only]
    for name in sorted({c["source"] for c in manifest} - {"local"}):
        fetch.fetch(name)
    print(build(manifest, fetch.CACHE, [a for a in args if not a.startswith("--") and a != (only and ",".join(only))][0]))
