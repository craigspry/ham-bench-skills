"""Check unsigned RTL-SDR IQ and export an averaged FFT without modifying the raw file."""
import argparse
import json
from pathlib import Path

import numpy as np


def carrier_checks(samples, rate, center, references, search):
    """Use one-second spectra for off-centre reference and image checks."""
    if len(samples) < rate:
        raise ValueError("Carrier checks need at least one nominal second of IQ.")
    offsets = np.fft.fftshift(np.fft.fftfreq(rate, 1 / rate))
    window = np.hanning(rate)
    count = min(8, len(samples) // rate)
    checks = {}
    for reference in references:
        offset = reference - center
        if not search < abs(offset) < rate / 2 - search:
            raise ValueError(f"Reference {reference} Hz or its search window is too close to DC or Nyquist.")
        carrier = np.flatnonzero(abs(offsets - offset) <= search)
        mirror = np.flatnonzero(abs(offsets + offset) <= search)
        if not len(carrier) or not len(mirror):
            raise ValueError("Carrier search windows contain no FFT bins.")
        checks[reference] = (carrier, mirror, [])
    for start in np.linspace(0, len(samples) - rate, count, dtype=int):
        part = (samples[start:start + rate].astype(float) - 127.5) / 128
        z = part[:, 0] + 1j * part[:, 1]
        amplitude = np.abs(np.fft.fftshift(np.fft.fft(z * window))) / window.sum()
        db = 20 * np.log10(np.maximum(amplitude, np.finfo(float).tiny))
        for carrier, mirror, results in checks.values():
            index = carrier[np.argmax(db[carrier])]
            image = mirror[np.argmax(db[mirror])]
            results.append({"peak_bin_hz": float(center + offsets[index]),
                            "peak_dbfs": float(db[index]),
                            "strongest_mirror_window_bin_hz": float(center + offsets[image]),
                            "mirror_window_below_peak_db": float(db[index] - db[image])})
    return {reference: result for reference, (_, _, result) in checks.items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("recording", type=Path, help="Single-capture cu8 .sigmf-meta")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--fft-size", type=int, default=16384)
    parser.add_argument("--max-frames", type=int, default=256)
    parser.add_argument("--carrier-hz", action="append", type=int, default=[],
                        help="Known unmodulated carrier frequency, repeat for multiple carriers")
    parser.add_argument("--search-hz", type=float, default=100,
                        help="Half-width for the carrier and mirror searches")
    args = parser.parse_args()
    if args.fft_size < 16 or args.max_frames < 1:
        parser.error("FFT size must be at least 16 and max frames must be positive.")
    if not 0 < args.search_hz < float("inf"):
        parser.error("Carrier search width must be positive and finite.")

    meta = json.loads(args.recording.read_text())
    g = meta["global"]
    captures = meta["captures"]
    if (g["core:datatype"] != "cu8" or g.get("core:num_channels", 1) != 1
            or g.get("core:offset", 0) != 0 or len(captures) != 1
            or captures[0]["core:sample_start"] != 0 or captures[0].get("core:header_bytes", 0)
            or "core:dataset" in g or g.get("core:trailing_bytes", 0)):
        parser.error("Expected a contiguous single-capture cu8 recording.")
    rate = int(g["core:sample_rate"])
    center = int(captures[0]["core:frequency"])
    if rate <= 0 or center < 0:
        parser.error("Invalid sample rate or centre frequency.")
    data = args.recording.with_suffix(".sigmf-data")
    size = data.stat().st_size
    nfft = args.fft_size
    if size % 2 or size < 2 * nfft:
        parser.error("IQ must have an even byte count and at least one FFT frame.")
    samples = np.memmap(data, dtype=np.uint8, mode="r").reshape(-1, 2)

    count = len(samples)
    bins = np.zeros((2, 256), dtype=np.int64)
    sum_iq = 0.0
    for start in range(0, count, 262144):
        part = samples[start:start + 262144]
        for channel in (0, 1):
            bins[channel] += np.bincount(part[:, channel], minlength=256)
        sum_iq += np.dot(part[:, 0].astype(float) - 127.5, part[:, 1].astype(float) - 127.5)
    levels = (np.arange(256) - 127.5) / 128
    mean = (bins @ levels) / count
    variance = (bins @ (levels**2)) / count - mean**2
    std = np.sqrt(np.maximum(variance, 0))
    corr = (sum_iq / (128**2 * count) - mean.prod()) / std.prod() if std.prod() else None
    iq_ratio = float(20 * np.log10(std[0]/std[1])) if min(std) > 0 else None
    rail = bins[:, [0, 255]].sum(axis=1)

    frames = min(args.max_frames, count // nfft)
    window = np.hanning(nfft)
    power = np.zeros(nfft)
    for first in np.linspace(0, count - nfft, frames, dtype=int):
        part = (samples[first:first+nfft].astype(float) - 127.5) / 128
        z = part[:, 0] + 1j * part[:, 1]
        power += abs(np.fft.fft(z * window))**2
    power = np.fft.fftshift(power / (frames * rate * (window @ window)))
    frequency = center + np.fft.fftshift(np.fft.fftfreq(nfft, 1/rate))
    db = 10*np.log10(np.maximum(power, np.finfo(float).tiny))

    args.output.mkdir(parents=True, exist_ok=True)
    np.savetxt(args.output / "fft.csv", np.column_stack((frequency, db)), delimiter=",",
               header="frequency_hz,psd_dbfs_per_hz", comments="")
    stats = {"complex_samples": count, "component_means": mean.tolist(),
             "component_std": std.tolist(), "component_rail_counts": rail.tolist(),
             "component_rail_fractions": (rail / count).tolist(),
             "i_to_q_std_ratio_db": iq_ratio, "i_q_correlation": corr,
             "fft_frames": frames, "bin_spacing_hz": rate / nfft,
             "sample_continuity_verified": False}
    if args.carrier_hz:
        stats["carrier_checks"] = carrier_checks(samples, rate, center, args.carrier_hz, args.search_hz)
    (args.output / "iq-stats.json").write_text(json.dumps(stats, indent=2) + "\n")

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(10, 4.8), layout="constrained")
    ax.plot(frequency / 1e6, db, linewidth=.85, color="#126b77")
    ax.axvline(center / 1e6, color="#747474", linestyle=":", label="Tuned centre")
    for carrier in args.carrier_hz:
        ax.axvline(carrier / 1e6, color="#ab552b", linestyle="--", linewidth=.9,
                   label=f"Reference {carrier/1e6:g} MHz")
    ax.set(title="RTL-SDR · averaged Hann-window FFT",
           xlabel="Nominal frequency (MHz)", ylabel="Relative PSD (dBFS/Hz)")
    ax.grid(alpha=.25)
    ax.legend(frameon=False)
    fig.savefig(args.output / "fft.png", dpi=160)
    print(json.dumps(stats, indent=2))


if __name__ == "__main__":
    main()
