---
name: nanovna-smith-chart
description: Assess impedance matching and identify inductive or capacitive reactance across frequency for antennas, fixtures and passive circuits. Plot or interpret a Smith chart from a calibrated NanoVNA complex S11 sweep.
---

# NanoVNA Smith chart

For headless NanoVNA-H acquisition, default to [segmented sweeps and host calibration](../nanovna-headless/SKILL.md) unless onboard correction is requested. Use the corrected result for analysis.

1. Reuse the requested sweep's complex `s11.csv` when available. For a new measurement, use the [antenna sweep skill](../nanovna-antenna/SKILL.md) or [impedance skill](../nanovna-impedance/SKILL.md) and verify correction at the intended reference plane. Magnitude-only S11 or SWR cannot recover the Smith chart trace.
2. From the repo root, run `python3 -B scripts/nanovna_smith.py CAPTURE/s11.csv --output CAPTURE/smith.png`. The [plotter](../../scripts/nanovna_smith.py) displays complex reflection coefficient on a normalized impedance grid, colours points by frequency, and labels the sweep endpoints. It retains samples outside the unit circle and flags them for review. Select an output within the local capture directory by default.
3. On an impedance Smith chart, the centre is a match to the reference impedance, the right edge is an open, and the left edge is a short. Above the real axis is inductive reactance and below it is capacitive. The grid is normalized to the sweep's reference impedance, normally 50 Ω. For numeric markers use `Z = Z0 * (1 + S11)/(1 - S11)` or the impedance converter.
4. Distinguish a real-axis crossing from a good match. A crossing indicates near-zero reactance at that point, while match also depends on resistance. Use actual frequencies from the samples and label any interpolation. Note where the reference plane is, especially if the trace includes a feed line or matching network.
