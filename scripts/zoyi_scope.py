"""Capture an OpenOSC frame or plot and analyze an existing frame."""
import argparse
import csv
from pathlib import Path

from lab_serial import Capture, instrument_port


def capture_frame(args):
    import serial

    port = instrument_port("ZT703S Instruments", args.port)
    with serial.Serial(port, 115200, timeout=10, write_timeout=2, exclusive=True) as device:
        capture = Capture("zoyi-frame", port, args.notes)
        print(capture.path, flush=True)
        if not capture.query(device, "*IDN?", "identity").startswith(b"OpenOSC,DS1052,"):
            raise SystemExit("Expected the OpenOSC scope profile.")
        for command, name in [("TIM:SCAL?", "timebase"), ("TRIG:STAT?", "trigger")]:
            capture.query(device, command, name)
        for channel in (1, 2):
            for command in ("COUP", "PROB", "SCAL"):
                capture.query(device, f"CHAN{channel}:{command}?", f"ch{channel}-{command.lower()}")
        capture.send(device, "WAV:FRAM?")
        with (capture.path / "frame.raw").open("wb") as output:
            prefix = device.read(2)
            output.write(prefix)
            if len(prefix) != 2 or not prefix.startswith(b"#") or prefix[1:] not in b"123456789":
                raise RuntimeError(f"Invalid waveform block: {prefix!r}")
            width = int(prefix[1:])
            length = device.read(width)
            output.write(length)
            if len(length) != width or not length.isdigit() or not 0 < int(length) < 2_000_000:
                raise RuntimeError(f"Invalid waveform block length: {length!r}")
            data = device.read(int(length))
            trailer = device.read(1)
            output.write(data + trailer)
            if len(data) != int(length) or trailer != b"\n":
                raise RuntimeError("Incomplete waveform block.")


def decode(frame):
    import numpy as np

    raw = frame.read_bytes()
    if len(raw) < 4 or raw[:1] != b"#" or raw[1:2] not in b"123456789":
        raise ValueError("Missing waveform block header.")
    offset = 2 + int(raw[1:2])
    payload = raw[offset:-1]
    if len(payload) != int(raw[2:offset]) or raw[-1:] != b"\n":
        raise ValueError("Invalid waveform block length or trailer.")
    head, _, remainder = payload.partition(b"\n")
    _, channels = map(int, head.split(b","))
    records = remainder.split(b"\n", channels)
    if len(records) != channels + 1:
        raise ValueError("Missing waveform preamble.")
    samples = records.pop()
    channels = {}
    offset = 0
    for line in records:
        name, fmt, kind, count, _, dt, t0, xr, dv, yo, yr = line.decode().split(",")
        n = int(count)
        codes = np.frombuffer(samples[offset:offset + n], dtype=np.uint8)
        if (fmt, kind) != ("0", "0") or n < 2 or len(codes) != n or float(dt) <= 0:
            raise ValueError(f"Invalid or unsupported preamble for {name}.")
        offset += n
        t = (np.arange(n) - float(xr)) * float(dt) + float(t0)
        v = (codes.astype(float) - float(yr) - float(yo)) * float(dv)
        if codes.min() == 0 or codes.max() == 255:
            print(f"{name}: waveform reaches a digitizer limit. Check for clipping.")
        channels[name] = (t, v, float(dt), codes.min() == 0 or codes.max() == 255)
    if offset != len(samples):
        raise ValueError("Unexpected bytes after the channel data.")
    return channels


def plot(args):
    import numpy as np
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    channels = decode(args.frame)
    if any(name not in channels for name in args.channel):
        raise SystemExit(f"Requested channel unavailable. Captured: {', '.join(channels)}")
    args.output.mkdir(parents=True, exist_ok=True)
    fig, axes = plt.subplots(len(args.channel), 1, sharex=True, squeeze=False,
                             figsize=(10, 3.4 * len(args.channel)), layout="constrained")
    for ax, name in zip(axes[:, 0], args.channel):
        t, v, dt, _ = channels[name]
        ax.plot(t * 1e3, v, label=name)
        ax.axvline(0, color="gray", linestyle=":")
        ax.set_ylabel("Voltage (V)")
        ax.grid(alpha=.25)
        ax.legend()
        print(f"{name}: {np.ptp(v):.4g} V pp, {np.sqrt(np.mean(v*v)):.4g} V RMS")
        with (args.output / f"{name.lower()}.csv").open("w", newline="") as dest:
            writer = csv.writer(dest)
            writer.writerow(("time_s", "voltage_v"))
            writer.writerows(zip(t, v))
        if args.fft:
            fft_plot(plt, np, v, dt, name, args.output)
    axes[-1, 0].set_xlabel("Time relative to trigger (ms)")
    fig.savefig(args.output / "waveform.png", dpi=160)


