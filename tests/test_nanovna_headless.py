"""Offline tests for segmented CH0 sweeps and one-port calibration."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import nanovna_headless as vna


class HeadlessTests(unittest.TestCase):
    def test_segment_boundaries(self):
        f = vna.grid(3000000, 30000000, 1001)

        def reply(cmd, name):
            _, start, end, size, mask = cmd.split()
            self.assertEqual((size, mask), ("101", "27"))
            rows = [f"{x} 0.1 -0.2" for x in range(int(start), int(end)+1, 27000)]
            return "\r\n".join([cmd, *rows, "ch> "]).encode()

        record = Mock()
        np.testing.assert_allclose(vna.join(f, reply, record), [.1-.2j]*1001)
        self.assertEqual(record.log.call_count, 9)
        for old, new in [(b"3027000", b"3027001"), (b"0.1 ", b"nan "), (b" 27\r", b" 3\r")]:
            def bad(cmd, name):
                return reply(cmd, name).replace(old, new)
            with self.assertRaises(ValueError):
                vna.join(f, bad, record)

    def test_fit_and_correct(self):
        f = vna.grid(3000000, 30000000, 10001)
        phase = np.exp(-1j*f/1e7)

        def instrument(gamma):
            return .01j + .09*phase*gamma/(1-.04j*gamma)

        terms = vna.fit(*map(instrument, (0, 1, -1)))
        expected = .35*phase
        np.testing.assert_allclose(vna.correct(instrument(expected), *terms), expected)
        with self.assertRaises(ValueError):
            vna.fit(*map(instrument, (0, 1, 1)))

    def test_reject_incompatible_profile(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            setup = dict(fixture="clips", grid=[1, 3, 3], unit="A")
            (d/"metadata.json").write_text(json.dumps(dict(role="check", setup=setup)))
            for change in [dict(fixture="SMA"), dict(grid=[1, 5, 3]), dict(unit="B")]:
                with self.assertRaisesRegex(ValueError, "mismatch"):
                    vna.read(d, setup={**setup, **change})
