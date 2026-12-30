#!/usr/bin/env python3
"""debrepack: repack a .deb/.rpm into a reviewable PKGBUILD + normal pacman package.

Part of sunshine-repack, see docs/DEB-RPM-REPACK.md. Reuses bsdtar (reads ar/rpm/cpio), rpm (metadata),
pacman -F (dependency lookup), makepkg, namcap. Nothing from the package is ever executed.
  debrepack.py FILE [--out DIR] [--build] [--install] [--allow-unresolved]
Exit codes: 0 ok, 2 refused (reason on stderr), 1 tool error.
"""
import argparse, hashlib, os, re, shlex, shutil, subprocess, sys, tarfile, tempfile
from pathlib import Path

# Debian / Fedora name -> Arch name. "" = ignore. Unlisted names are accepted only if Arch has a package of that exact name.
DEP_MAP = {
    "libc6": "glibc", "libc-bin": "glibc", "libstdc++6": "gcc-libs", "libgcc-s1": "gcc-libs", "libgcc1": "gcc-libs",
    "zlib1g": "zlib", "libssl3": "openssl", "libssl3t64": "openssl", "libcurl4": "curl", "libbz2-1.0": "bzip2",
    "liblzma5": "xz", "libsqlite3-0": "sqlite", "libncurses6": "ncurses", "libtinfo6": "ncurses", "libreadline8": "readline",
    "python3": "python", "python3-minimal": "python", "perl": "perl", "perl-base": "perl", "perl-interpreter": "perl", "perl-Encode": "perl", "perl-Getopt-Long": "perl", "perl-File-Temp": "perl",
    "ca-certificates": "ca-certificates", "coreutils": "coreutils", "bash": "bash", "dash": "dash", "sh": "bash",
    "glibc": "glibc", "libstdc++": "gcc-libs", "libgcc": "gcc-libs", "openssl-libs": "openssl", "zlib-ng-compat": "zlib",
    "dpkg": "", "base-files": "", "lsb-base": "", "init-system-helpers": "", "filesystem": "", "setup": "",
}
ROOTS = ("usr", "etc", "opt", "var")
# Longest prefix first. Debian/Fedora layouts folded into Arch's usr-merge.
REMAP = (("usr/lib/x86_64-linux-gnu/", "usr/lib/"), ("usr/lib64/", "usr/lib/"), ("usr/libexec/", "usr/lib/"),
         ("usr/sbin/", "usr/bin/"), ("usr/games/", "usr/bin/"), ("lib64/", "usr/lib/"), ("lib/", "usr/lib/"),
         ("sbin/", "usr/bin/"), ("bin/", "usr/bin/"))
REFUSE_PATHS = (  # (regex on the final path, reason)
    (r"\.ko(\.[gxz]+|\.zst)?$", "kernel module"), (r"^usr/lib/modules/|^usr/src/[^/]+/dkms\.conf$|/dkms\.conf$", "kernel module / DKMS"),
    (r"^etc/(pam\.d|security|sudoers|sudoers\.d|ld\.so\.conf\.d|cron[^/]*|polkit-1)(/|$)", "touches login/privilege/loader config"),
    (r"^etc/(passwd|shadow|group|gshadow)$", "touches account databases"), (r"^usr/lib/security/", "PAM module"),
    (r"^usr/local(/|$)|^boot/", "outside package scope"))
WARN_PATHS = ((r"^usr/lib/systemd/(system|user)/", "systemd unit: installed but NOT enabled"), (r"^usr/lib/udev/rules\.d/", "udev rule runs as root on hardware events"),
              (r"^etc/profile\.d/|^etc/xdg/autostart/", "runs in every login/session"), (r"^usr/share/dbus-1/system", "system D-Bus service"))
# Maintainer-script lines that pacman hooks already do (or that are boilerplate). Anything else makes the script risky.
BENIGN = re.compile(r"^(#.*|set -e|exit 0|:|true|case \"?\$1\"? in|configure\)|\*\)|;;|esac|fi|if \[ [^;&|`()<>]* \]|then|"
                    r"(/sbin/|/usr/bin/)?ldconfig|update-(desktop|mime)-database [\w/. -]*|gtk-update-icon-cache [\w/. -]*|glib-compile-schemas [\w/. -]*|fc-cache( -f)?)$")


class Refused(Exception):
    pass