def fft_plot(plt, np, v, dt, name, output):
    window = np.hanning(len(v))
    spectrum = np.fft.rfft((v - v.mean()) * window)
    f = np.fft.rfftfreq(len(v), dt)
    rms = np.abs(spectrum) * np.sqrt(2) / window.sum()
    rms[0] /= np.sqrt(2)
    if len(v) % 2 == 0:
        rms[-1] /= np.sqrt(2)
    with np.errstate(divide="ignore"):
        dbv = 20 * np.log10(rms)
    np.savetxt(output / f"{name.lower()}-fft.csv", np.column_stack((f, rms, dbv)),
               delimiter=",", header="frequency_hz,amplitude_v_rms,amplitude_dbv", comments="")
    fig, axes = plt.subplots(2, 1, figsize=(10, 7), layout="constrained")
    for ax, limit in zip(axes, (min(f[-1], 100_000), f[-1])):
        ax.plot(f[1:] / 1e3, dbv[1:], linewidth=.9)
        ax.set(xlim=(0, limit / 1e3), xlabel="Frequency (kHz)", ylabel="Amplitude (dBV per bin)")
        ax.grid(alpha=.25)
    axes[0].set_title(f"{name} spectrum · Hann window · {f[1]:.4g} Hz bin spacing")
    fig.savefig(output / f"{name.lower()}-fft.png", dpi=160)


def compare(args):
    import numpy as np

    channels = decode(args.frame)
    if args.reference == args.response or any(ch not in channels for ch in (args.reference, args.response)):
        raise SystemExit("Select two distinct channels present in the frame.")
    t, source, _, source_clipped = channels[args.reference]
    response_t, response, _, response_clipped = channels[args.response]
    if not np.array_equal(t, response_t) or source_clipped or response_clipped:
        raise ValueError("A comparison requires matching time grids and unclipped samples.")
    low, high = np.quantile(source, [.1, .95])
    mid = (low + high) / 2
    above = source >= mid

    def crossings(mask):
        i = np.flatnonzero(mask)
        return t[i] + (mid - source[i]) * (t[i+1] - t[i]) / (source[i+1] - source[i])

    up = crossings(~above[:-1] & above[1:])
    down = crossings(above[:-1] & ~above[1:])
    if len(up) < 3:
        raise ValueError("Too few reference pulses to estimate the period.")
    period = np.median(np.diff(up))
    widths = [fall[0] - start for start, stop in zip(up, up[1:])
              if len(fall := down[(down > start) & (down < stop)]) == 1]
    if not widths:
        raise ValueError("No pulse widths were resolved at the midpoint.")
    use = (t >= up[0]) & (t < up[-1])
    frequencies = np.arange(1, 9) / period
    frequencies = frequencies[frequencies < .5 / (t[1] - t[0])]
    if not len(frequencies):
        raise ValueError("No harmonics below Nyquist.")
    phase = 2 * np.pi * t[use, None] * frequencies
    design = np.column_stack((np.ones(use.sum()), np.cos(phase), np.sin(phase)))

    def fit(v):
        coefs = np.linalg.lstsq(design, v[use], rcond=None)[0]
        n = len(frequencies)
        return coefs[1:n+1] - 1j * coefs[n+1:]

    a, b = fit(source), fit(response)
    args.output.mkdir(parents=True, exist_ok=True)
    with (args.output / "channel-comparison.csv").open("w", newline="") as dest:
        writer = csv.writer(dest)
        writer.writerow(("frequency_hz", "reference_v_peak", "response_v_peak",
                         "response_over_reference_db", "response_phase_deg"))
        for f, ref, result in zip(frequencies, a, b):
            gain = phase_deg = None
            if abs(ref) >= args.min_reference_v:
                ratio = result / ref
                gain = 20 * np.log10(abs(ratio)) if ratio else -np.inf
                phase_deg = np.angle(ratio, deg=True) if ratio else None
            writer.writerow((f, abs(ref), abs(result), gain, phase_deg))
    print(f"{1/period:.6g} Hz, mean high pulse {np.mean(widths)*1e6:.4g} us, "
          f"duty {100*np.mean(widths)/period:.4g}%")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(required=True)
    capture = actions.add_parser("capture")
    capture.add_argument("--port")
    capture.add_argument("--notes", required=True)
    capture.set_defaults(run=capture_frame)
    analysis = actions.add_parser("plot")
    analysis.add_argument("frame", type=Path)
    analysis.add_argument("--output", type=Path, required=True)
    analysis.add_argument("--channel", nargs="+", choices=("CHAN1", "CHAN2"), default=["CHAN1"])
    analysis.add_argument("--fft", action="store_true")
    analysis.set_defaults(run=plot)
    comparison = actions.add_parser("compare")
    comparison.add_argument("frame", type=Path)
    comparison.add_argument("--output", type=Path, required=True)
    comparison.add_argument("--reference", choices=("CHAN1", "CHAN2"), default="CHAN2")
    comparison.add_argument("--response", choices=("CHAN1", "CHAN2"), default="CHAN1")
    comparison.add_argument("--min-reference-v", type=float, required=True,
                            help="Minimum resolved reference amplitude in peak volts")
    comparison.set_defaults(run=compare)
    args = parser.parse_args()
    if hasattr(args, "min_reference_v") and not args.min_reference_v > 0:
        parser.error("--min-reference-v must be positive.")
    args.run(args)


if __name__ == "__main__":
    main()
