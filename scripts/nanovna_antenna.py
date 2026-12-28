"""Capture NanoVNA S11, plot SWR, or overlay an Xnec2c impedance export."""
import argparse
import csv
import math
import re
from pathlib import Path

from lab_serial import Capture, instrument_port


def metrics(gamma):
    magnitude = abs(gamma)
    return (
        20 * math.log10(magnitude) if magnitude else -math.inf,
        (1 + magnitude) / (1 - magnitude) if magnitude < 1 else math.inf if magnitude == 1 else None,
        100 * magnitude**2,
    )


def sweep(args):
    import serial

    port = instrument_port(("NanoVNA-H", "NanoVNA-H4"), args.port)
    with serial.Serial(port, 115200, timeout=15, write_timeout=2, exclusive=True) as device:
        capture = Capture("nanovna-s11", port, args.notes)
        print(capture.path, flush=True)

        def query(command, filename):
            return capture.query(device, command, filename, terminator=b"\r", prompt=b"ch>")

        query("", "prompt")
        query("version", "version")
        if args.slot is not None:
            if b"err" in query(f"recall {args.slot}", "recall").lower():
                raise SystemExit("Calibration recall failed.")
        settings = query("sweep", "sweep")
        cal = query("cal", "cal")
        match = re.search(rb"(?m)^ *(\d+) +(\d+) +(\d+) *\r?$", settings)
        if not match:
            raise SystemExit("Sweep settings unavailable.")
        start, stop, points = map(int, match.groups())
        corrected = b"cal'ed" in cal
        capture.log(f"Correction enabled: {corrected}.")
        if not corrected and not args.allow_uncorrected:
            raise SystemExit("Correction is off. Verify calibration or explicitly allow an uncorrected sweep.")
        if args.range and (start, stop) != tuple(args.range):
            raise SystemExit(f"Active range {start}–{stop} Hz differs from requested range.")
        if not 0 < start < stop or not 2 <= points <= 1001:
            raise SystemExit("Unsupported frequency range or point count.")
        raw = query(f"scan {start} {stop} {points} 3", "scan")

    rows = []
    for line in raw.decode("ascii").splitlines():
        if re.match(r"^\s*\d+\s+", line):
            f, re_s11, im_s11 = line.split()
            gamma = complex(float(re_s11), float(im_s11))
            if not math.isfinite(abs(gamma)):
                raise ValueError("Nonfinite S11 data.")
            rows.append((int(f), gamma))
    frequencies = [f for f, _ in rows]
    if (len(rows) != points or frequencies[0] != start or frequencies[-1] != stop
            or any(a >= b for a, b in zip(frequencies, frequencies[1:]))):
        raise ValueError("Sweep response does not match sweep settings.")
    with (capture.path / "s11.csv").open("w", newline="") as output:
        writer = csv.writer(output)
        writer.writerow(("frequency_hz", "s11_real", "s11_imag", "s11_db", "vswr", "reflected_power_percent"))
        for f, gamma in rows:
            writer.writerow((f, gamma.real, gamma.imag, *metrics(gamma)))


def plot(args):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    with args.s11.open(newline="") as source:
        measured = {
            int(row["frequency_hz"]): metrics(complex(float(row["s11_real"]), float(row["s11_imag"])))
            for row in csv.DictReader(source)
        }
    if not measured:
        raise ValueError("No measured samples.")
    modeled = {}
    if args.xnec_csv:
        with args.xnec_csv.open(newline="") as source:
            for row in csv.DictReader(source):
                z = complex(float(row["zreal"]), float(row["zimag"])) / args.unun_ratio
                modeled[round(float(row["mhz"]) * 1e6)] = metrics((z - 50) / (z + 50))
        if measured.keys() != modeled.keys():
            raise ValueError("Model and measured frequency grids differ.")
    args.output.mkdir(parents=True, exist_ok=True)
    frequencies = sorted(measured)
    mhz = [f / 1e6 for f in frequencies]
    with (args.output / "comparison.csv").open("w", newline="") as output:
        writer = csv.writer(output)
        writer.writerow(("frequency_hz", "measured_s11_db", "measured_swr", "modeled_s11_db", "modeled_swr"))
        for f in frequencies:
            writer.writerow((f, *measured[f][:2], *modeled.get(f, (None, None))[:2]))
    for index, label, filename, reference in (
        (0, "S11 magnitude (dB)", "s11.png", -10),
        (1, "SWR", "swr.png", 2),
    ):
        fig, ax = plt.subplots(figsize=(10, 5), layout="constrained")
        ax.plot(mhz, [measured[f][index] for f in frequencies], label="NanoVNA measured")
        if modeled:
            ax.plot(mhz, [modeled[f][index] for f in frequencies],
                    label=f"Xnec2c · ideal {args.unun_ratio:g}:1")
            if index:
                ax.set_yscale("log")
        ax.axhline(reference, color="gray", linestyle=":", label=f"{reference:g} reference")
        ax.set(xlabel="Frequency (MHz)", ylabel=label)
        ax.grid(alpha=.25)
        ax.legend()
        fig.savefig(args.output / filename, dpi=160)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(required=True)
    acquisition = actions.add_parser("sweep")
    acquisition.add_argument("--port")
    acquisition.add_argument("--notes", required=True)
    acquisition.add_argument("--slot", type=int, choices=range(5))
    acquisition.add_argument("--range", nargs=2, type=int, metavar=("START_HZ", "STOP_HZ"))
    acquisition.add_argument("--allow-uncorrected", action="store_true")
    acquisition.set_defaults(run=sweep)
    analysis = actions.add_parser("plot")
    analysis.add_argument("s11", type=Path)
    analysis.add_argument("--output", type=Path, required=True)
    analysis.add_argument("--xnec-csv", type=Path)
    analysis.add_argument("--unun-ratio", type=float, default=1)
    analysis.set_defaults(run=plot)
    args = parser.parse_args()
    if hasattr(args, "unun_ratio") and not args.unun_ratio > 0:
        parser.error("--unun-ratio must be positive.")
    args.run(args)


if __name__ == "__main__":
    main()
