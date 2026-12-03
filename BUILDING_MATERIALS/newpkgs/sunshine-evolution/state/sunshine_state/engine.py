"""fetch and verify -> resolve and plan -> preflight -> download -> restore point -> converge (journaled) -> commit."""
from __future__ import annotations

import contextlib
import fcntl
import glob
import os
import shutil
import time
import urllib.parse
import urllib.request

from . import actions, manifest, restore
from .journal import Journal
from .ledger import Ledger
from .packages import Blocked, Pacman
from .trust import Trust
from .util import StateError, crash_point, makedirs, read_bytes, read_json, remove, run, sha256_bytes, write_atomic, write_json

MAX_BLOB = 32 << 20


class Units:
    def __init__(self, root="/"):
        self.prefix = ["systemctl"] + (["--root", root] if os.path.realpath(root) != "/" else [])

    def is_enabled(self, name):
        out = run(self.prefix + ["is-enabled", name], timeout=60).stdout.strip()
        if out.startswith("enabled") or out == "alias":
            return True
        if out in ("disabled", "linked", "masked", "indirect"):
            return False
        return None if out in ("", "not-found") else True if out == "static" else None

    def set(self, name, enabled):
        r = run(self.prefix + ["enable" if enabled else "disable", name], timeout=120)
        if r.returncode:
            raise StateError(f"systemctl could not {'enable' if enabled else 'disable'} {name}: {r.stderr.strip()[-200:]}")


def free_mb(path: str) -> int:
    while not os.path.exists(path):
        path = os.path.dirname(path)
    return shutil.disk_usage(path).free // 1_000_000


class Context:
    def __init__(self, root="/", pacman=None, units=None, snapshots=None, free=free_mb):
        self.root = os.path.realpath(root or "/")
        join = lambda p: os.path.join(self.root, p)
        self.state_dir = join("var/lib/sunshine/state")
        self.config_dir = join("etc/sunshine/state")
        self.pacman = pacman or Pacman(self.root)
        self.units = units or Units(self.root)
        self.snapshots = snapshots or restore.Snapshots(self.root)
        self.free = free
        self.trust = Trust(os.path.join(self.state_dir, "trust"), join("usr/share/sunshine-state"),
                           pins_files=(join("usr/share/repo-keys/sunshine.pins"), join("etc/repo-keys/sunshine.pins")),
                           keyring_files=tuple(sorted(glob.glob(join("usr/share/pacman/keyrings/sunshine-*.gpg")))))
        self.ledger = Ledger(self.state_dir)

    def handed_over(self, path):
        return (self.root == "/" and shutil.which("sunshine-handoff") is not None
                and run(["sunshine-handoff", "blocked", path], timeout=60).returncode == 0)

    def ledger_blob(self, digest, tx):
        return self.ledger.base(digest)

    def installed(self):
        return read_json(os.path.join(self.state_dir, "installed.json"))

    def pending_id(self):
        raw = read_bytes(os.path.join(self.state_dir, "pending"))
        return raw.decode().strip() if raw else None

    def history(self):
        base = os.path.join(self.state_dir, "tx")
        return sorted(os.listdir(base)) if os.path.isdir(base) else []

    @contextlib.contextmanager
    def lock(self):
        makedirs(self.state_dir, 0o755)
        with open(os.path.join(self.state_dir, "lock"), "w") as f:
            try:
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError:
                raise StateError("another Sunshine update is running") from None
            self.ledger = Ledger(self.state_dir)
            yield


class Transaction:
    """One directory holding everything needed to finish or undo the change, with no network: frozen plan, payload, old contents."""

    def __init__(self, ctx, txid):
        self.ctx, self.id = ctx, txid
        self.dir = os.path.join(ctx.state_dir, "tx", txid)
        self.journal = Journal(os.path.join(self.dir, "journal.jsonl"))
        self.clear_stale_lock = False
        self.notes: list[str] = []

    def store(self, data: bytes) -> str:
        digest = sha256_bytes(data)
        path = os.path.join(self.dir, "blobs", digest)
        if not os.path.exists(path):
            write_atomic(path, data, 0o600)
        return digest

    def load(self, digest: str) -> bytes:
        data = read_bytes(os.path.join(self.dir, "blobs", digest))
        if data is None or sha256_bytes(data) != digest:
            raise StateError(f"the transaction's saved content {digest[:12]} is missing or damaged")
        return data

    payload = load

    def write_extra(self, name, obj):
        write_json(os.path.join(self.dir, name), obj)

    def read_extra(self, name):
        return read_json(os.path.join(self.dir, name))

    def save_for_person(self, path, data):
        write_atomic(os.path.join(self.ctx.state_dir, "saved", self.id, path.lstrip("/")), data, 0o600)

    def note(self, text):
        self.notes.append(text)

    def plan(self):
        plan = self.read_extra("plan.json")
        if plan is None or plan["digest"] != actions.step_digest(plan["body"]):
            raise StateError(f"the plan of transaction {self.id} is missing or damaged")
        return plan["body"]

    def actions(self):
        return [actions.KINDS[s["kind"]](self.ctx, self, s) for s in self.plan()["actions"]]


