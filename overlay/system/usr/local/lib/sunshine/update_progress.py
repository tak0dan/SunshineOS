"""What the update window knows about a guided run of sunshine-update-run: the progress file (STEP / ISSUE / RESULT lines) and the log text."""
import os
import re
import shutil
import time

import care_model

RUN = os.environ.get("SUNSHINE_UPDATE_RUN", "/usr/local/bin/sunshine-update-run")
ANSI = re.compile(r"\x1b(\[[0-9;?]*[A-Za-z]|\][^\x07]*\x07)")
COUNT = re.compile(r"^\((\d+)/(\d+)\) ", re.M)       # pacman: "(12/40) upgrading foo"
NEWS_STOP = 3                                          # sunshine-update-run: Arch news that needs the user first
RESTORE_MARK = "Restore point made"                     # the English line of sunshine-update-run (the log is not translated)
DONE, FAILED, NEEDS_YOU = "done", "failed", "needs-you"


def command(progress_file, uid=None):
    """The command line that runs one guided update; pkexec asks for the password in the desktop's own dialog."""
    env = ["env", "SUNSHINE_GUIDED=1", "SUNSHINE_UPDATE_HERE=1", f"SUNSHINE_PROGRESS_FILE={progress_file}", RUN]
    return env if (os.getuid() if uid is None else uid) == 0 else ["pkexec"] + env


def clean(text):
    return ANSI.sub("", text).replace("\r", "\n")


def reboot_needed():
    """True when the kernel that runs is no longer installed (the update replaced it)."""
    return not os.path.isdir(f"/usr/lib/modules/{os.uname().release}")


class Run:
    """Feed it the progress file and the output as they grow; read step, fraction, issues and outcome."""

    def __init__(self, clock=time.monotonic):
        self.step, self.issues, self.result, self.fraction = "", [], None, None
        self.steps, self.restore_point, self.clock, self._t0 = [], None, clock, None     # steps: the care_model.new_step shape (spec states)

    def _close(self):
        """The running step ends: failed when an issue was reported under it, else succeeded; its time is the monotonic clock's."""
        if self.steps and self.steps[-1]["state"] == "running":
            last = self.steps[-1]
            last["seconds"] = round(self.clock() - self._t0, 1)
            last["state"] = "failed" if last["evidence"] else "succeeded"

    def finish(self):
        self._close()

    def feed_progress(self, text):
        for line in text.splitlines():
            kind, _, value = line.partition("\t")
            if kind == "STEP":
                self._close()
                self.step, self._t0 = value, self.clock()
                self.steps.append(care_model.new_step(f"step{len(self.steps) + 1}", value, "running"))
            elif kind == "ISSUE":
                self.issues.append(value)
                if self.steps:
                    self.steps[-1]["evidence"].append(value)
                    self.steps[-1]["why"] = self.steps[-1]["why"] or value
            elif kind == "RESULT" and value.strip().isdigit():
                self.result = int(value)

    def feed_log(self, text):
        if RESTORE_MARK in text:
            self.restore_point = self.restore_point or {"kind": "snapshot"}
        found = COUNT.findall(clean(text))
        if found:
            n, total = map(int, found[-1])
            if total:
                self.fraction = min(1.0, n / total)

    def outcome(self, exit_code=None):
        """done / failed / needs-you; the exit code of the process is used when the run never wrote a result."""
        code = self.result if self.result is not None else exit_code
        if code == 0:
            return DONE
        return NEEDS_YOU if code == NEWS_STOP else FAILED


def terminal_hint():
    """True when a terminal is installed, where the questions the window skipped can be answered."""
    return any(shutil.which(t) for t in ("konsole", "kgx", "gnome-terminal", "xfce4-terminal", "cosmic-term", "foot", "kitty", "xterm"))
