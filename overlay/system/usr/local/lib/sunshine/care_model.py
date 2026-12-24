"""What the care windows show, independent of where it came from: NDJSON events of docs/FRAMEWORK-SPEC.md sec 7 (apply_event) or the
legacy sunshine-update progress file (update_progress.Run builds the same step dicts). One step = {id, title, state, seconds, kind, why,
evidence[], tried[{strategy, kind, state, error, seconds}], manual[]}; states are the spec's vocabulary, nothing else."""
import json

STATES = ("pending", "running", "succeeded", "failed", "skipped", "verified", "unverified", "manual", "rolled-back", "cancelled", "timed-out")
HERO = ("idle", "checking", "planning", "working", "waiting", "success", "success-with-warnings", "needs-reboot", "needs-restart",
        "needs-logout", "needs-attention", "failed", "rolled-back", "offline")
MAX_SECONDS = 24 * 3600      # spec 7.2: a longer duration is an error, shown as nothing (the "34228s" bug class)


def seconds(value):
    """A duration for display, or None when it is missing or impossible."""
    try:
        v = float(value)
    except (TypeError, ValueError):
        return None
    return v if 0 <= v <= MAX_SECONDS else None


def new_step(sid, title, state="pending"):
    return {"id": sid, "title": title, "state": state, "seconds": None, "kind": "", "why": "", "evidence": [], "tried": [], "manual": []}


class CareModel:
    def __init__(self):
        self.status, self.steps, self.issues = "idle", [], []
        self.progress = {"done": 0, "total": 0, "eta_s": None}
        self.reboot = {"needed": False, "reason": "", "kernel_running": "", "kernel_installed": ""}
        self.services, self.logout, self.restore_point, self.blocked_by = [], False, None, ""
        self.exit = None

    def at(self, sid, title=None):
        for s in self.steps:
            if s["id"] == sid:
                return s
        s = new_step(sid, title or sid)
        self.steps.append(s)
        return s

    @property
    def fraction(self):
        d, t = self.progress.get("done") or 0, self.progress.get("total") or 0
        return min(1.0, d / t) if t else None

    def apply_event(self, ev):
        """One event dict (or one NDJSON line). Unknown types and fields are ignored, as the spec demands."""
        if isinstance(ev, (str, bytes)):
            try:
                ev = json.loads(ev)
            except ValueError:
                return
        if not isinstance(ev, dict):
            return
        t = ev.get("type")
        if t == "status":
            if ev.get("status") in HERO:
                self.status = ev["status"]
            self.progress.update({k: v for k, v in (ev.get("progress") or {}).items() if k in self.progress})
        elif t == "update.stage":
            s = self.at(ev.get("stage"), ev.get("title") or ev.get("text") or ev.get("stage"))
            s["state"] = ev.get("state", s["state"])
            s["seconds"] = seconds(ev.get("duration_s"))
            if ev.get("pkgs_total"):
                self.progress.update(done=ev.get("pkgs_done", 0), total=ev["pkgs_total"], eta_s=ev.get("eta_s"))
        elif t == "check.result":
            s = self.at(ev.get("id"), ev.get("name"))
            res = ev.get("result")
            s["state"] = {"ok": "succeeded", "issue": "failed", "not-applicable": "skipped", "could-not-run": "failed"}.get(res, s["state"])
            s["kind"], s["seconds"] = ev.get("severity") or res or "", seconds(ev.get("duration_s"))
            s["why"] = ev.get("reasoning") or ev.get("reason") or ev.get("error") or ""
            s["evidence"] = list(ev.get("evidence") or [])
            if res == "issue":
                self.issues.append(s["why"] or s["title"])
        elif t == "fix.start":
            self.at(ev.get("fix_id")).update(state="running")
        elif t == "strategy":
            s = self.at(ev.get("fix_id"))
            row = {"strategy": ev.get("strategy"), "kind": ev.get("kind", "strategy"), "state": ev.get("state"),
                   "error": ev.get("stderr_tail") or ev.get("skipped_why") or "", "seconds": seconds(ev.get("duration_s"))}
            s["tried"] = [r for r in s["tried"] if r["strategy"] != row["strategy"]] + [row]
            if ev.get("state") == "skipped" and ev.get("skipped_why") == "no-issue":
                s["state"], s["kind"] = "skipped", "no-issue"      # nothing to repair: shown as "Nothing to fix", never as success
        elif t == "verify":
            self.at(ev.get("fix_id"))["state"] = ev.get("state", "verified")
        elif t == "ladder":
            self.at(ev.get("fix_id"))["tried"] = [{"strategy": o.get("strategy"), "kind": o.get("kind", "strategy"), "state": o.get("state"),
                                                     "error": o.get("error", ""), "seconds": seconds(o.get("seconds"))} for o in ev.get("outcome") or []]
        elif t == "manual":
            s = self.at(ev.get("fix_id"))
            s["state"], s["manual"] = "manual", [x.get("command", "") for x in ev.get("steps") or [] if x.get("command")]
        elif t == "txn" and ev.get("restore_point"):
            self.restore_point = dict(ev["restore_point"], txn=ev.get("id"))
        elif t == "restart":
            self.services, self.logout = list(ev.get("services") or []), bool(ev.get("logout"))
            self.reboot.update(ev.get("reboot") or {})
        elif t == "run.end":
            self.exit = ev.get("exit")
            if ev.get("status") in HERO:
                self.status = ev["status"]
        if ev.get("blocked_by"):
            self.blocked_by = ev["blocked_by"]


SEVERITY_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3, "info": 4, None: 5, "": 5}


def from_health(doc):
    """A `sunshine-health --json` document (schema 1) as a CareModel: the same shapes as the spec's check.result events, issues first by severity."""
    m = CareModel()
    rows = sorted((r for r in doc.get("checks", []) if r.get("status") in ("issue", "could-not-run")), key=lambda r: SEVERITY_ORDER.get(r.get("severity"), 5))
    for r in rows:
        m.apply_event({"type": "check.result", "id": r["id"], "name": r["name"], "result": r["status"], "severity": r.get("severity"),
                       "reasoning": " ".join(x for x in (r.get("cause"), r.get("reason")) if x), "evidence": r.get("evidence") or [],
                       "duration_s": r.get("seconds"), "error": r.get("reason")})
        if not r.get("auto_fixable") and r.get("fix"):
            m.at(r["id"])["manual"] = [r["fix"]]
        m.at(r["id"])["auto"] = bool(r.get("auto_fixable"))
    s = doc.get("summary", {})
    m.counts = {k: s.get(k, 0) for k in ("total", "ok", "issue", "not-applicable", "could-not-run")}
    m.exit = doc.get("exit_code")
    m.status = "success" if not rows else ("needs-attention" if any(x["state"] == "failed" for x in m.steps) else "success-with-warnings")
    return m
