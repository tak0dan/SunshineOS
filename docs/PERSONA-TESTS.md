# Persona usability tests

A free text-only model plays one user profile (`test/personas/*.md`) on a test VM and tries to reach a goal ("find the store", "download a
program from the browser"). It cannot see pixels, so each step it gets the OCR text of the guest screen, answers with ONE action, and
`test/persona_run.py` performs it through `test/qvm.py`. The point is comprehensibility: where would this person get lost, and which exact
words on screen confused them.

## Run

```sh
export SUNSHINE_QVM=/dev/shm/pvm/q QVM_DISPLAY=none QVM_MEM=3G QVM_SMP=2 QVM_DISK_SIZE=4G   # one guest, keep it under the 3.5 GB / 2 vCPU rule
export DRAFT_ROOT=/dev/shm/pvm/draft PERSONA_OUT=/dev/shm/pvm/runs                           # scratch outside /home when the disk is tight
flock ~/shrimp-work/locks/vm2.lock sleep 3600 &                                              # only ONE persona VM at a time; hold it per session
test/qvm.py iso live.iso                                                                      # or `disk` for an installed system, wait for the desktop
test/persona_run.py run gamer-switcher store --max-steps 15
test/persona_run.py report $PERSONA_OUT/*                                                     # table over runs
```

Each run writes `report.json` (result, steps, reliability stats, confusions, transcript, last screen) and a `stepNN/` directory with the exact
spec sent to the model and its answer. `tesseract` and python `PIL` are the only extra tools. The model is `tools/draft-agent` (sandboxed
opencode, `DRAFT_MODEL` to change it, max 3 concurrent runs), so see docs/DRAFT-AGENT.md for its rules.

## Personas

One short file each: a `name:`, `shell: yes|no` (may the person open a terminal), one or more `goal: ID :: what they want :: success regex`
lines (the regex is checked against the screen text, the model's "done" is never believed), then the character sheet: age, vocabulary, what they
know from Windows, what they click, when they give up. Add a profile by adding a file; `test/test_persona_run.py` parses all of them.

## Action space (validated, the model output is untrusted)

`click` a numbered on-screen text, `type` 1-200 ASCII chars, `key` from a fixed list (Windows key, enter, esc, tab, arrows, ctrl-l/t/w,
alt-space, alt-f4, pgup/pgdn), `scroll`, `wait` 1-10 s, `shell` (only for `shell: yes` personas, one line, run as their own guest account
`persona-<name>` over ssh), `done`, `give_up`. Anything else is rejected, counted, and the model is told why on the next step.

## Several personas on one VM

Screen and keyboard are single, so every observe/act takes `turn.lock` in the VM directory; OCR results are cached by frame hash so two
runs looking at the same screen recognise it once. A decision is taken outside the lock (model latency is 20-40 s, the lock is held for a
second); before acting the run looks again, and a click whose label has vanished is dropped as `stale` instead of landing on something else.
`$SUNSHINE_QVM/timeline.jsonl` records every action with the persona's name, so interleaving is readable; `foreign_changes` counts screens
that changed because ANOTHER persona acted in between, `self_settled` changes caused by the UI simply finishing loading. Terminal people get
their own guest user so they do not share a home directory. Two GUI personas still share ONE desktop: interference is real and is a finding
(see the results), so run GUI personas that must not disturb each other one after another, or give them separate seats (below).

## Parallel GUI seats: research notes

Ranked by cost for 2-3 agents. (e) One session per persona user is the cheapest real parallelism: a second `kwin_wayland --virtual` (or
Xvfb + an app) per user, no VM change, screenshots through that session's own capture; costs the RAM of a second desktop, which does not fit a
3.5 GB guest more than once. (a) X11 MPX (`xinput create-master`) gives each agent its own cursor and keyboard focus inside one X session, but
the Plasma desktop here is Wayland and MPX does not exist there. (b) wlroots/sway multi-seat: separate seats exist in `sway seat` configs,
but the live image runs KWin, so it would be a different compositor and test a different desktop. (c) logind multi-seat needs an extra
virtio-gpu head plus input devices per seat in QEMU and a seat-aware display manager: heaviest. (d) uinput devices per agent are routed
to one seat in the end, so they do not separate focus. Selenium grid (Xvfb per worker), openQA (one QEMU + VNC console per job) and Waydroid
multi-user all land on "one display per worker". Conclusion: for the persona tests, serialize GUI turns on one VM (above) and use per-user
accounts for CLI personas; a real second seat is a second VM (openQA style) or a second user session when RAM allows. It is not worth
shipping as a user feature now: the only audience is test automation.

## First results (live ISO 1.19, free model `deepseek-v4.1-flash-free`, 3 GB / 2 vCPU guest)

| run | result | steps | notes |
|---|---|---|---|
| gamer-switcher / store | reached | 1 (63 s) | clicked "Get apps - Browse and install programs" in the live Welcome window |
| gamer-switcher / browser-exe, alone | reached | 5 (185 s) | closed Welcome, Windows key, Firefox, typed discord.com |
| content-creator / wallpaper + gamer-switcher / browser-exe, same VM at once (x2) | reached / reached | 4 and 1 / 11 | gamer 433 s |

Reliability: 24+ model calls, every one produced a usable answer (0 no-output, 0 rejected actions); about 30-40 s per step, the same
alone and with two runs sharing the VM (the turn lock is held for 1-3 s per step). The model plays the character well but is not a judge:
the success regexes decide, and "reached" for the browser goal only means discord.com was typed (the download itself is not checked yet).
OCR noise is the main weakness (dark theme, icons: "Bl Get apps", "Tne 1atest tnemes ana apply tnem"); the model sometimes blames
garbled text on the system, so confusions that look like OCR garbage need a glance at the frame before becoming an issue.
Interference seen: one persona's "Settings" click opened System Settings over the launcher the other persona was using (one dropped
stale click in the first pair, a "that opened settings instead of my browser" detour of ~4 steps in the second).
Goals still to run: grandparent/wifi, student/writer, dev-newbie/python (terminal), privacy-nerd/update. Parallel seats were researched,
not prototyped (see above).

## mint-poweruser-wannabe on the live ISO (free model, 3 GB guest)

Goals vlc/update/store/uni/deb/backups/tweaks, 12 steps each. Valid only as far as the live session goes: the persona's forced
`pacman -Syu --overwrite '*'` filled the RAM overlay and left the guest unusable, so the last three goals (backups, deb, tweaks: no model
answers, "stuck") say nothing. vlc was already installed (goal replaced by gimp). Terminal commands run through `su -c`, a non-interactive
shell, so aliases and bashrc hints are not seen by this harness yet (run them with `bash -ic` next time).
What it showed: `apt`, `dpkg`, `add-apt-repository`, `mintinstall` print a bare "command not found" (hint added in the bashrc PR);
`uni` was not found by a person who looks for tools by name (`ls /usr/bin | grep pkg|pack|sun`); a live-session upgrade stops on file
conflicts in sunshine-base (xfce profile files) and the Mint reflex is to force overwrite; `sunshine-store` started over ssh without a display
aborts with a core dump instead of saying that it needs a desktop session.
