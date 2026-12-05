"""Overlay two TinySA sweeps and calculate the per-bin level difference."""
import argparse
import csv
import math
from pathlib import Path
from statistics import median


def read_sweep(path):
    with path.open(newline="") as source:
        rows = [(int(row["frequency_hz"]), float(row["level_dbm"]))
                for row in csv.DictReader(source)]
    if (not rows or any(not math.isfinite(level) for _, level in rows)
            or any(a[0] >= b[0] for a, b in zip(rows, rows[1:]))):
        raise ValueError(f"Expected finite levels on an increasing grid in {path}")
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("source_on", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--channel-hz", type=int, nargs=2, metavar=("LOW", "HIGH"))
    args = parser.parse_args()
    off, on = map(read_sweep, (args.baseline, args.source_on))
    if [f for f, _ in off] != [f for f, _ in on]:
        parser.error("Both sweeps must use the same frequency grid.")
    rows = [(f, before, after, after - before)
            for (f, before), (_, after) in zip(off, on)]
    low, high = args.channel_hz or (rows[0][0], rows[-1][0])
    channel = [r for r in rows if low <= r[0] <= high]
    if not channel:
        parser.error("No measured frequencies fall inside the specified channel.")

    args.output.mkdir(parents=True, exist_ok=True)
    with (args.output / "difference.csv").open("w", newline="") as dest:
        writer = csv.writer(dest)
        writer.writerow(("frequency_hz", "baseline_dbm", "source_on_dbm", "on_minus_baseline_db"))
        writer.writerows(rows)
    (args.output / "comparison-notes.txt").write_text(
        f"Baseline: {args.baseline}\nSource on: {args.source_on}\n"
        f"Analysis band: {low}–{high} Hz\n"
        "Change is the difference of reported dBm levels at each matching sample.\n"
    )

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, (spectrum, difference) = plt.subplots(
        2, 1, sharex=True, figsize=(10, 7), layout="constrained")
    frequency, baseline, source_on, delta = zip(*rows)
    mhz = [f / 1e6 for f in frequency]
    spectrum.plot(mhz, baseline, label="Off baseline", linewidth=1)
    spectrum.plot(mhz, source_on, label="Source on", linewidth=1)
    spectrum.set(ylabel="Reported level (dBm)", title="TinySA Ultra · interference test")
    spectrum.legend(frameon=False)
    difference.plot(mhz, delta, color="#126b77", linewidth=1)
    difference.axhline(0, color="#666666", linestyle=":", linewidth=1)
    difference.set(xlabel="Frequency (MHz)", ylabel="On minus baseline (dB)")
    for ax in (spectrum, difference):
        if args.channel_hz:
            ax.axvspan(low / 1e6, high / 1e6, color="#dae8ed", zorder=0)
        ax.grid(alpha=.22)
    fig.savefig(args.output / "comparison.png", dpi=160)
    print(f"{len(channel)} points in band, baseline median {median(r[1] for r in channel):.3f} dBm, "
          f"on median {median(r[2] for r in channel):.3f} dBm, "
          f"median paired change {median(r[3] for r in channel):+.3f} dB")
    for label, row in (("largest rise", max(channel, key=lambda r: r[3])),
                       ("largest fall", min(channel, key=lambda r: r[3]))):
        print(f"{label}: {row[0]/1e6:.3f} MHz, {row[1]:.3f} → {row[2]:.3f} dBm, {row[3]:+.3f} dB")


if __name__ == "__main__":
    main()
