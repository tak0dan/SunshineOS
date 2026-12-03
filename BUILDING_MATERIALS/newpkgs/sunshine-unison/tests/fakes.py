#!/usr/bin/env python3
"""Fake kreadconfig6 / kwriteconfig6 / xfconf-query / gsettings that keep their values in $FAKE_STORE."""
import json, os, sys
name, a = os.path.basename(sys.argv[0]), sys.argv[1:]
path = os.environ["FAKE_STORE"]
store = json.load(open(path)) if os.path.exists(path) else {}
def save():
    with open(path, "w") as f: json.dump(store, f)
def opt(flag): return a[a.index(flag) + 1]
if name in ("kreadconfig6", "kwriteconfig6"):
    key = "k:" + opt("--file") + ":" + "/".join(a[i + 1] for i, x in enumerate(a) if x == "--group") + ":" + opt("--key")
    if name == "kreadconfig6": print(store.get(key, opt("--default")))
    elif "--delete" in a: store.pop(key, None); save()
    else: store[key] = a[-1]; save()
elif name == "xfconf-query":
    channel = opt("-c")
    if "-l" in a: print("\n".join(k.split(":", 2)[2] for k in store if k.startswith(f"x:{channel}:"))); sys.exit(0)
    key = f"x:{channel}:{opt('-p')}"
    if "-s" in a: store[key] = opt("-s"); save()
    elif "-r" in a: store.pop(key, None); save()
    elif key in store: print(store[key])
    else: sys.exit(1)
elif name == "plasma-apply-colorscheme":
    store["k:kdeglobals:General:ColorScheme"] = a[0]; save()
elif name in ("plasma-apply-wallpaperimage", "qdbus6"):
    pass
elif name == "gsettings":
    key = f"g:{a[1]}:{a[2]}"
    if a[0] == "get": print("'%s'" % store.get(key, "default"))
    elif a[0] == "set": store[key] = a[3]; save()
    else: store.pop(key, None); save()