# ----------------------------------------------------------------------------------------------------------------- fetching
class Source:
    """A directory or an https URL holding target.json, target.json.sig and payload/<sha256>."""

    def __init__(self, where: str):
        self.where = where.rstrip("/")
        scheme = urllib.parse.urlparse(where).scheme
        if scheme not in ("", "https", "file"):
            raise StateError("releases are fetched over https or from a local directory only")
        self.url = scheme == "https"
        if scheme == "file":
            self.where = urllib.parse.urlparse(self.where).path

    def get(self, name: str, limit: int = MAX_BLOB) -> bytes:
        try:
            if self.url:
                with urllib.request.urlopen(f"{self.where}/{name}", timeout=60) as r:
                    if not r.geturl().startswith("https://"):
                        raise StateError("the download was redirected away from https")
                    data = r.read(limit + 1)
            else:
                with open(os.path.join(self.where, name), "rb") as f:
                    data = f.read(limit + 1)
        except (OSError, ValueError) as e:
            raise StateError(f"could not read {name} from the release source: {e}") from None
        if len(data) > limit:
            raise StateError(f"{name} is unreasonably large")
        return data


# ----------------------------------------------------------------------------------------------------------------- planning
def build_actions(ctx, m, pkgplan, require, tombstones, replace_conflicts):
    out = [{"id": "restorepoint", "kind": "restorepoint", "serial": m["serial"]}]
    if pkgplan["packages"] or require:
        out.append({"id": "packages", "kind": "packages", "plan": pkgplan, "require": require, "replace_conflicts": replace_conflicts})
    if tombstones:
        out.append({"id": "remove-packages", "kind": "remove_packages", "names": tombstones})
    done = ctx.ledger.data.get("steps", {})
    steps = [s for s in m["steps"] if done.get(s["id"]) != actions.step_digest(s)]       # a step acts once; later your choice wins
    for s in steps:
        if s["type"] == "mkdir" and applies(ctx, s):
            out.append({"id": "step-" + s["id"], "kind": "mkdir", "step": s})
    for i, f in enumerate(m["files"]):
        spec = {"id": f"file-{i}", "kind": "file", "path": f["path"], "file": f}
        if f["class"] != "user":
            spec["mode"] = f["mode"]
        out.append(spec)
    for i, t in enumerate(m["file_tombstones"]):
        out.append({"id": f"drop-{i}", "kind": "file_tombstone", "path": t["path"], "file": t})
    # conditions are evaluated against the state BEFORE the update, so the plan is frozen and the same after an interruption
    for s in steps:
        if s["type"] in ("set_key", "replace_line") and applies(ctx, s):
            out.append({"id": "step-" + s["id"], "kind": "edit", "step": s})
    for s in steps:
        if s["type"] == "unit" and applies(ctx, s):
            out.append({"id": "step-" + s["id"], "kind": "unit", "step": s})
    return out


def applies(ctx, step):
    if "when_package" in step and step["when_package"] not in ctx.pacman.installed():
        return False
    if "when_path" in step and not os.path.lexists(os.path.join(ctx.root, step["when_path"].lstrip("/"))):
        return False
    return True


