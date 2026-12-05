"""Plot a frequency-coloured impedance Smith chart from complex NanoVNA S11."""
import argparse
import csv
import math
from pathlib import Path


def read_sweep(path):
    with path.open(newline="") as source:
        rows = [(int(row["frequency_hz"]),
                 complex(float(row["s11_real"]), float(row["s11_imag"])))
                for row in csv.DictReader(source)]
    if (not rows or rows[0][0] <= 0
            or any(not math.isfinite(abs(gamma)) for _, gamma in rows)
            or any(a[0] >= b[0] for a, b in zip(rows, rows[1:]))):
        raise ValueError(f"Expected finite complex S11 on an increasing positive frequency grid in {path}")
    return rows


def draw_grid(ax, np):
    color = "#c3cdd1"
    phase = np.linspace(0, 2 * np.pi, 721)
    circle = np.exp(1j * phase)
    ax.plot(circle.real, circle.imag, color="#6e7a80", linewidth=1)
    ax.plot([-1, 1], [0, 0], color=color, linewidth=.7)
    sweep = np.geomspace(.001, 1e4, 900)
    reactance = np.concatenate((-sweep[::-1], [0], sweep))
    resistance = np.concatenate(([0], sweep))
    for value in (.2, .5, 1, 2, 5):
        z = value + 1j * reactance
        gamma = (z - 1) / (z + 1)
        ax.plot(gamma.real, gamma.imag, color=color, linewidth=.7)
        intercept = (value - 1) / (value + 1)
        ax.annotate(f"{value:g}", (intercept, 0), xytext=(0, -5),
                    textcoords="offset points", fontsize=8, color="#58676c",
                    ha="center", va="top")
        for sign in (-1, 1):
            z = resistance + 1j * sign * value
            gamma = (z - 1) / (z + 1)
            ax.plot(gamma.real, gamma.imag, color=color, linewidth=.7)
            point = 1.05 * gamma[0]
            ax.text(point.real, point.imag, f"{sign * value:+g}", color="#58676c",
                    fontsize=8, ha="center", va="center")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("s11", type=Path)
    parser.add_argument("--output", type=Path, required=True, help="Output PNG, SVG, or PDF path")
    parser.add_argument("--title", default="NanoVNA · impedance Smith chart")
    args = parser.parse_args()
    rows = read_sweep(args.s11)

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np

    frequency, gamma = map(np.asarray, zip(*rows))
    magnitude = np.abs(gamma)
    outside = magnitude > 1
    fig, ax = plt.subplots(figsize=(8.6, 7.3), layout="constrained")
    draw_grid(ax, np)
    plot_limit = max(1.15, 1.05 * float(magnitude.max()))
    ax.set(xlim=(-plot_limit, plot_limit), ylim=(-plot_limit, plot_limit), aspect="equal")
    ax.set_axis_off()
    ax.plot(gamma.real, gamma.imag, color="#344e58", alpha=.65, linewidth=1)
    trace = ax.scatter(gamma.real, gamma.imag, c=frequency / 1e6, cmap="viridis", s=17, zorder=3)
    if len(rows) > 1:
        fig.colorbar(trace, ax=ax, label="Frequency (MHz)", shrink=.78, pad=.025)
    for index, marker in ((0, "o"), (-1, "s")) if len(rows) > 1 else ((0, "o"),):
        ax.scatter(gamma[index].real, gamma[index].imag, marker=marker,
                   facecolors="none", edgecolors="#1f282d", linewidths=1.2, s=83,
                   zorder=4, label=f"{'Start' if index == 0 else 'Stop'} · {frequency[index]/1e6:g} MHz")
    if outside.any():
        ax.scatter(gamma.real[outside], gamma.imag[outside], marker="x", color="#a54828",
                   s=32, zorder=5, label=f"|S11| > 1 · {outside.sum()} samples")
        print(f"{outside.sum()} samples lie outside the passive unit circle. Review calibration and setup.")
    ax.legend(loc="lower center", bbox_to_anchor=(.5, -.04), frameon=False, ncols=2)
    ax.set_title(args.title, loc="left", fontweight="bold", pad=23)
    ax.text(0, 1.012, "Normalized impedance grid · plot coordinates are Re(S11) and Im(S11)",
            transform=ax.transAxes, color="#58676c", fontsize=9)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(args.output, dpi=160)
    print(f"Plotted {len(rows)} samples to {args.output}")


if __name__ == "__main__":
    main()
