#!/usr/bin/env python3
"""Persona usability test: a free text-only model plays one user profile on a test VM, one small action per step, through test/qvm.py.

  test/persona_run.py run PERSONA GOAL_ID [--max-steps N]   observe (OCR) -> model decides one action -> act, until the goal shows or it gives up
  test/persona_run.py report RUN_DIR...                     one markdown table over finished runs

Needs a running VM (test/qvm.py, SUNSHINE_QVM selects it) and tesseract. See docs/PERSONA-TESTS.md. The model sees only OCR text of the guest
screen (never the host), its output is parsed and checked against the explicit action space below before anything is sent to the VM.
Several runs may share one VM: every screen/keyboard use takes the VM's turn lock, OCR results are cached by frame, and a step that was
decided on a screen that has since changed is re-resolved by label or dropped (counted as interference).
"""
import contextlib
import fcntl
import hashlib
import json
import os
import pathlib
import re
import shlex
import subprocess
import sys
import tempfile
import time

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import qvm  # noqa: E402  (VM control: screenshot, click, type_text, send, SSH)

PERSONAS = HERE / "personas"
OUT = pathlib.Path(os.environ.get("PERSONA_OUT", "persona-runs"))
AGENT = HERE.parent / "tools/draft-agent"
KEYS = {"enter": "ret", "esc": "esc", "tab": "tab", "super": "meta_l", "alt_space": "alt-spc", "ctrl_l": "ctrl-l", "ctrl_t": "ctrl-t",
        "ctrl_w": "ctrl-w", "alt_f4": "alt-f4", "up": "up", "down": "down", "left": "left", "right": "right", "pgup": "pgup",
        "pgdn": "pgdn", "backspace": "backspace", "delete": "delete"}
ACTIONS = ("click", "type", "key", "scroll", "wait", "shell", "give_up", "done")
MAX_LINES = 70
SHELL_TIMEOUT = int(os.environ.get("PERSONA_SHELL_TIMEOUT", "240"))
SPEC = """You are role-playing a person using a computer you have never used before, to test whether the system is understandable.
Stay in character. Use only what a person like this would notice on screen. You cannot see pixels: you get the text found on screen.

# Who you are
{persona}

# Your goal
{goal}

# What you may do (answer with exactly one)
{{"action":"click","id":N}}            click the on-screen text number N from the list below
{{"action":"type","text":"..."}}       type text (into whatever has the focus; end with a separate enter key)
{{"action":"key","key":"<one of: {keys}>"}}   (super = the Windows key)
{{"action":"scroll","direction":"down|up"}}
{{"action":"wait","seconds":3}}
{shell_line}{{"action":"done"}}                      you believe the goal is reached
{{"action":"give_up","reason":"..."}}  you would stop here as this person

# What you see now (step {step})
{obs}

# What you did so far
{history}

Write the file out/step.json containing ONLY one JSON object: the action fields above plus
"thought" (one short sentence in your own voice) and "confused_by" (the exact on-screen text that confused or put you off, else "").
Do not run any command, do not write anything else.
"""


# ---- persona files ---------------------------------------------------------------------------------------------------------------

def parse_persona(text):
    """Header lines `key: value` (name, shell, sudo), `goal: ID :: text :: success regex [:: guest check command]` lines (a check command run as
    root in the guest, exit 0 = reached, is stricter than the regex on screen and command output), everything else is the character sheet."""
    meta, goals, body = {}, {}, []
    for line in text.splitlines():
        m = re.match(r"(name|shell|sudo):\s*(.+)$", line)
        g = re.match(r"goal:\s*(\S+)\s*::\s*(.+?)\s*::\s*(.+?)\s*(?:::\s*(.+))?$", line)
        if g:
            goals[g[1]] = (g[2], g[3], g[4])
        elif m:
            meta[m[1]] = m[2].strip()
        else:
            body.append(line)
    if "name" not in meta or not goals:
        raise ValueError("persona needs a name: line and at least one goal: ID :: text :: regex line")
    for _, r, _ in goals.values():
        re.compile(r)
    return {"name": meta["name"], "shell": meta.get("shell", "no") == "yes", "sudo": meta.get("sudo", "no") == "yes", "body": "\n".join(body).strip(), "goals": goals}