def plan_packages(ctx, m, workdir):
    have = ctx.pacman.installed()
    seen = ctx.ledger.data["packages"]
    require = ctx.pacman.unsatisfied(list(m["packages"]["required"]))                       # a variant providing the name is fine
    require += [n for n in m["packages"]["default"] if n not in seen and n not in have]     # a default you removed stays removed
    dead = {t["name"]: t for t in m["packages"]["tombstones"]}
    require_all = list(m["packages"]["required"]) + [n for n in require if n not in m["packages"]["required"]]
    targets = [n for n in require if n not in have]
    targets += [t["replaced_by"] for t in dead.values() if t["name"] in have and t.get("replaced_by") and t["replaced_by"] not in have]
    pkgplan = ctx.pacman.resolve(workdir, sorted(set(targets)))
    unexpected = [n for n in pkgplan["conflicts"] if n not in dead]
    planned = {p["name"] for p in pkgplan["packages"]}
    removable, kept = [], []
    for name in sorted(dead):
        if name not in have or name in pkgplan["conflicts"]:
            continue
        needed_by = [x for x in ctx.pacman.required_by(name) if x not in dead and x not in planned]
        if needed_by:
            kept.append(f"{name} is kept: {', '.join(needed_by[:5])} need(s) it")
        else:
            removable.append(name)
    return pkgplan, require_all, removable, unexpected, bool(pkgplan["conflicts"]) and not unexpected, kept


# ----------------------------------------------------------------------------------------------------------------- preflight
def preflight(ctx, tx, m, specs, unexpected):
    """-> (blockers, warnings, previews). Read-only."""
    blockers, warnings, previews = [], [], []
    p = ctx.pacman
    if os.path.exists(p.lock_path()):
        blockers.append("the pacman lock exists: a package tool is running, or one was cut off (see sunshine-fix-pacman)")
    if ctx.root == "/":
        if os.path.exists("/run/archiso"):
            blockers.append("this is the live system")
        cmdline = (read_bytes("/proc/cmdline") or b"").decode()
        if "/.snapshots/" in cmdline:
            blockers.append("the system is booted from a restore point: restore it first")
        if shutil.which("sunshine-preflight"):
            r = run(["sunshine-preflight"], timeout=600)
            if r.returncode == 2:
                blockers.append("sunshine-preflight reports a blocker:\n" + r.stdout)
    if unexpected:
        blockers.append("new packages conflict with installed ones that this release does not replace: " + ", ".join(unexpected))

    limits = m["limits"]
    pkgs = next((s["plan"]["packages"] for s in specs if s["kind"] == "packages"), [])
    download = sum(x["size"] for x in pkgs) // 1_000_000
    boot = restore.boot_size(ctx.root) // 1_000_000 + 1
    need_root = limits["root_free_mb"] + download * 4 + boot * 2            # download, unpacked files, the boot copy
    if ctx.free(ctx.root) < need_root:
        blockers.append(f"{ctx.free(ctx.root)} MB free on /, this update needs {need_root} MB")
    kernel = any(x["name"].startswith(("linux", "nvidia", "mkinitcpio", "grub", "systemd", "amd-ucode", "intel-ucode")) for x in pkgs)
    for rel, key in (("boot", "boot_free_mb"), ("boot/efi", "esp_free_mb"), ("efi", "esp_free_mb")):
        path = os.path.join(ctx.root, rel)
        if os.path.isdir(path) and kernel and ctx.free(path) < limits[key]:
            blockers.append(f"{ctx.free(path)} MB free on /{rel}, at least {limits[key]} MB are needed for a kernel or boot update")

    snapshot = ctx.snapshots.available()
    if pkgs:
        have = p.installed()
        gone = [x["name"] for x in pkgs if x["name"] in have and not p.cached(x["name"], have[x["name"]])]
        if gone:
            text = f"the old version of {len(gone)} package(s) is not cached ({', '.join(gone[:5])}): they cannot be downgraded"
            (warnings if snapshot else blockers).append(text + ("; only the snapshot can undo this" if snapshot else
                                                                " and there is no file-system restore point"))
    if not snapshot:
        warnings.append("no file-system restore point is available: only this tool's own undo protects this update")

    for action in tx_actions(ctx, tx, specs):
        try:
            if isinstance(action, actions.Write):
                path = action.path()
                d = action.preview()
                previews.append((path, d["outcome"]))
                f = action.spec.get("file", {})
                if action.kind == "file" and f.get("class") != "user" and d["content"] is not None:
                    owner = p.owner(path) if os.path.lexists(action.full()) else None
                    if owner and owner != f.get("overrides_package"):
                        blockers.append(f"{path} belongs to the package {owner}: the release may not take it over")
        except StateError as e:
            # an edit of a file that this same update creates (a package, or a shipped file) cannot be previewed yet
            shipped = any(f["path"] == action.path() for f in m["files"]) and action.kind == "edit"
            if not (shipped or (pkgs and not os.path.lexists(os.path.join(ctx.root, action.path().lstrip("/"))))):
                blockers.append(str(e))
    return blockers, warnings, previews


