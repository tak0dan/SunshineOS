#!/bin/sh
here=$(cd "$(dirname "$0")/.." && pwd)
"$here/state/tests/run.sh" || exit 1
cd "$here/engine" && exec python3 -m unittest discover -s tests -q
