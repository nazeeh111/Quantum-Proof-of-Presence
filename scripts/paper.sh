#!/bin/sh
# Build from an unpacked copy of the exact submission bundle.
set -eu
cd "$(dirname "$0")/.."
mode=build
case "$#:$*" in
  0:) ;;
  1:--verify) mode=verify ;;
  *) echo "Usage: ./scripts/paper.sh [--verify]" >&2; exit 2 ;;
esac
mkdir -p build
if [ "$mode" = build ]; then
  mkdir -p output/pdf
  python3 scripts/paper_assets.py
  python3 scripts/extra_tables.py
  python3 -I scripts/host_tables.py
  python3 -I scripts/startup_report.py
  python3 -I scripts/lead_figure.py
fi
exec python3 -I scripts/compile_paper.py bell-position "$@"
