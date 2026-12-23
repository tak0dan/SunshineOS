#!/usr/bin/env python3
"""Build a Temple package repository (read by Sun/Pkg/Pkg.HC) from package sources.

SRC/<name>/<version>/DESC.txt (one line) and SRC/<name>/<version>/tree/<path under C:>
usage: pkgrepo.py SRC OUT   -> OUT/index.TXT, OUT/<name>-<version>.PKG, OUT/files/<name>-<version>/..."""
import hashlib
import pathlib
import shutil
import sys

NAME = __import__("re").compile(r"^[A-Za-z0-9_-]{1,20}$")


def build(src, out):
    src, out = pathlib.Path(src), pathlib.Path(out)
    index = {}
    key = lambda v: [int(x) for x in v.name.replace("_", ".").split(".") if x.isdigit()] or [0]    # 10.0 is above 9.0
    for pdir in sorted(p for p in src.iterdir() if p.is_dir()):
        for vdir in sorted((v for v in pdir.iterdir() if v.is_dir()), key=key):
            name, ver = pdir.name, vdir.name
            if not NAME.match(name) or not NAME.match(ver.replace(".", "_")):
                raise ValueError(f"bad package name or version: {name} {ver}")
            lines = []
            for f in sorted((vdir / "tree").rglob("*")):
                if f.is_symlink():
                    raise ValueError(f"{f} is a symlink")
                if f.is_file():
                    rel = "/" + f.relative_to(vdir / "tree").as_posix()
                    if ".." in rel or max(map(len, rel.split("/"))) > 37 or f.name.lower().endswith(".z"):
                        raise ValueError(f"TempleOS cannot take {rel}")
                    data = f.read_bytes()
                    lines.append(f"file\t{rel}\t{len(data)}\t{hashlib.sha256(data).hexdigest()}\n")
                    dest = out / "files" / f"{name}-{ver}" / rel.lstrip("/")
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    dest.write_bytes(data)
            pkg = "".join(lines).encode()
            (out / f"{name}-{ver}.PKG").write_bytes(pkg)
            desc = (vdir / "DESC.txt").read_text().strip()
            index[name] = (name, ver, hashlib.sha256(pkg).hexdigest(), desc)
    (out / "index.TXT").write_text("".join("\t".join(i) + "\n" for i in index.values()))


if __name__ == "__main__":
    shutil.rmtree(sys.argv[2], ignore_errors=True)
    pathlib.Path(sys.argv[2]).mkdir(parents=True)
    build(sys.argv[1], sys.argv[2])
