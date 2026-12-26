"""A reboot cannot remove an enrollment from the conditional timing estimand."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from qpv.core import digest, wire
from scripts import serial_shutdown as handoff


class Disposition(unittest.TestCase):
    def test_binding(self):
        header = {
            "index": 343,
            "session": 100,
            "enrolled": 111,
            "order": ["wait", "overlap", "reference"],
            "seed": 123,
        }
        sample = {
            "profile": {"example": True},
            "records": [{"index": i} for i in range(343)],
        }
        group = {**header, "interrupted": True, "services": {}, "settled": 112}
        sample["records"].append(group)
        with (
            tempfile.TemporaryDirectory() as td,
            patch.object(handoff, "RECEIPT", Path(td) / "receipt.json"),
            patch.dict(handoff.EXPECTED, {"enrolled.json": digest(wire(header))}),
        ):
            handoff.RECEIPT.write_bytes(wire(handoff.commitment(sample)))
            handoff.validate(sample)
            sample["records"].append({"index": 344, "interrupted": False})
            handoff.validate(sample)
            for row, key, new in (
                (group, "interrupted", False),
                (group, "services", {"wait": {}}),
                (group, "order", list(reversed(header["order"]))),
                (group, "settled", 113),
                (sample["records"][-1], "index", 345),
                (sample["records"][10], "index", 9),
                (sample["profile"], "example", False),
            ):
                with patch.dict(row, {key: new}), self.assertRaises(ValueError):
                    handoff.validate(sample)
            with self.assertRaises(ValueError):
                handoff.validate({**sample, "records": sample["records"][:343]})
