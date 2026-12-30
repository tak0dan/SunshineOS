#!/usr/bin/env bash
# Run the maximal matrix (test/install-matrix-maximal.jsonl, best evidence first, tiers 1..6) with the update path after each install.
#   test/runmatrix-maximal.sh ISO [RESULTS.jsonl]
# Two guests (vm.lock + vm2.lock) while the 1-minute load is under 10 and RAM allows, otherwise one. Regenerate the file with
#   python3 test/generate_install_matrix.py --maximal test/install-matrix-maximal.jsonl
set -euo pipefail
cd "$(dirname "$0")/.."
iso=${1:?usage: runmatrix-maximal.sh ISO [RESULTS.jsonl]}; results=${2:-test/matrix-results/maximal.jsonl}
avail=$(df --output=avail -BG /home | tail -1 | tr -dc 0-9)
[ "$avail" -gt 24 ] || { echo "runmatrix-maximal: /home has $avail GB free, 24 GB needed" >&2; exit 1; }
export SUNSHINE_UPDATE_PATH=1 QVM_TTY=1 QVM_DISPLAY=none QVM_MEM=3072 QVM_SMP=2 QVM_GPU=${QVM_GPU:-0} QVM_KEY_DELAY=${QVM_KEY_DELAY:-0.6} SUNSHINE_AFTER_LOGIN_WAIT=100
export SUNSHINE_MATRIX_TMP=${SUNSHINE_MATRIX_TMP:-/var/tmp/sunshine-qvm-matrix}
mkdir -p "$SUNSHINE_MATRIX_TMP" "$(dirname "$results")"
exec nice -n10 python3 -u test/run_install_matrix.py "$iso" test/install-matrix-maximal.jsonl --results "$results" --boot-wait 240 --two-guests