def tx_actions(ctx, tx, specs):
    return [actions.KINDS[s["kind"]](ctx, tx, s) for s in specs]


# ----------------------------------------------------------------------------------------------------------------- apply
def prepare_transaction(ctx, source, channel=None, allow_expired=False, now=None):
    """Everything up to (not including) the first change of the system. Returns (tx, manifest, report)."""
    src = Source(source)
    data = src.get("target.json", 4 << 20)
    signature = src.get("target.json.sig", 1 << 20)
    # trust first, content second: nothing of an unverified release is interpreted beyond what the signature check needs
    m = manifest.parse(data)
    new_trust = ctx.trust.verify(m, data, signature, channel, now=now, allow_expired=allow_expired)

    number = 1 + max((int(x.split("-")[0]) for x in ctx.history()), default=0)
    txid = f"{number:06d}-{m['serial']}-{int(time.time())}"
    tx = Transaction(ctx, txid)
    makedirs(tx.dir, 0o755)
    try:
        write_atomic(os.path.join(tx.dir, "target.json"), data, 0o644)
        write_atomic(os.path.join(tx.dir, "target.json.sig"), signature, 0o644)
        for digest in manifest.payload_digests(m):
            blob = src.get("payload/" + digest)
            if sha256_bytes(blob) != digest:
                raise StateError(f"the payload file {digest[:12]} does not match the signed release: refusing it")
            tx.store(blob)
        pkgplan, require, tombstones, unexpected, replace, kept = plan_packages(ctx, m, tx.dir)
        specs = build_actions(ctx, m, pkgplan, require, tombstones, replace)
        blockers, warnings, previews = preflight(ctx, tx, m, specs, unexpected)
        body = {"actions": specs, "serial": m["serial"], "release": m["release"], "trust": new_trust,
                "required": m["packages"]["required"], "default": m["packages"]["default"],
                "key_files": m["keys"].get("files", []), "steps": {s["id"]: actions.step_digest(s) for s in m["steps"]}}
        tx.write_extra("plan.json", {"body": body, "digest": actions.step_digest(body)})
        report = {"blockers": blockers, "warnings": warnings + kept, "files": previews, "packages": pkgplan["packages"],
                  "remove": tombstones}
        return tx, m, report
    except BaseException:
        shutil.rmtree(tx.dir, ignore_errors=True)
        raise


def check(ctx, source, **kw):
    """What would happen. Nothing on the system changes."""
    with ctx.lock():
        require_no_pending(ctx)
        tx, m, report = prepare_transaction(ctx, source, **kw)
        shutil.rmtree(tx.dir)
        return {"release": m["release"], "serial": m["serial"], **report}


def require_no_pending(ctx):
    if ctx.pending_id():
        raise StateError("an earlier update is not finished: run `sunshine-state resume` (finish it) or `sunshine-state rollback`")


def apply(ctx, source, log=print, auto_rollback=True, **kw):
    with ctx.lock():
        require_no_pending(ctx)
        tx, m, report = prepare_transaction(ctx, source, **kw)
        try:
            for w in report["warnings"]:
                log("warning: " + w)
            if report["blockers"]:
                raise StateError("the update is not started:\n  " + "\n  ".join(report["blockers"]))
            pk = next((s["plan"] for s in tx.plan()["actions"] if s["kind"] == "packages"), None)
            if pk:
                log(f"downloading {len(pk['packages'])} package(s)")
                ctx.pacman.download(tx.dir, pk)
            tx.journal.add("begin", serial=m["serial"])
            tx.write_extra("before.json", {"ledger": ctx.ledger.data, "installed": ctx.installed()})
            write_atomic(os.path.join(ctx.state_dir, "pending"), tx.id.encode(), 0o644)
        except BaseException:
            shutil.rmtree(tx.dir, ignore_errors=True)
            raise
        crash_point("begin")
        return execute(ctx, tx, log, auto_rollback)


