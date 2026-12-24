# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 tak0dan
"""Translated check texts: i18n/<lang>.json maps a check id to {name, what, why}; "_ui" holds the report labels.
A missing language, file, check or key keeps the English text, so the report never breaks."""
import json
import os
import re
from pathlib import Path

DIR = Path(__file__).resolve().parent / "i18n"


def language():
    """Two-letter language of the session (SUNSHINE_LANG, LC_ALL, LC_MESSAGES, LANG)."""
    env = os.environ.get("SUNSHINE_LANG") or os.environ.get("LC_ALL") or os.environ.get("LC_MESSAGES") or os.environ.get("LANG") or ""
    return env[:2].lower() if re.fullmatch(r"[A-Za-z]{2}([_.@].*)?", env) else "en"


def catalogue(lang=None):
    lang = lang or language()
    try:
        data = json.loads((DIR / f"{lang}.json").read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def ui(key, lang=None):
    """a report label in the session language (the English key when it is not translated)"""
    v = catalogue(lang).get("_ui", {}).get(key)
    return v if isinstance(v, str) and v else key


def localize(rep, lang=None):
    """a copy of the report dict whose checks carry translated name/what/why"""
    cat = catalogue(lang)
    if not cat:
        return rep
    checks = []
    for ch in rep["checks"]:
        mine = cat.get(ch["id"])
        if isinstance(mine, dict):
            ch = {**ch, **{k: v for k, v in mine.items() if k in ("name", "what", "why") and isinstance(v, str) and v}}
        checks.append(ch)
    return {**rep, "checks": checks}
