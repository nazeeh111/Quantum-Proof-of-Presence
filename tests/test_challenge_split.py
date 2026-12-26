"""Verify the seeded byte convention independently of Bell and archive scores."""

import importlib.util
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(
    shutil.which("cc") and importlib.util.find_spec("numpy"),
    "C compiler and NumPy required",
)
class SyntheticSplit(unittest.TestCase):
    def test_exact_length_and_equal_parity_corruption(self):
        import numpy as np

        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as root:
            root = Path(root)
            exe = root / "readout"
            subprocess.run(
                [
                    "cc",
                    "-std=c11",
                    "-Wall",
                    "-Wextra",
                    "-Werror",
                    "-O2",
                    ROOT / "native/split_audit.c",
                    "-o",
                    exe,
                ],
                check=True,
            )
            f = root / "control"
            for which, n, seed in (
                ("march", 55_110_210, 2026122647),
                ("colorado", 60_000_000, 2026122042),
            ):
                command = [exe, which, f]
                gen = np.random.Generator(np.random.PCG64(seed))
                with f.open("wb") as stream:
                    for i in range(0, n, 250_000):
                        take = min(n - i, 250_000)
                        # V=U on this control so every recovered Y is zero.
                        u = gen.integers(0, 2, take, dtype=np.uint8)
                        stream.write((u * 6).tobytes())
                subprocess.run(command, check=True, capture_output=True)
                for index in (0, 250_000, n - 1):
                    with f.open("r+b") as stream:
                        stream.seek(index)
                        old = stream.read(1)
                        stream.seek(index)
                        stream.write(bytes([old[0] ^ 6]))
                        stream.flush()
                        reply = subprocess.run(
                            command, check=False, capture_output=True, text=True
                        )
                        self.assertEqual(reply.returncode, 1)
                        self.assertIn(f"index {index}\n", reply.stderr)
                        stream.seek(index)
                        stream.write(old)
                with f.open("ab") as stream:
                    stream.write(b"\0")
                self.assertEqual(
                    subprocess.run(
                        command, check=False, capture_output=True
                    ).returncode,
                    1,
                )
                with f.open("r+b") as stream:
                    stream.truncate(n - 1)
                self.assertEqual(
                    subprocess.run(
                        command, check=False, capture_output=True
                    ).returncode,
                    1,
                )
