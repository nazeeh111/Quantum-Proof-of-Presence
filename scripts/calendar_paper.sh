#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
exec "${PYTHON:-python3}" -I scripts/compile_paper.py finite-delivery "$@"
