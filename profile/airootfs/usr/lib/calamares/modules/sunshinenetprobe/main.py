#!/usr/bin/env python3
"""Calamares job: tells the packages module the truth about the internet (research/330 B3).

Calamares takes hasInternet from the network manager. A Wi-Fi without a way out (router without uplink, captive portal) counts as online, and
the packages module then ran `pacman -Sy` against 425 mirrors with no end, then failed after the disk was partitioned. This job tests the
connection with short timeouts and sets hasInternet from that: without a real way out the chosen packages wait for the first update.
"""
import subprocess

try:
    import libcalamares
except ImportError:                      # unit tests
    libcalamares = None

URLS = ("https://geo.mirror.pkgbuild.com/", "https://archlinux.org/", "https://mirrors.kernel.org/archlinux/")
SECONDS = 8


def pretty_name():
    return "Checking the internet connection"


def probe(urls=URLS, seconds=SECONDS, runner=subprocess.run):
    for url in urls:
        try:
            if runner(["curl", "-fsI", "--max-time", str(seconds), url], capture_output=True, timeout=seconds + 5).returncode == 0:
                return True
        except (OSError, subprocess.TimeoutExpired):
            continue
    return False


def run():
    store = libcalamares.globalstorage
    if store.value("hasInternet") and not probe():
        libcalamares.utils.warning("The network is up but nothing answers: the packages that need the internet are left for the first update")
        store.insert("hasInternet", False)
    return None
