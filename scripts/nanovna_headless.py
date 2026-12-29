"""Segmented NanoVNA-H acquisition and offline forward S11/S21 calibration."""
import argparse
import json
from pathlib import Path

import numpy as np

from lab_serial import Capture, instrument_port

VERSION = "1.2.46"
OSL = ("load", "open", "short")
IT = ("isolation", "through")
STANDARDS = {"reflection": OSL, "transmission": IT, "combined": OSL + IT}
MASK = {"reflection": 27, "transmission": 61, "combined": 63}
CHANNELS = {"reflection": ("s11",), "transmission": ("s21",), "combined": ("s11", "s21")}
ROLES = OSL + IT + ("check", "through-check", "dut")


def mode_of(setup):
    mode = setup.get("mode", "reflection")
    require(mode in MASK and setup["mask"] == MASK[mode], "Invalid mode or scan mask")
    return mode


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


def join(f, query, capture, mode="reflection"):
    channels = CHANNELS[mode]
    values = np.empty((len(f), len(channels)), dtype=complex)
    joins = []
    for index, offset in enumerate(range(0, len(f)-1, 100)):
        part = f[offset:offset+101]
        command = f"scan {part[0]} {part[-1]} {len(part)} {MASK[mode]}"
        raw = query(command, f"segment{index}")
        lines = raw.strip().splitlines()
        require(lines and lines[0].strip() == command.encode() and lines[-1].strip() == b"ch>",
                f"Unexpected reply to {command}")
        data = np.loadtxt(lines[1:-1])
        require(data.shape == (len(part), 1+2*len(channels)) and np.isfinite(data).all()
                and np.array_equal(part, data[:, 0]), f"Bad grid or data in {command}")
        z = data[:, 1::2] + 1j*data[:, 2::2]
        if index:
            joins.append(abs(values[offset]-z[0]).max())
            capture.log(f"Join at {part[0]} Hz, maximum absolute complex difference {joins[-1]:.9g}")
        values[offset:offset+len(part)] = z
    if joins:
        print("Largest duplicate difference", max(joins))
    return values[:, 0] if len(channels) == 1 else values


def save(c, meta):
    (c.path / "metadata.json").write_text(json.dumps(meta, indent=2) + "\n")
    print(c.path)


def acquire(args):
    f = grid(*args.grid)
    setup = dict(unit=args.unit, fixture=args.fixture, grid=args.grid,
                 firmware=VERSION, model="NanoVNA-H", mask=MASK[args.mode])
    if args.mode != "reflection":
        setup["mode"] = args.mode
    valid = STANDARDS[args.mode] + ("dut",)
    if "s11" in CHANNELS[args.mode]:
        valid += ("check",)
    if "s21" in CHANNELS[args.mode]:
        valid += ("through-check",)
    require(args.role in valid, f"{args.mode} roles: {valid}")
    if args.replay:
        source = args.replay.resolve()
        require("NanoVNA-H " in (source/"setup.txt").read_text() and
                VERSION.encode() in (source/"version.raw").read_bytes().splitlines(),
                "Check replay source model and version")
        if (source/"metadata.json").exists():
            original = json.loads((source/"metadata.json").read_text())
            require(original["setup"] == setup and original["role"] == args.role,
                    "Replay setup or role mismatch")
        c = Capture("nanovna-headless-"+args.role, "offline",
                    f"Replayed NanoVNA-H {args.role} {source} {setup} {args.notes}")

        def replay(cmd, name):
            return (source/(name+".raw")).read_bytes()

        values = join(f, replay, c, args.mode)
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
                    f"Headless NanoVNA-H {args.role} {setup} {args.notes}")
        print("Capture started", c.path, flush=True)

        def query(cmd, name):
            return c.query(serial_port, cmd, name, terminator=b"\r", prompt=b"ch> ")

        query("", "prompt")
        require(VERSION.encode() in query("version", "version").splitlines(),
                "Verify bypass support on this firmware before use")
        before = [query(cmd, cmd) for cmd in ("sweep", "cal")]
        values = join(f, query, c, args.mode)
        after = [query(cmd, cmd+"-after") for cmd in ("sweep", "cal")]
        require(before == after, "Instrument settings changed during scan, inspect raw replies")
    finish(c, args, setup, f, values)


def finish(c, args, setup, f, values):
    names = ("m",) if args.mode == "reflection" else CHANNELS[args.mode]
    complex_csv(c.path/"uncorrected.csv", f, names, values.reshape(len(f), -1).T)
    save(c, dict(setup=setup, role=args.role, notes=args.notes))


def complex_csv(path, f, names, values):
    header = "frequency_hz" + "".join(f",{n}_real,{n}_imag" for n in names)
    csv(path, header, f, *(v for z in values for v in (z.real, z.imag)))