def execute(ctx, tx, log, auto_rollback):
    try:
        todo = tx.actions()
        for action in todo:
            run_action(tx, action, log)
        crash_point("before-commit")
        commit(ctx, tx, todo)
    except Blocked as e:
        raise Blocked(f"{e}\nThe update is paused, not lost: `sunshine-state resume` continues it, `sunshine-state rollback` undoes it.")
    except Exception as e:
        tx.journal.add("failed", error=str(e)[:2000])
        if not auto_rollback:
            raise StateError(f"the update failed: {e}\nRun `sunshine-state resume` to try again or `sunshine-state rollback`.") from e
        log(f"the update failed: {e}\nputting the previous state back")
        problems = do_rollback(ctx, tx, log)
        if problems:
            raise StateError(f"the update failed ({e}) and the rollback is INCOMPLETE:\n  " + "\n  ".join(problems)) from e
        raise StateError(f"the update failed and was rolled back: {e}") from e
    report = summary(tx)
    log(f"release {tx.plan()['release']} is installed and verified")
    return report


def run_action(tx, action, log):
    status = tx.journal.status(action.id)
    if status == "verified":
        return                                    # all verified actions are observed once more by commit()
    if status in ("pending", "undone"):
        prep = action.prepare()
        tx.journal.add("prepared", action.id, prep=prep)
    else:
        prep = tx.journal.last(action.id, "prepared")["prep"]
    crash_point(f"prepared:{action.id}")
    # "applying" (or "failed") means the change may be half done: it is never accepted just because it looks right
    interrupted = tx.journal.last(action.id, "applying") is not None and status != "pending" and status != "undone"
    if interrupted:
        action.guard(prep)
    if interrupted or action.kind == "restorepoint" or action.verify(prep):
        log(f"  {action.id}")
        tx.journal.add("applying", action.id)
        crash_point(f"applying:{action.id}")
        action.apply(prep, interrupted)
        crash_point(f"applied:{action.id}")
        problem = action.verify(prep)
        if problem:
            raise StateError(f"{action.id}: the result could not be verified: {problem}")
    tx.journal.add("verified", action.id)
    crash_point(f"verified:{action.id}")


def commit(ctx, tx, todo):
    """Only here is the release called installed: after every postcondition holds once more. Safe to repeat."""
    plan = tx.plan()
    before = tx.read_extra("before.json")
    data = {"files": dict(before["ledger"].get("files", {})), "packages": dict(before["ledger"].get("packages", {})),
            "steps": dict(before["ledger"].get("steps", {}))}
    last_write = {a.path(): a.id for a in todo if isinstance(a, actions.Write)}
    for action in todo:
        prep = tx.journal.last(action.id, "prepared")["prep"]
        superseded = isinstance(action, actions.Write) and last_write[action.path()] != action.id
        problem = "" if superseded or action.kind in ("restorepoint", "mkdir") else action.verify(prep)
        if problem:
            raise StateError(f"{action.id} no longer holds at the end of the update: {problem}")
        if action.kind in ("file", "file_tombstone"):
            path = action.spec["path"]
            if prep["drop"]:
                data["files"].pop(path, None)
            elif prep["ledger"]:
                data["files"][path] = prep["ledger"]
                base = prep["ledger"].get("base")
                if base and base != prep["ledger"].get("conflict"):
                    blob = read_bytes(os.path.join(tx.dir, "blobs", base))
                    if blob is not None:
                        ctx.ledger.store_base(blob)
    for group in ("required", "default"):
        for name in plan[group]:
            data["packages"][name] = {"class": group}
    data["steps"].update(plan["steps"])
    ctx.ledger.data = data
    tx.write_extra("after.json", {"packages": ctx.pacman.installed()})
    ctx.ledger.save()
    crash_point("ledger-written")
    ctx.trust.commit(plan["trust"], {d: tx.load(d) for d in plan["key_files"]})
    crash_point("trust-written")
    write_json(os.path.join(ctx.state_dir, "installed.json"),
               {"serial": plan["serial"], "release": plan["release"], "transaction": tx.id, "at": int(time.time())}, 0o644)
    crash_point("installed-written")
    tx.journal.add("committed")
    crash_point("committed")
    remove(os.path.join(ctx.state_dir, "pending"))


def summary(tx):
    outcomes = []
    for s in tx.plan()["actions"]:
        r = tx.journal.last(s["id"], "prepared")
        if r and "outcome" in r["prep"]:
            outcomes.append((s.get("path") or s.get("step", {}).get("path"), r["prep"]["outcome"]))
    return {"transaction": tx.id, "state": tx.journal.state(), "outcomes": outcomes, "notes": tx.notes}


