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

    def test_forward_workflows(self):
        from contextlib import redirect_stdout
        from io import StringIO
        from unittest.mock import patch
        import lab_serial

        for mode, mask in (("reflection", 27), ("transmission", 61), ("combined", 63)):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as tmp, patch.object(
                    lab_serial, "ROOT", Path(tmp)):
                source = Path(tmp)
                (source/"setup.txt").write_text("NanoVNA-H test")
                (source/"version.raw").write_bytes(b"1.2.46\r\n")

                def run(*args):
                    with patch.object(sys, "argv", ["vna", *map(str, args)]), redirect_stdout(StringIO()) as out:
                        vna.main()
                    return Path(out.getvalue().splitlines()[-1])

                def capture(role, gamma=0, forward=0):
                    m = .03j + .9*gamma/(1-.12j*gamma)
                    t = .001j + (.6-.2j)*forward/(1-.12j*gamma)
                    channels = {"reflection": [m], "transmission": [t], "combined": [m, t]}
                    row = " ".join(f"{z.real} {z.imag}" for z in channels[mode])
                    for i, (start, stop) in enumerate(((1, 101), (101, 102))):
                        reply = [f"scan {start} {stop} {stop-start+1} {mask}"]
                        reply.extend(f"{x} {row}" for x in range(start, stop+1))
                        (source/f"segment{i}.raw").write_text("\r\n".join(reply + ["ch> "]))
                    return run("capture", role, "--mode", mode, "--grid", 1, 102, 102,
                               "--unit", "test", "--fixture", "test", "--notes", "test", "--replay", source)

                standards = []
                if mode != "transmission":
                    standards.extend([capture("load"), capture("open", 1), capture("short", -1)])
                if mode != "reflection":
                    standards.extend([capture("isolation"), capture("through", forward=1)])
                    with self.assertRaisesRegex(ValueError, "indistinguishable"):
                        run("fit", *standards[:-1], capture("through"))
                with self.assertRaises(ValueError):
                    run("fit", *standards[:-1])
                cal = run("fit", *standards)
                gamma = 0 if mode == "transmission" else .3+.1j
                dut = capture("dut", gamma, -.2j)
                result = run("apply", cal, dut)
                for name, expected in (("s11", gamma), ("s21", -.2j)):
                    path = result/(name+".csv")
                    if name not in vna.CHANNELS[mode]:
                        self.assertFalse(path.exists())
                        continue
                    a = np.loadtxt(path, delimiter=",", skiprows=1)
                    np.testing.assert_allclose(a[:, 1]+1j*a[:, 2], expected)
                    check = capture("check") if name == "s11" else capture("through-check", forward=1)
                    errors = np.loadtxt(run("apply", cal, check)/"check.csv", delimiter=",", skiprows=1)
                    np.testing.assert_allclose(errors[:, -1], 0, atol=1e-12)
