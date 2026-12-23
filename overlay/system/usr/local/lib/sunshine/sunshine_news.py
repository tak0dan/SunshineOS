"""What's new: Sunshine OS news (news.json of the site, a copy ships with the system) and the Arch Linux news, for Welcome, the updater and `sunshine-news`.
news.json: {"items": [{"date": "2026-12-23", "title": "...", "body": "...", "url": "...", "title_uk": "...", "body_uk": "..."}]}"""
import datetime
import email.utils
import html
import json
import os
import re
import time
import urllib.request

NEWS_URL = os.environ.get("SUNSHINE_NEWS_URL", "https://tak0dan.github.io/sunshineos-site/news.json")
ARCH_URL = os.environ.get("SUNSHINE_ARCH_NEWS_URL", "https://archlinux.org/feeds/news/")
BUNDLED = os.environ.get("SUNSHINE_NEWS_FILE", "/usr/share/sunshine/news.json")
CACHE_DIR = os.path.join(os.environ.get("XDG_CACHE_HOME", os.path.expanduser("~/.cache")), "sunshine")
CONF_DIR = os.path.join(os.environ.get("XDG_CONFIG_HOME", os.path.expanduser("~/.config")), "sunshine")
SEEN = os.path.join(CONF_DIR, "news-seen")
ACTION = re.compile(r"intervention|manual|requires? (manual|action)|before (you )?upgrad", re.I)   # the words update-run stops on


def _get(url, timeout=6):
    with urllib.request.urlopen(url, timeout=timeout) as r:     # noqa: S310 (https, or file:// in the tests)
        return r.read().decode("utf-8", "replace")


def _localize(item, lang):
    out = {k: item.get(k, "") for k in ("date", "title", "body", "url")}
    for k in ("title", "body"):
        out[k] = item.get(f"{k}_{lang}") or out[k]
    return out


def sunshine_news(lang="en", online=True):
    """Newest first. The site when reachable (and remembered), else the remembered copy, else the one shipped with the system."""
    cache = os.path.join(CACHE_DIR, "news.json")
    data = None
    if online:
        try:
            text = _get(NEWS_URL)
            data = json.loads(text)
            os.makedirs(CACHE_DIR, exist_ok=True)
            with open(cache, "w", encoding="utf-8") as f:
                f.write(text)
        except (OSError, ValueError):
            data = None
    for path in (cache, BUNDLED):
        if data is not None:
            break
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, ValueError):
            pass
    items = [_localize(i, lang) for i in (data or {}).get("items", []) if isinstance(i, dict) and i.get("title")]
    return sorted(items, key=lambda i: i["date"], reverse=True)


def _arch_feed(online, ttl):
    """The Arch news feed: the remembered copy while it is younger than ttl seconds, else the site; the older copy when the site fails."""
    cache = os.path.join(CACHE_DIR, "arch-news.xml")
    try:
        fresh = ttl and time.time() - os.path.getmtime(cache) < ttl
    except OSError:
        fresh = False
    if not fresh and online:
        try:
            text = _get(ARCH_URL, 8)
            os.makedirs(CACHE_DIR, exist_ok=True)
            with open(cache, "w", encoding="utf-8") as f:
                f.write(text)
            return text
        except OSError:
            pass
    if ttl:
        try:
            with open(cache, encoding="utf-8") as f:
                return f.read()
        except OSError:
            pass
    return ""


def arch_news(limit=5, online=True, ttl=0):
    """The latest Arch Linux news as {date, title, url, action, text}; action is True for a change that needs the user before updating.
    ttl > 0 keeps the feed for that many seconds and answers from the remembered copy when the site cannot be reached (the notifier)."""
    feed = _arch_feed(online, ttl) if (online or ttl) else ""
    out = []
    for it in re.findall(r"<item>(.*?)</item>", feed, re.S)[:limit]:
        def field(name):
            m = re.search(rf"<{name}>(.*?)</{name}>", it, re.S)
            return html.unescape(m.group(1)).strip() if m else ""
        try:
            when = email.utils.parsedate_to_datetime(field("pubDate"))
        except (TypeError, ValueError):
            continue
        recent = (datetime.datetime.now(datetime.timezone.utc) - when).days <= 21
        text = re.sub(r"<[^>]+>", " ", field("title") + " " + html.unescape(field("description")))
        out.append({"date": when.date().isoformat(), "title": field("title"), "url": field("link"), "text": text,
                    "action": recent and bool(ACTION.search(field("title") + field("description"))),
                    "age": (datetime.datetime.now(datetime.timezone.utc) - when).days})
    return out


def seen_date():
    try:
        with open(SEEN) as f:
            return f.read().strip()
    except OSError:
        return ""


def unseen(items):
    """The items newer than the day the user last opened What's new."""
    last = seen_date()
    return [i for i in items if i["date"] > last]


def mark_seen(items):
    if not items:
        return
    os.makedirs(CONF_DIR, exist_ok=True)
    with open(SEEN, "w") as f:
        f.write(max(i["date"] for i in items))


def markdown(items, arch, labels=("Sunshine OS", "Arch Linux", "Needs your action before updating")):
    """The text of the What's new window."""
    out = [f"## {labels[0]}\n"]
    for i in items:
        out.append(f"### {i['title']}\n*{i['date']}*\n\n{i['body']}" + (f"\n\n[{i['url']}]({i['url']})" if i["url"] else "") + "\n")
    if arch:
        out.append(f"## {labels[1]}\n")
        for a in arch:
            out.append(f"- *{a['date']}* [{a['title']}]({a['url']})" + (f" **{labels[2]}**" if a["action"] else ""))
    return "\n".join(out)