def read(path, role=None, setup=None):
    meta = json.loads((path/"metadata.json").read_text())
    require(role is None or meta["role"] == role, f"Expected {role} at {path}")
    require(setup is None or setup == meta["setup"], "Unit, fixture, grid, mode or firmware mismatch")
    mode = mode_of(meta["setup"])
    cal = meta["role"] in ("osl", "forward")
    count = len(STANDARDS[mode] if cal else CHANNELS[mode])
    file = "coefficients.csv" if cal else "uncorrected.csv"
    a = np.loadtxt(path/file, delimiter=",", skiprows=1)
    f = grid(*meta["setup"]["grid"])
    require(a.shape == (len(f), 1+2*count) and np.array_equal(a[:, 0], f)
            and np.isfinite(a).all(), f"Invalid {file}")
    return meta, f, (a[:, 1::2]+1j*a[:, 2::2]).T


def fit(load, opened, short):
    a, b = opened-load, short-load
    require(min(abs(a).min(), abs(b).min(), abs(a-b).min()) > 1e-6,
            "Indistinguishable standards, check connections")
    match = (a+b)/(a-b)
    return load, match, a*(1-match)


def calibrate(args):
    sources = args.standards
    meta, f, _ = read(sources[0])
    setup = meta["setup"]
    mode = mode_of(setup)
    roles = STANDARDS[mode]
    require(len(sources) == len(roles), f"Expected standards in order: {roles}")
    data = {role: read(path, role, setup)[2] for role, path in zip(roles, sources)}
    names, terms = (), ()
    if "s11" in CHANNELS[mode]:
        names = ("D", "M", "T")
        terms = fit(*(data[r][0] for r in OSL))
    if "s21" in CHANNELS[mode]:
        leakage = data["isolation"][-1]
        gain = data["through"][-1] - leakage
        require(np.all(abs(gain) > 1e-6), "Through indistinguishable from isolation")
        names += ("isolation", "gain")
        terms += (leakage, gain)
    role = "osl" if mode == "reflection" else "forward"
    c = Capture("nanovna-headless-"+role, "offline", f"Ideal standards, 50 ohms, {setup}, {sources}")
    complex_csv(c.path/"coefficients.csv", f, names, terms)
    save(c, dict(setup=setup, role=role, sources=[p.name for p in sources]))


def correct(measured, directivity, match, tracking):
    delta = measured-directivity
    denominator = tracking+match*delta
    require(np.all(abs(denominator) > 1e-12), "Singular correction")
    return delta/denominator


def apply(args):
    cal, f, terms = read(args.calibration)
    mode = mode_of(cal["setup"])
    require(cal["role"] == ("osl" if mode == "reflection" else "forward"), "Expected calibration")
    meta, _, measured = read(args.measurement, setup=cal["setup"])
    role = meta["role"]
    require(role in ("dut", "check", "through-check"), "Use a fresh DUT or check capture")
    results = {}
    if "s11" in CHANNELS[mode]:
        gamma = correct(measured[0], *terms[:3])
        results["s11"] = gamma
    if "s21" in CHANNELS[mode]:
        leakage, gain = terms[-2:]
        require(np.all(abs(gain) > 1e-6), "Invalid transmission gain")
        transmission = (measured[-1]-leakage)/gain
        if mode == "combined":
            transmission *= 1-terms[1]*gamma
        results["s21"] = transmission
    c = Capture("nanovna-headless-result", "offline",
                f"{mode} {args.measurement} corrected with {args.calibration}")
    for name, values in results.items():
        complex_csv(c.path/(name+".csv"), f, (name,), (values,))
    if role == "through-check":
        error = abs(results["s21"]-1)
        csv(c.path/"check.csv", "frequency_hz,complex_error_magnitude", f, error)
        summary = (f"Absolute complex error vs unity, median {np.median(error):.6g}, "
                   f"max {max(error):.6g} at {f[error.argmax()]} Hz")
        print(summary)
        c.log(summary)
    if role == "check":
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
    acq.add_argument("--mode", choices=STANDARDS, default="reflection")
    acq.add_argument("role", choices=ROLES)
    acq.add_argument("--grid", nargs=3, type=int, default=[3000000, 30000000, 1001],
                     metavar=("START_HZ", "STOP_HZ", "POINTS"))
    for key in ("unit", "fixture", "notes"):
        acq.add_argument("--"+key, required=True)
    acq.add_argument("--port")
    acq.add_argument("--replay", type=Path, help="Read archived segment replies instead of opening USB")
    acq.set_defaults(run=acquire)
    profile = actions.add_parser("fit")
    profile.add_argument("standards", nargs="+", type=Path,
                          help="load open short (reflection), isolation through (transmission), or both in order")
    profile.set_defaults(run=calibrate)
    result = actions.add_parser("apply")
    result.add_argument("calibration", type=Path)
    result.add_argument("measurement", type=Path)
    result.set_defaults(run=apply)
    args = parser.parse_args()
    args.run(args)


if __name__ == "__main__":
    main()