def parse_control(text):
    """RFC822-ish deb control stanza -> {Field: value}; continuation lines are folded in."""
    out, key = {}, None
    for line in text.splitlines():
        if not line.strip():
            break
        if line[0] in " \t" and key:
            out[key] += "\n" + line.strip()
        elif ":" in line:
            key, _, val = line.partition(":")
            out[key.strip()] = val.strip()
    return out


def deb_dep_groups(field):
    """'a (>= 1), b | c:any' -> [['a'], ['b', 'c']]. Versions dropped (minimum-or-higher is Arch's rolling reality)."""
    groups = []
    for part in (field or "").split(","):
        names = [re.sub(r"[\(\[<].*$", "", alt).strip().split(":")[0] for alt in part.split("|")]
        if any(names):
            groups.append([n for n in names if n])
    return groups


def classify_rpm_req(line):
    """One `rpm --requires` line -> (kind, value): pkg | file | soname | skip."""
    name = line.strip().split()[0] if line.strip() else ""
    if not name or name.startswith(("rpmlib(", "config(", "(")):
        return ("skip", None)
    if name.startswith("/"):
        return ("file", name)
    m = re.match(r"(lib[^()]*\.so[^()]*)\(", name) or re.match(r"(lib[^()]*\.so[^()]*)$", name)
    if m:
        return ("soname", m.group(1))
    if re.match(r"(perl|python3dist|python3\.\d+dist|pkgconfig|cmake)\(", name) or name.startswith("python(abi)"):
        base = name.split("(")[0]
        return ("pkg", {"perl": "perl", "python(abi)": "python"}.get(base, "python" if base.startswith("python") else ""))
    return ("pkg", name)


def convention(name):
    """Naming-convention guess for libs the table lacks: Debian libfoo-bar-perl / python3-foo -> Arch perl-foo-bar / python-foo."""
    m = re.fullmatch(r"lib(.+)-perl", name) or re.fullmatch(r"perl\((.+)\)", name)
    if m:
        return "perl-" + m.group(1).lower().replace("::", "-")
    m = re.fullmatch(r"perl-([A-Z].*)", name)  # Fedora module package: Arch uses lowercase names
    if m:
        return "perl-" + m.group(1).lower()
    m = re.fullmatch(r"python3?-(.+)", name)
    return "python-" + m.group(1) if m else None


def map_deps(groups, exists, file_owner=lambda p: None):
    """groups: [[(kind, value) alternatives]] -> (arch names sorted, unresolved list). exists(name)->bool, file_owner(path)->pkg|None."""
    ok, bad = set(), []
    for group in groups:
        hit = None
        for kind, val in group:
            if kind == "skip":
                hit = ""
            elif kind in ("file", "soname"):
                hit = file_owner(val)
            elif val in DEP_MAP:
                hit = DEP_MAP[val]
            elif val == "" or exists(val):
                hit = val
            elif convention(val) and exists(convention(val)):
                hit = convention(val)
            if hit is not None:
                break
        if hit is None:
            bad.append(" | ".join(v + (f" (try AUR: {convention(v)})" if convention(v) else "") for _, v in group))
        elif hit:
            ok.add(hit)
    return sorted(ok), bad


def risky_script_lines(text):
    """Lines of a maintainer script that are not known-benign boilerplate."""
    lines = [re.sub(r"\s*(;;|; then)$", lambda m: "\nthen" if m.group(1) == "; then" else "", l.strip()) for l in text.splitlines()]
    return [l for x in lines for l in x.split("\n") if l and not BENIGN.match(l)]


def remap(name):
    """Archive path -> final Arch path, or None when it lands outside usr/etc/opt/var."""
    n = name.removeprefix("./").lstrip("/").rstrip("/")
    if n in ("", "."):
        return "."
    if ".." in n.split("/"):
        return None
    for src, dst in REMAP:
        if (n + "/").startswith(src):
            n = dst + n[len(src):]
            break
    return n if n.split("/")[0] in ROOTS else None


