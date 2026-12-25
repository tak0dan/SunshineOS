#!/usr/bin/env bash
# Run the stable-readiness install matrix (test/install-matrix-ready.jsonl) against one ISO. Pattern of the release shrimp's runmatrix3.sh.
#   test/runmatrix-ready.sh ISO [RESULTS.jsonl]
# Only start it when the release shrimp has said the VM lock is free; it takes ~25 min per case (see docs/STABLE-CRITERIA.md).
set -euo pipefail
cd "$(dirname "$0")/.."
iso=${1:?usage: runmatrix-ready.sh ISO [RESULTS.jsonl]}; results=${2:-test/matrix-results/ready.jsonl}
avail=$(df --output=avail -BG /home | tail -1 | tr -dc 0-9)
[ "$avail" -gt 10 ] || { echo "runmatrix-ready: /home has $avail GB free, 10 GB needed" >&2; exit 1; }
export QVM_TTY=1 QVM_DISPLAY=none QVM_MEM=3072 SUNSHINE_AFTER_LOGIN_WAIT=100
export SUNSHINE_MATRIX_TMP=${SUNSHINE_MATRIX_TMP:-/var/tmp/sunshine-qvm-matrix}
mkdir -p "$SUNSHINE_MATRIX_TMP" "$(dirname "$results")"
exec flock "${SUNSHINE_VM_LOCK:-/home/tak/shrimp-work/locks/vm.lock}" python3 -u test/run_install_matrix.py "$iso" test/install-matrix-ready.jsonl --results "$results" --boot-wait 150