def resume(ctx, log=print, auto_rollback=True, clear_stale_lock=False):
    with ctx.lock():
        txid = ctx.pending_id()
        if not txid:
            log("nothing to resume")
            return None
        tx = Transaction(ctx, txid)
        tx.clear_stale_lock = clear_stale_lock
        state = tx.journal.state()
        if state == "committed":                    # cut off between the final record and removing the marker
            remove(os.path.join(ctx.state_dir, "pending"))
            return summary(tx)
        if state in ("rolled-back", "aborted"):
            remove(os.path.join(ctx.state_dir, "pending"))
            return summary(tx)
        if state == "rolling-back":
            problems = do_rollback(ctx, tx, log)
            if problems:
                raise StateError("the rollback is incomplete:\n  " + "\n  ".join(problems))
            return summary(tx)
        if state == "empty":
            raise StateError("the journal of the pending update is empty")
        return execute(ctx, tx, log, auto_rollback)


# ----------------------------------------------------------------------------------------------------------------- rollback
def do_rollback(ctx, tx, log):
    if tx.journal.state() != "rolling-back":
        tx.journal.add("rolling-back")
    problems = []
    changed = any(r["event"] == "applying" and r["step"] != "restorepoint" for r in tx.journal.records)
    for action in reversed(tx.actions()):
        if tx.journal.last(action.id, "applying") is None or tx.journal.status(action.id) == "undone":
            continue                                # never changed anything, or already undone
        if action.kind == "restorepoint" and not changed:
            continue
        if action.kind == "restorepoint" and problems:
            problems.append("the boot files were NOT restored, because the rest is not back yet: they match the current packages")
            break
        log(f"  undo {action.id}")
        try:
            crash_point(f"undoing:{action.id}")
            action.undo(tx.journal.last(action.id, "prepared")["prep"])
            tx.journal.add("undone", action.id)
            crash_point(f"undone:{action.id}")
        except (StateError, OSError) as e:
            tx.journal.add("undo-failed", action.id, error=str(e)[:2000])
            problems.append(f"{action.id}: {e}")
    if not problems:
        before = tx.read_extra("before.json")
        ctx.ledger.data = before["ledger"]
        ctx.ledger.save()
        installed = os.path.join(ctx.state_dir, "installed.json")
        if before["installed"] is None:
            remove(installed)
        else:
            write_json(installed, before["installed"], 0o644)
        tx.journal.add("rolled-back")
        remove(os.path.join(ctx.state_dir, "pending"))
    for n in tx.notes:
        log("note: " + n)
    return problems


def rollback(ctx, log=print, clear_stale_lock=False, even_if_changed=False):
    """Undoes the unfinished update, or else the last installed one."""
    with ctx.lock():
        txid = ctx.pending_id()
        if not txid:
            installed = ctx.installed()
            txid = installed and installed.get("transaction")
            if not txid:
                raise StateError("there is no update to roll back")
        tx = Transaction(ctx, txid)
        tx.clear_stale_lock = clear_stale_lock
        if tx.journal.state() in ("rolled-back", "empty"):
            raise StateError("that update cannot be rolled back (again)")
        if tx.journal.state() == "committed":
            # undoing later would also undo what happened since: refuse when packages moved on, unless told otherwise
            after = tx.read_extra("after.json")
            touches = any(a.kind in ("packages", "remove_packages") for a in tx.actions())
            if touches and not even_if_changed and (after is None or after["packages"] != ctx.pacman.installed()):
                raise StateError("packages were changed after this update (installed, removed or upgraded). Use the file-system "
                                 "restore point, or --even-if-changed to put back only what this update touched")
            write_atomic(os.path.join(ctx.state_dir, "pending"), txid.encode(), 0o644)
        problems = do_rollback(ctx, tx, log)
        if problems:
            raise StateError("the rollback is incomplete:\n  " + "\n  ".join(problems))
        return summary(tx)


def resolve_conflict(ctx, path):
    """The person has merged PATH by hand: the new defaults become the base of the next merge."""
    with ctx.lock():
        require_no_pending(ctx)
        entry = ctx.ledger.file(path)
        if not entry or "conflict" not in entry:
            raise StateError(f"{path} has no open conflict")
        side = os.path.join(ctx.root, path.lstrip("/") + ".sunshine-new")
        offered = read_bytes(side)
        if offered is None or sha256_bytes(offered) != entry["conflict"]:
            raise StateError(f"{path}.sunshine-new is missing or was edited: it is the new base, restore or rerun the update")
        ctx.ledger.store_base(offered)
        ctx.ledger.data["files"][path] = {"class": entry["class"], "base": entry["conflict"]}
        ctx.ledger.save()
        remove(side)