# ---- observation: OCR text with ids ----------------------------------------------------------------------------------------------

def parse_tsv(tsv):
    """tesseract tsv -> one item per text line: {text, x, y} (centre in screenshot pixels), confident words only."""
    lines = {}
    for row in tsv.splitlines()[1:]:
        c = row.split("\t")
        if len(c) < 12 or not c[11].strip() or float(c[10]) < 40:
            continue
        x, y, w, h = map(int, c[6:10])
        e = lines.setdefault(tuple(c[2:5]), {"w": [], "x0": x, "y0": y, "x1": x + w, "y1": y + h})
        e["w"].append(c[11].strip())
        e["x0"], e["y0"], e["x1"], e["y1"] = min(e["x0"], x), min(e["y0"], y), max(e["x1"], x + w), max(e["y1"], y + h)
    items = [{"text": " ".join(e["w"]), "x": (e["x0"] + e["x1"]) // 2, "y": (e["y0"] + e["y1"]) // 2} for e in lines.values()]
    items = [i for i in items if re.search(r"\w", i["text"])]
    items.sort(key=lambda i: (i["y"] // 12, i["x"]))
    for n, i in enumerate(items[:MAX_LINES], 1):
        i["id"] = n
    return items[:MAX_LINES]


def ocr(png, cache):
    """Shared by every run on this VM: the same frame bytes are recognised once."""
    key = hashlib.sha256(pathlib.Path(png).read_bytes()).hexdigest()[:20]
    f = cache / f"{key}.json"
    if f.exists():
        return json.loads(f.read_text()), True
    from PIL import Image, ImageOps, ImageStat
    img = Image.open(png).convert("L")
    if ImageStat.Stat(img).mean[0] < 110:   # dark theme: tesseract reads dark-on-light
        img = ImageOps.invert(img)
    img = img.resize((img.width * 2, img.height * 2))
    with tempfile.TemporaryDirectory() as t:
        img.save(f"{t}/a.png")
        tsv = subprocess.run(["tesseract", f"{t}/a.png", "stdout", "--psm", "11", "tsv"], capture_output=True, text=True, check=True).stdout
    items = parse_tsv(tsv)
    for i in items:
        i["x"] //= 2
        i["y"] //= 2
    f.write_text(json.dumps(items))
    return items, False


def text_hash(items):
    """Frame identity that ignores clocks and counters."""
    return hashlib.sha1("\n".join(sorted(re.sub(r"\d+", "#", i["text"]) for i in items)).encode()).hexdigest()[:12]


def render(items, windows=""):
    out = "".join(f'[{i["id"]}] {i["text"]}\n' for i in items) or "(nothing readable: the screen is dark or blank)\n"
    return (f"Open windows: {windows}\n" if windows else "") + out


# ---- the explicit action space ---------------------------------------------------------------------------------------------------

def parse_action(raw, items, persona):
    """Untrusted model text -> a checked action dict. Raises ValueError with the reason (counted in the reliability numbers)."""
    m = re.search(r"\{.*\}", raw, re.S)
    if not m:
        raise ValueError("no JSON object")
    try:
        a = json.loads(m[0])
    except json.JSONDecodeError as e:
        raise ValueError(f"bad JSON: {e}") from e
    if not isinstance(a, dict) or a.get("action") not in ACTIONS:
        raise ValueError(f"unknown action {a.get('action') if isinstance(a, dict) else a!r}")
    k = a["action"]
    out = {"action": k, "thought": str(a.get("thought", ""))[:300], "confused_by": str(a.get("confused_by", ""))[:300]}
    if k == "click":
        item = next((i for i in items if i["id"] == a.get("id")), None) if type(a.get("id")) is int else None
        if not item:
            raise ValueError(f"click id {a.get('id')!r} is not on screen")
        out["target"] = item
    elif k == "type":
        t = a.get("text")
        if not isinstance(t, str) or not t or len(t) > 200 or not all(c.isascii() and (c.isprintable() or c == "\n") for c in t):
            raise ValueError("type needs 1-200 printable ASCII characters")
        out["text"] = t
    elif k == "key":
        if a.get("key") not in KEYS:
            raise ValueError(f"key {a.get('key')!r} not allowed")
        out["key"] = a["key"]
    elif k == "scroll":
        if a.get("direction") not in ("down", "up"):
            raise ValueError("scroll direction must be down or up")
        out["direction"] = a["direction"]
    elif k == "wait":
        s = a.get("seconds", 3)
        if isinstance(s, bool) or not isinstance(s, (int, float)) or not 1 <= s <= 10:
            raise ValueError("wait seconds must be 1-10")
        out["seconds"] = s
    elif k == "shell":
        c = a.get("cmd")
        if not persona["shell"]:
            raise ValueError("this person does not use a terminal")
        if not isinstance(c, str) or not c.strip() or len(c) > 300 or "\n" in c:
            raise ValueError("shell needs one command line of up to 300 characters")
        out["cmd"] = c
    elif k == "give_up":
        out["reason"] = str(a.get("reason", ""))[:300]
    return out


# ---- the VM: one turn at a time -----------------------------------------------------------------------------------------------

@contextlib.contextmanager
def turn():
    """Screen and keyboard are single: whoever holds the turn lock observes and acts without anyone in between."""
    with open(qvm.D / "turn.lock", "w") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        yield


def observe(cache):
    png = qvm.D / f"frame-{os.getpid()}.png"
    qvm.screenshot(png)
    items, hit = ocr(png, cache)
    png.unlink()
    return items, hit


def act(a):
    k = a["action"]
    if k == "click":
        qvm.click(a["target"]["x"], a["target"]["y"])
    elif k == "type":
        qvm.type_text(a["text"])
    elif k == "key":
        qvm.send([qvm.ALIAS.get(p, p) for p in KEYS[a["key"]].split("-")])
    elif k == "scroll":
        b = "wheel-" + a["direction"]
        for _ in range(3):
            qvm.qmp(("input-send-event", {"events": [{"type": "btn", "data": {"button": b, "down": True}}]}),
                    ("input-send-event", {"events": [{"type": "btn", "data": {"button": b, "down": False}}]}))
    elif k == "wait":
        time.sleep(a["seconds"])
    return ""


def shell(persona, cmd):
    """Terminal people get their own guest account, so parallel runs never share a home directory."""
    user = "persona-" + re.sub(r"[^a-z0-9]", "", persona["name"].lower())[:20]
    prep = f"id {user} >/dev/null 2>&1 || useradd -m {user}; "
    if persona["sudo"]:   # like a desktop install's first user: sudo works, no password prompt can hang the run
        prep += f"echo '{user} ALL=(ALL) NOPASSWD:ALL' > /etc/sudoers.d/{user}; "
    try:
        r = subprocess.run(qvm.SSH + [f"bash -c {shlex.quote(prep + 'su - ' + user + ' -c ' + shlex.quote(cmd))}"],
                           capture_output=True, text=True, timeout=SHELL_TIMEOUT)
    except subprocess.TimeoutExpired:
        return f"(still running after {SHELL_TIMEOUT} s, stopped)"
    return ((r.stdout + r.stderr).strip() or "(no output)")[-1200:]


def windows():
    cmd = os.environ.get("PERSONA_WINDOWS_CMD")   # optional guest command that prints window titles, run over the qvm ssh channel
    if not cmd:
        return ""
    r = subprocess.run(qvm.SSH + [cmd], capture_output=True, text=True, timeout=20)
    return "; ".join(r.stdout.split("\n")[:12])


# ---- the model --------------------------------------------------------------------------------------------------------------------

def ask(spec, run, n):
    """One draft-agent run (sandboxed opencode, free model). Returns (raw_text_or_None, reason)."""
    d = run / f"step{n:02d}"
    d.mkdir()
    (d / "spec.md").write_text(spec)
    env = dict(os.environ, OUT=str(d / "out"), DRAFT_TIMEOUT=os.environ.get("DRAFT_TIMEOUT", "240"))
    p = subprocess.run([str(AGENT), str(d / "spec.md")], capture_output=True, text=True, env=env)
    (d / "agent.log").write_text(p.stdout + p.stderr)
    if p.returncode == 3:
        return None, "skipped"   # load or slot limit: not the model's fault
    f = d / "out/step.json"
    return (f.read_text(), "") if f.exists() else (None, "no_output")


def run(persona, goal_id, max_steps):
    P = parse_persona((PERSONAS / f"{persona}.md").read_text())
    goal, regex, verify = P["goals"][goal_id]
    outs = []   # what the person's terminal commands printed: part of what they "see"

    def reached(text):
        if verify:
            return subprocess.run(qvm.SSH + [f"bash -c {shlex.quote(verify)}"], capture_output=True).returncode == 0
        return bool(re.search(regex, text, re.I | re.M))
    cache = qvm.D / "ocr"
    cache.mkdir(exist_ok=True)
    stamp = time.strftime("%H%M%S")
    rd = OUT / f"{P['name']}-{goal_id}-{stamp}"
    rd.mkdir(parents=True)
    timeline = qvm.D / "timeline.jsonl"   # every run on this VM appends here: who acted when
    timeline.touch()
    stats = dict(model_calls=0, ok=0, no_output=0, bad_action=0, skipped=0, stale=0, foreign_changes=0, self_settled=0, other_acts_between=0, no_effect=0, ocr_cache_hits=0, ocr_runs=0)
    steps, history, confusions, last_hash, result, t0, last_act = [], [], [], None, "max_steps", time.time(), 0

    def log(event, **kw):
        line = json.dumps({"ts": time.time(), "t": round(time.time() - t0, 1), "persona": P["name"], "event": event, **kw})
        with open(timeline, "a") as f:
            f.write(line + "\n")

    n = 0
    while n < max_steps and stats["stale"] < 6 and stats["bad_action"] + stats["no_output"] < 8:
        with turn():
            items, hit = observe(cache)
            win = windows()
        stats["ocr_cache_hits" if hit else "ocr_runs"] += 1
        h = text_hash(items)
        if last_hash and h != last_hash:   # the screen is not as this run left it: someone else used the VM, or the UI just finished loading
            theirs = [e for e in map(json.loads, timeline.read_text().splitlines()) if e["ts"] > last_act and e["persona"] != P["name"] and e["event"] == "act"]
            stats["other_acts_between"] += len(theirs)
            stats["foreign_changes" if theirs else "self_settled"] += 1
            log("foreign_change" if theirs else "self_settled", by=sorted({e["persona"] for e in theirs}))
        text = "\n".join(i["text"] for i in items) + "\n" + win + "\n" + "\n".join(outs)
        if reached(text):
            result = "reached"
            break
        n += 1
        spec = SPEC.format(persona=P["body"], goal=goal, keys=", ".join(KEYS), step=n, obs=render(items, win),
                           history="\n".join(history[-6:]) or "(nothing yet)",
                           shell_line='{"action":"shell","cmd":"..."}      run one terminal command as yourself\n' if P["shell"] else "")
        stats["model_calls"] += 1
        raw, why = ask(spec, rd, stats["model_calls"])
        if raw is None:
            stats["skipped" if why == "skipped" else "no_output"] += 1
            log("model_" + why)
            if why == "skipped":
                time.sleep(20)
            n -= 1 if why == "skipped" else 0
            continue
        try:
            a = parse_action(raw, items, P)
        except ValueError as e:
            stats["bad_action"] += 1
            history.append(f"step {n}: (your answer was rejected: {e})")
            log("bad_action", why=str(e))
            continue
        stats["ok"] += 1
        if a["confused_by"]:
            confusions.append({"step": n, "text": a["confused_by"], "thought": a["thought"]})
        if a["action"] in ("done", "give_up"):
            result = "claimed_done" if a["action"] == "done" else "gave_up"
            steps.append({"n": n, "action": a["action"], "thought": a["thought"], "reason": a.get("reason", "")})
            log(a["action"], thought=a["thought"])
            break
        with turn():   # act only if the screen is still the one decided on; a click is re-resolved by its label otherwise
            items2, hit = observe(cache)
            if text_hash(items2) != h and a["action"] == "click":
                again = next((i for i in items2 if i["text"] == a["target"]["text"]), None)
                if not again:
                    stats["stale"] += 1
                    log("stale", target=a["target"]["text"])
                    history.append(f"step {n}: (the screen changed before you could click \"{a['target']['text']}\")")
                    n -= 1
                    continue
                a["target"] = again
            out = shell(P, a["cmd"]) if a["action"] == "shell" else act(a)
            if a["action"] == "shell":
                outs.append(out)
            time.sleep(2 if a["action"] != "wait" else 0)
            items3, _ = observe(cache)
        last_hash = text_hash(items3)
        if last_hash == text_hash(items2) and a["action"] not in ("wait", "shell"):
            stats["no_effect"] += 1
        desc = {"click": lambda: f'clicked "{a["target"]["text"]}"', "type": lambda: f'typed "{a["text"]}"', "key": lambda: f'pressed {a["key"]}',
                "scroll": lambda: f'scrolled {a["direction"]}', "wait": lambda: f'waited {a["seconds"]}s',
                "shell": lambda: f'ran `{a["cmd"]}` -> {out[:500]}'}[a["action"]]()
        effect = "nothing visibly changed" if last_hash == text_hash(items2) else "the screen changed"
        history.append(f"step {n}: {desc}; {effect}")
        steps.append({"n": n, "action": a["action"], "did": desc, "thought": a["thought"], "effect": effect})
        log("act", did=desc)
        last_act = time.time()
    else:
        result = "stuck" if result == "max_steps" and (stats["stale"] >= 6 or stats["bad_action"] + stats["no_output"] >= 8) else result
    if result == "claimed_done":   # the claim is checked against the screen, not believed
        with turn():
            items, _ = observe(cache)
        result = "reached" if reached("\n".join(i["text"] for i in items) + "\n".join(outs)) else "claimed_but_not_on_screen"
    rep = {"persona": P["name"], "goal": goal_id, "result": result, "steps": n, "seconds": round(time.time() - t0), "stats": stats,
           "confusions": confusions, "transcript": steps, "last_screen": render(items)}
    (rd / "report.json").write_text(json.dumps(rep, indent=1))
    print(json.dumps({k: rep[k] for k in ("persona", "goal", "result", "steps", "seconds", "stats")}))
    return rep


def report(dirs):
    rows = ["| persona | goal | result | steps | s | model calls | unusable answers | stale/foreign/settled | no effect | confusions |", "|---|---|---|---|---|---|---|---|---|---|"]
    for d in dirs:
        r = json.loads((pathlib.Path(d) / "report.json").read_text())
        s = r["stats"]
        rows.append(f"| {r['persona']} | {r['goal']} | {r['result']} | {r['steps']} | {r['seconds']} | {s['model_calls']} | "
                    f"{s['no_output'] + s['bad_action']} | {s['stale']}/{s['foreign_changes']}/{s['self_settled']} | {s['no_effect']} | "
                    + "; ".join(f'"{c["text"]}"' for c in r["confusions"][:4]) + " |")
    print("\n".join(rows))


def main(argv):
    if argv[:1] == ["run"] and len(argv) >= 3:
        max_steps = int(argv[argv.index("--max-steps") + 1]) if "--max-steps" in argv else 20
        run(argv[1], argv[2], max_steps)
    elif argv[:1] == ["report"] and len(argv) > 1:
        report(argv[1:])
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