def plan_members(members):
    """-> (kept [(TarInfo, newname)], refusals, warnings). Pure: looks only at tar metadata."""
    kept, refuse, warn, seen = [], [], [], {}
    for m in members:
        new = remap(m.name)
        if new == ".":  # archive root entry
            continue
        if new is None:
            refuse.append(f"{m.name}: path outside usr/etc/opt/var (or traversal)")
            continue
        if m.mode & 0o6000:
            refuse.append(f"{m.name}: setuid/setgid bit")
        if any("capability" in k for k in m.pax_headers):
            refuse.append(f"{m.name}: file capabilities")
        if m.ischr() or m.isblk() or m.isfifo():
            refuse.append(f"{m.name}: device/fifo node")
        for rx, why in REFUSE_PATHS:
            if re.search(rx, new):
                refuse.append(f"{m.name}: {why}")
        for rx, why in WARN_PATHS:
            if re.search(rx, new) and m.isfile():
                warn.append(f"{new}: {why}")
        if new in seen and not m.isdir():
            refuse.append(f"{m.name}: collides with {seen[new]} after usr-merge")
        seen[new] = m.name
        kept.append((m, new))
    return kept, refuse, warn


def pkg_version(version, release=None, epoch=None):
    """Debian 'E:up-stream-REV' or rpm (version, release, epoch) -> (epoch, pkgver, pkgrel). pkgver may not hold '-' or ':'."""
    if release is None:
        epoch, _, version = version.rpartition(":") if ":" in version else (None, "", version)
        version, _, release = version.rpartition("-") if "-" in version else (version, "", "1")
    pkgver = re.sub(r"[-:/\s]", "_", version)
    rel = re.match(r"\d+", release or "")
    return (epoch if epoch and epoch not in ("0", "(none)") else None), pkgver, rel.group(0) if rel else "1"


def q(s):
    return shlex.quote(str(s))


def render_pkgbuild(m):
    """m: dict(pkgname, epoch, pkgver, pkgrel, pkgdesc, url, arch, license, depends, payload, sha256, origin, origsha, conffiles, warnings)."""
    lines = [f"# Generated by debrepack from {m['origin']} (sha256 {m['origsha']}). UNVERIFIED THIRD-PARTY BINARY: review before use."]
    lines += [f"# WARNING: {w}" for w in m["warnings"]]
    lines += [f"pkgname={q(m['pkgname'])}", f"pkgver={q(m['pkgver'])}", f"pkgrel={m['pkgrel']}"]
    if m["epoch"]:
        lines.append(f"epoch={m['epoch']}")
    lines += [f"pkgdesc={q(m['pkgdesc'][:200])}", f"arch=({q(m['arch'])})", f"url={q(m['url'])}", f"license=({q(m['license'])})",
              "depends=(" + " ".join(map(q, m["depends"])) + ")", f"conflicts=({q(m['orig_name'])})", f"provides=({q(m['orig_name'] + '=' + m['pkgver'])})",
              "options=(!strip !debug)", f"source=({q(m['payload'])})", f"sha256sums=({q(m['sha256'])})"]
    if m["conffiles"]:
        lines.append("backup=(" + " ".join(map(q, m["conffiles"])) + ")")
    lines += ["", "package() {", '  cp -a "$srcdir/payload/." "$pkgdir/"', "}", ""]
    return "\n".join(lines)


# ---- tool plumbing (not unit tested; proven in the container run) ----
def run(cmd, **kw):
    return subprocess.run(cmd, check=True, text=True, capture_output=True, **kw).stdout


def plain_tar(pkg, kind, dest, member):
    """Normalise whatever compression/container into one uncompressed tar via bsdtar (libarchive reads ar, rpm, xz, zst...)."""
    if kind == "rpm":
        run(["bsdtar", "-cf", dest, f"@{pkg}"])
        return
    src = subprocess.Popen(["bsdtar", "-xOf", pkg, member], stdout=subprocess.PIPE)
    dst = subprocess.run(["bsdtar", "-cf", dest, "@-"], stdin=src.stdout)
    if src.wait() or dst.returncode:
        raise Refused(f"cannot read {member} from {pkg}")


def pacman_exists(name):
    return subprocess.run(["pacman", "-Si", name], capture_output=True).returncode == 0


def pacman_file_owner(path):
    """Owner of a file or soname in the sync file DB (`pacman -Fy` first). Shortest package name wins; None if unknown."""
    key = path if path.startswith("/") and "/lib" not in path[:5] else os.path.basename(path)
    out = subprocess.run(["pacman", "-F", "--machinereadable", key.lstrip("/")], capture_output=True, text=True).stdout.splitlines()
    names = [l.split("\0")[1] for l in out if l.count("\0") >= 3]
    return min(names, key=lambda n: (len(n), n)) if names else None


