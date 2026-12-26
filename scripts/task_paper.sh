#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
py=${PYTHON:-python3}
"$py" -I scripts/task_frontier.py
exec "$py" -I scripts/compile_paper.py shared-settings "$@"
