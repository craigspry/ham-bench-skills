"""Convert a NanoVNA complex S11 CSV to one-port impedance and plot R and X."""
import argparse
import csv
import math
from pathlib import Path


def impedance_rows(source, reference_ohm):
    previous_frequency = 0
    for row in csv.DictReader(source):
        frequency = int(row["frequency_hz"])
        gamma = complex(float(row["s11_real"]), float(row["s11_imag"]))
        if frequency <= previous_frequency or not math.isfinite(abs(gamma)):
            raise ValueError("Expected finite S11 samples on an increasing positive frequency grid.")
        previous_frequency = frequency
        if gamma == 1:
            yield frequency, None, None, None, None, "singular_open"
            continue
        z = reference_ohm * (1 + gamma) / (1 - gamma)
        omega = 2 * math.pi * frequency
        capacitance = -1 / (omega * z.imag) if z.imag < 0 else None
        inductance = z.imag / omega if z.imag > 0 else None
        status = "negative_resistance" if z.real < 0 else "ok"
        yield frequency, z.real, z.imag, capacitance, inductance, status


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("s11", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--reference-ohm", type=float, default=50)
    args = parser.parse_args()
    if not math.isfinite(args.reference_ohm) or args.reference_ohm <= 0:
        parser.error("--reference-ohm must be finite and positive.")
    with args.s11.open(newline="") as source:
        rows = list(impedance_rows(source, args.reference_ohm))
    if not rows:
        parser.error("No S11 samples found.")

    args.output.mkdir(parents=True, exist_ok=True)
    with (args.output / "impedance.csv").open("w", newline="") as dest:
        writer = csv.writer(dest)
        writer.writerow(("frequency_hz", "resistance_ohm", "reactance_ohm",
                         "series_capacitance_f", "series_inductance_h", "status"))
        writer.writerows(rows)
    (args.output / "impedance-notes.txt").write_text(
        f"Source: {args.s11}\nReference impedance: {args.reference_ohm:g} ohm\n"
        "Z = Z0 * (1 + S11)/(1 - S11). X = imaginary part of Z.\n"
        "Series-equivalent C = -1/(2*pi*f*X) for X < 0.\n"
        "Series-equivalent L = X/(2*pi*f) for X > 0.\n"
        "Blank values indicate an undefined or inapplicable equivalent. "
        "Values near an open or a reactance zero can be poorly conditioned.\n"
    )

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    frequency = [row[0] / 1e6 for row in rows]
    fig, ax = plt.subplots(figsize=(10, 5), layout="constrained")
    for index, label in ((1, "Resistance R"), (2, "Reactance X")):
        values = [row[index] if row[index] is not None else math.nan for row in rows]
        ax.plot(frequency, values, label=label)
    ax.axhline(0, color="gray", linestyle=":", linewidth=1)
    ax.set(title="One-port impedance from S11", xlabel="Frequency (MHz)", ylabel="Impedance (Ω)")
    ax.grid(alpha=.25)
    ax.legend()
    fig.savefig(args.output / "impedance.png", dpi=160)
    print(f"Converted {len(rows)} samples to {args.output / 'impedance.csv'}")
    flagged = sum(row[-1] != "ok" for row in rows)
    if flagged:
        print(f"Review {flagged} flagged samples before interpreting the results.")


if __name__ == "__main__":
    main()