def read_meta(pkg, kind, work):
    """-> (meta dict, dep groups, scripts {name: text}, conffiles). Reads metadata only."""
    scripts, conf = {}, []
    if kind == "deb":
        plain_tar(pkg, kind, f"{work}/control.tar", "control.tar*")
        with tarfile.open(f"{work}/control.tar") as t:
            files = {m.name.removeprefix("./"): t.extractfile(m).read().decode("utf-8", "replace") for m in t if m.isfile()}
        c = parse_control(files["control"])
        for s in ("preinst", "postinst", "prerm", "postrm", "config", "templates", "triggers"):
            if s in files:
                scripts[s] = files[s]
        conf = [l.strip().lstrip("/") for l in files.get("conffiles", "").splitlines() if l.strip()]
        groups = [[("pkg", n) for n in g] for g in deb_dep_groups(c.get("Pre-Depends", "") + "," + c.get("Depends", ""))]
        epoch, pkgver, pkgrel = pkg_version(c["Version"])
        arch = {"all": "any", "amd64": "x86_64", "arm64": "aarch64"}.get(c.get("Architecture"))
        meta = dict(orig_name=c["Package"], desc=c.get("Description", "").split("\n")[0], url=c.get("Homepage", ""), license="LicenseRef-unknown", arch=arch, rawarch=c.get("Architecture"))
    else:
        f = run(["rpm", "-qp", "--nosignature", "--qf", "%{NAME}\\n%{EPOCH}\\n%{VERSION}\\n%{RELEASE}\\n%{ARCH}\\n%{SUMMARY}\\n%{URL}\\n%{LICENSE}\\n", pkg]).split("\n")
        epoch, pkgver, pkgrel = pkg_version(f[2], f[3], f[1])
        arch = {"noarch": "any", "x86_64": "x86_64", "aarch64": "aarch64"}.get(f[4])
        meta = dict(orig_name=f[0], desc=f[5], url="" if f[6] == "(none)" else f[6], license=f[7] if re.fullmatch(r"[\w.+-]+( (AND|OR|WITH) [\w.+-]+)*", f[7]) else "LicenseRef-unknown", arch=arch, rawarch=f[4])
        groups = [[classify_rpm_req(l)] for l in run(["rpm", "-qp", "--nosignature", "--requires", pkg]).splitlines()]
        cur = None
        for l in run(["rpm", "-qp", "--nosignature", "--scripts", pkg]).splitlines():
            h = re.match(r"(\w+) scriptlet( \(using .*\))?:$", l)
            if h:
                cur = scripts.setdefault(h.group(1), "")
                key = h.group(1)
            elif cur is not None:
                scripts[key] += l + "\n"
        conf = [l.lstrip("/") for l in run(["rpm", "-qpc", "--nosignature", pkg]).splitlines() if l.startswith("/etc/")]
    meta.update(epoch=epoch, pkgver=pkgver, pkgrel=pkgrel)
    return meta, groups, scripts, conf


