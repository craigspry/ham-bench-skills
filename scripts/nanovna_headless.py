"""Segmented NanoVNA-H acquisition and offline three-term one-port calibration."""
import argparse
import json
from pathlib import Path

import numpy as np

from lab_serial import Capture, instrument_port

VERSION = "1.2.46"
ROLES = ("load", "open", "short", "check", "dut")


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def grid(start, stop, points):
    require(0 < start < stop and points >= 2, "Invalid span or count")
    step, residue = divmod(stop - start, points - 1)
    require(step and not residue, "Choose an integer Hz step for the requested grid")
    return np.arange(points, dtype=np.int64) * step + start


def csv(path, header, *columns):
    with path.open("x") as stream:
        np.savetxt(stream, np.column_stack(columns), delimiter=",", header=header,
                   comments="", fmt=["%d"] + ["%.17g"] * (len(columns)-1))


def join(f, query, capture):
    values = np.empty(len(f), dtype=complex)
    joins = []
    for index, offset in enumerate(range(0, len(f)-1, 100)):
        part = f[offset:offset+101]
        command = f"scan {part[0]} {part[-1]} {len(part)} 27"
        raw = query(command, f"segment{index}")
        lines = raw.strip().splitlines()
        require(lines[0].strip() == command.encode() and lines[-1].strip() == b"ch>",
                f"Unexpected reply to {command}")
        data = np.loadtxt(lines[1:-1])
        require(data.shape == (len(part), 3) and np.isfinite(data).all()
                and np.array_equal(part, data[:, 0]), f"Bad grid or data in {command}")
        z = data[:, 1] + 1j*data[:, 2]
        if index:
            joins.append(abs(values[offset]-z[0]))
            capture.log(f"Join at {part[0]} Hz, absolute complex difference {joins[-1]:.9g}")
        values[offset:offset+len(part)] = z
    if joins:
        print("Largest duplicate difference", max(joins))
    return values


def save(c, meta):
    (c.path / "metadata.json").write_text(json.dumps(meta, indent=2) + "\n")
    print(c.path)


def acquire(args):
    f = grid(*args.grid)
    setup = dict(unit=args.unit, fixture=args.fixture, grid=args.grid,
                 firmware=VERSION, model="NanoVNA-H", mask=27)
    if args.replay:
        source = args.replay.resolve()
        require("NanoVNA-H " in (source/"setup.txt").read_text() and
                VERSION.encode() in (source/"version.raw").read_bytes().splitlines(),
                "Check replay source model and version")
        c = Capture("nanovna-headless-"+args.role, "offline",
                    f"Replayed CH0 {args.role} {source} {setup} {args.notes}")

        def replay(cmd, name):
            return (source/(name+".raw")).read_bytes()

        values = join(f, replay, c)
        finish(c, args, setup, f, values)
        return

    import serial
    port = instrument_port("NanoVNA-H", args.port)
    tty = Path(port).resolve().name
    device = (Path("/sys/class/tty") / tty / "device").resolve()
    require(any((d/"product").is_file() and (d/"product").read_text().strip() == "NanoVNA-H"
                for d in device.parents), "Expected NanoVNA-H USB product")
    with serial.Serial(port, 115200, timeout=15, write_timeout=2, exclusive=True) as serial_port:
        c = Capture("nanovna-headless-"+args.role, port,
                    f"Headless NanoVNA-H CH0 {args.role} {setup} {args.notes}")
        print("Capture started", c.path, flush=True)

        def query(cmd, name):
            return c.query(serial_port, cmd, name, terminator=b"\r", prompt=b"ch> ")

        query("", "prompt")
        require(VERSION.encode() in query("version", "version").splitlines(),
                "Verify bypass support on this firmware before use")
        before = [query(cmd, cmd) for cmd in ("sweep", "cal")]
        values = join(f, query, c)
        after = [query(cmd, cmd+"-after") for cmd in ("sweep", "cal")]
        require(before == after, "Instrument settings changed during scan, inspect raw replies")
    finish(c, args, setup, f, values)


def finish(c, args, setup, f, values):
    csv(c.path/"uncorrected.csv", "frequency_hz,m_real,m_imag", f, values.real, values.imag)
    save(c, dict(setup=setup, role=args.role, notes=args.notes))


