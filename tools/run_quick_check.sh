#!/bin/bash
set -e
cd "$(dirname "$0")/.."
bash src/grammar_dynamics/run_all.sh
OUT="$(mktemp -d)"
python3 -I -B src/translation/scripts/run_repro.py "$OUT/translation_out" | tail -3
