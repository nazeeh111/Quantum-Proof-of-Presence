#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
PYTHON=${PYTHON:-python3}
mkdir -p build
out=$(mktemp -d build/stop.XXXXXXXX)
"$PYTHON" -m qpv data/demo.plan data/demo.jsonl "$out/result"
"$PYTHON" -I check.py data/demo.plan "$out/result/trace.jsonl" "$out/result/certificate.json" --require-crossing
printf 'Output in %s/result\n' "$out"
