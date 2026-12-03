#!/usr/bin/env bash
# Wrapper: the whole pipeline lives in the repo now (src/make-iso.sh). Usage: ./build-all.sh [--clean]
cd "$(dirname "$0")/src" && exec ./make-iso.sh "$@"