def convert(pkg, out, allow_unresolved=False):
    pkg = Path(pkg).resolve()
    kind = {".deb": "deb", ".rpm": "rpm"}.get(pkg.suffix)
    if not kind:
        raise Refused("only .deb and .rpm are handled")
    out = Path(out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    if shutil.which("setfacl"):
        subprocess.run(["setfacl", "-k", str(out)])  # the parent's default ACL must not leak into package file modes (see 0.9-106)
    work = Path(tempfile.mkdtemp(prefix="debrepack-"))
    try:
        meta, groups, scripts, conf = read_meta(str(pkg), kind, str(work))
        name = re.sub(r"[^a-z0-9@._+-]", "-", meta["orig_name"].lower()).lstrip("-.")
        refuse = []
        if not meta["arch"]:
            refuse.append(f"architecture {meta['rawarch']} is not supported here")
        for s, body in scripts.items():
            if s in ("config", "templates", "triggers") or s.startswith("trigger"):
                refuse.append(f"{s}: debconf/trigger machinery is not translated")
            elif risky := risky_script_lines(body):
                refuse.append(f"maintainer script {s} does more than pacman hooks do: " + "; ".join(risky[:4]))
        plain_tar(str(pkg), kind, f"{work}/data.tar", "data.tar*")
        with tarfile.open(f"{work}/data.tar") as t:
            kept, r2, warn = plan_members(t.getmembers())
            refuse += r2
            elf = False
            for m, _ in kept:
                if m.isfile() and m.size > 3 and t.extractfile(m).read(4) == b"\x7fELF":
                    elf = True
                    break
        if elf:
            warn.append("contains native ELF binaries: built against Debian/Fedora libraries, check `namcap`/`ldd` before trusting")
        deps, bad = map_deps(groups, pacman_exists, pacman_file_owner)
        if bad and not allow_unresolved:
            refuse.append("unresolved dependencies (no Arch equivalent found): " + ", ".join(bad) + " (use --allow-unresolved to drop them)")
        elif bad:
            warn.append("dropped unresolved dependencies: " + ", ".join(bad))
        if refuse:
            raise Refused("\n".join("  - " + r for r in refuse))
        # Payload: sanitised tree (owner 0:0, remapped paths) as one tar.gz, the only makepkg source.
        payload = f"{name}-{meta['pkgver']}-payload.tar.gz"
        with tarfile.open(f"{work}/data.tar") as src, tarfile.open(out / payload, "w:gz") as dst:
            lic = f"usr/share/licenses/{name}-{kind}"
            for m, new in kept:
                new_m = m.replace(name="payload/" + new, uid=0, gid=0, uname="", gname="", deep=False)
                new_m.pax_headers = {}
                if m.issym() or m.islnk():
                    tgt = remap(m.linkname) if m.linkname.startswith("/") else m.linkname
                    new_m.linkname = ("/" + tgt) if m.issym() and m.linkname.startswith("/") and tgt else (("payload/" + (remap(m.linkname) or m.linkname)) if m.islnk() else m.linkname)
                dst.addfile(new_m, src.extractfile(m) if m.isfile() else None)
                if kind == "deb" and re.fullmatch(r"usr/share/doc/[^/]+/copyright", new):
                    cp = new_m.replace(name=f"payload/{lic}/copyright", deep=False)
                    dst.addfile(cp, src.extractfile(m))
        pb = render_pkgbuild(dict(meta, pkgname=f"{name}-{kind}", pkgdesc=meta["desc"] or name, url=meta["url"], depends=deps, payload=payload,
                                  sha256=hashlib.sha256((out / payload).read_bytes()).hexdigest(), origin=pkg.name,
                                  origsha=hashlib.sha256(pkg.read_bytes()).hexdigest(), conffiles=[c for c in conf if remap(c)], warnings=warn))
        (out / "PKGBUILD").write_text(pb)
        return out, warn
    finally:
        shutil.rmtree(work, ignore_errors=True)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("file")
    ap.add_argument("--out", default=None)
    ap.add_argument("--build", action="store_true", help="run makepkg (no network if unshare works)")
    ap.add_argument("--install", action="store_true", help="build, then pacman -U via sudo")
    ap.add_argument("--allow-unresolved", action="store_true")
    a = ap.parse_args(argv)
    print("UNVERIFIED THIRD-PARTY PACKAGE: contents are repacked as-is, nothing is run at conversion time.", file=sys.stderr)
    try:
        out, warn = convert(a.file, a.out or tempfile.mkdtemp(prefix="debrepack-out-", dir=os.environ.get("XDG_CACHE_HOME") or "/var/tmp"), a.allow_unresolved)
    except Refused as e:
        print(f"REFUSED:\n{e}\nSafer: Flatpak/AppImage from upstream, or distrobox with the original distro.", file=sys.stderr)
        return 2
    for w in warn:
        print("warning:", w, file=sys.stderr)
    print(f"PKGBUILD written to {out}")
    if a.build or a.install:
        try:
            return build(out, a.install)
        except subprocess.CalledProcessError as e:
            print(f"failed: {' '.join(e.cmd[:3])} exited {e.returncode}", file=sys.stderr)
            return 1
    return 0


def build(out, install):
    mk = ["makepkg", "-fd", "--noconfirm"]  # -d: runtime deps are pacman's job at install time
    if shutil.which("unshare") and subprocess.run(["unshare", "-Un", "--map-user=" + str(os.getuid()), "--map-group=" + str(os.getgid()), "true"], capture_output=True).returncode == 0:
        mk = ["unshare", "-Un", "--map-user=" + str(os.getuid()), "--map-group=" + str(os.getgid())] + mk
    else:
        print("warning: could not unshare the network; building without network sandbox", file=sys.stderr)
    subprocess.run(mk, cwd=out, check=True)
    built = sorted(out.glob("*.pkg.tar.*"))[-1]
    print(f"built {built}")
    if install:
        subprocess.run(["sudo", "pacman", "-U", str(built)], check=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
