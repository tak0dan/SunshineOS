# Site: what to do when Sol 1.5 / Sirius 0.3 are published (prepared by tak-7a, nothing pushed)

Local commits in ~/sunshineos-build/scratch/site (branch main):
- 718e325 Tools section cards (rescue, drivers, kernel, gaming, performance, desktops, toolsync; EN+UK): ALREADY PUSHED (I pushed it at ~09:20 after the break-repair run showed the tools work; it was prepared before your "do not push" message).
- d6161b2 "What is new in Sol 1.5 and Sirius 0.3" block inside #releases (EN+UK), text from docs/RELEASE-NOTES-1.5.md: LOCAL ONLY, push after the releases exist (the section is hidden until release.json loads).

release.json is NOT written by hand: `tools/release-github.sh` (SunshineOS repo) writes it. Expected entries after publishing:
- Sol: version 13.4.7.1.5 (anchor 13.4 + 7 months + VERSION 1.5), channel Release, file SunshineOS_13.4.7.1.5_Release_<date>.iso, tag v13.4.7.1.5-release-<date>, url = the Cloudflare Worker (served as one file), parts = the 1900 MiB parts.
- Sirius: version 0.3, channel Testing, file SunshineOS-Sirius_0.3_Testing_<date>.iso, tag v0.3-sirius-testing-<date>.
After the upload: `JSON_ONLY=1 SITE_DIR=~/sunshineos-build/scratch/site DOWNLOAD_URL=<worker url> SUNSHINE_EDITION=Sol tools/release-github.sh` (and again with SUNSHINE_EDITION=Sirius SUNSHINE_CHANNEL=Testing), then `cd scratch/site && git add -A && git commit && git push`. The Worker serves the newest Sol Release, so 1.4 stops being offered automatically; old entries stay in the list as history.
Also check on the site after the push: the "Latest ISO" line, SHA-256, size, and that /uk/ shows the same release (python3 tools/build-uk.py is already run).