def read(path, role=None, setup=None):
    meta = json.loads((path/"metadata.json").read_text())
    require(role is None or meta["role"] == role, f"Expected {role} at {path}")
    require(setup is None or setup == meta["setup"], "Unit, fixture, grid or firmware mismatch")
    cal = meta["role"] == "osl"
    file = "coefficients.csv" if cal else "uncorrected.csv"
    a = np.loadtxt(path/file, delimiter=",", skiprows=1)
    f = grid(*meta["setup"]["grid"])
    require(a.shape == (len(f), 7 if cal else 3) and np.array_equal(a[:, 0], f)
            and np.isfinite(a).all(), f"Invalid {file}")
    return meta, f, (a[:, 1::2]+1j*a[:, 2::2]).T


def fit(load, opened, short):
    a, b = opened-load, short-load
    require(min(abs(a).min(), abs(b).min(), abs(a-b).min()) > 1e-6,
            "Indistinguishable standards, check connections")
    match = (a+b)/(a-b)
    return load, match, a*(1-match)


def calibrate(args):
    sources = [args.load, args.open, args.short]
    meta, f, (load,) = read(args.load, "load")
    setup = meta["setup"]
    opened, short = [read(p, role, setup)[2][0] for p, role in zip(sources[1:], ROLES[1:3])]
    terms = fit(load, opened, short)
    c = Capture("nanovna-headless-osl", "offline", f"Ideal CH0 OSL, 50 ohms, {setup}, {sources}")
    csv(c.path/"coefficients.csv", "frequency_hz,D_real,D_imag,M_real,M_imag,T_real,T_imag",
        f, *(v for z in terms for v in (z.real, z.imag)))
    save(c, dict(setup=setup, role="osl", sources=[p.name for p in sources]))


def correct(measured, directivity, match, tracking):
    delta = measured-directivity
    denominator = tracking+match*delta
    require(np.all(abs(denominator) > 1e-12), "Singular correction")
    return delta/denominator


def apply(args):
    cal, f, terms = read(args.calibration, "osl")
    meta, _, (measured,) = read(args.measurement, setup=cal["setup"])
    require(meta["role"] in ("dut", "check"), "Use a fresh DUT or check capture")
    gamma = correct(measured, *terms)
    c = Capture("nanovna-headless-result", "offline",
                f"CH0 {args.measurement} corrected with {args.calibration}")
    csv(c.path/"s11.csv", "frequency_hz,s11_real,s11_imag", f, gamma.real, gamma.imag)
    if meta["role"] == "check":
        require(np.all(abs(1-gamma) > 1e-12), "Open circuit during load check")
        z = 50*(1+gamma)/(1-gamma)
        error = abs(z-50)
        csv(c.path/"check.csv", "frequency_hz,R_ohm,X_ohm,error_ohm", f, z.real, z.imag, error)
        summary = f"Absolute error vs 50 ohms, median {np.median(error):.6g}, max {max(error):.6g} at {f[error.argmax()]} Hz"
        print(summary)
        c.log(summary)
    save(c, dict(setup=cal["setup"], role="result", calibration=args.calibration.name,
                 measurement=args.measurement.name))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(required=True)
    acq = actions.add_parser("capture")
    acq.add_argument("role", choices=ROLES)
    acq.add_argument("--grid", nargs=3, type=int, default=[3000000, 30000000, 1001],
                     metavar=("START_HZ", "STOP_HZ", "POINTS"))
    for key in ("unit", "fixture", "notes"):
        acq.add_argument("--"+key, required=True)
    acq.add_argument("--port")
    acq.add_argument("--replay", type=Path, help="Read archived segment replies instead of opening USB")
    acq.set_defaults(run=acquire)
    for name, fn, keys in [("fit", calibrate, ("load", "open", "short")),
                           ("apply", apply, ("calibration", "measurement"))]:
        action = actions.add_parser(name)
        for key in keys:
            action.add_argument(key, type=Path)
        action.set_defaults(run=fn)
    args = parser.parse_args()
    args.run(args)


if __name__ == "__main__":
    main()
