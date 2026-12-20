"""Launch the isolated Python checker with a timed optional NumPy import."""

import runpy
import sys
import time
from pathlib import Path

if __name__ == "__main__":
    # The measured child supplies mode, an unused marker and the unmodified
    # checker's arguments. Neither the gate nor the verifier is imported here.
    if len(sys.argv) < 4 or not sys.flags.isolated or "numpy" in sys.modules:
        raise SystemExit("the checker needs a fresh isolated interpreter")
    mode = sys.argv[1]
    if mode == "early":
        import numpy

        if numpy.__version__ != "2.3.5":
            raise SystemExit("wrong NumPy version")
    elif mode != "deferred":
        raise SystemExit("unknown launch mode")
    stamp = time.perf_counter_ns()
    with Path(sys.argv[2]).open("x", encoding="ascii") as f:
        f.write(str(stamp))
    checker = Path(__file__).resolve().parents[1] / "check.py"
    sys.argv = [str(checker), *sys.argv[3:]]
    runpy.run_path(str(checker), run_name="__main__")
