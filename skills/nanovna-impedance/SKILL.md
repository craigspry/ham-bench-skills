---
name: nanovna-impedance
description: Measure one-port impedance versus frequency of a passive component or de-energized circuit with a NanoVNA-H or NanoVNA-H4, and calculate reactance and series-equivalent inductance or capacitance.
---

# NanoVNA impedance measurement

For headless NanoVNA-H acquisition, default to [segmented sweeps and host calibration](../nanovna-headless/SKILL.md) unless onboard correction is requested. Use the corrected result for analysis.

Before live work, ask once per instrument unless already known, “Is this NanoVNA screenless (including a broken display), or does it have a working screen?” Skip this for saved data. Either model can have either setup. Record the answer and model in the capture notes.

For a screenless unit, use USB replies for all checks and report settings and results in chat. Guide physical connections by port label. With a working screen, the operator can also check menus and readings. If multiple VNAs are connected, ask which to use and pass its verified by-path link with `--port` for sweeps.

1. Confirm which terminals define the measurement port. Use CH0 with the passive DUT isolated from power and stored charge discharged. If measuring a part in circuit, the result includes other paths between the terminals. Check that the analyzer's stimulus and fixture are appropriate for the DUT.
2. Verify an active one-port correction at the DUT terminals and on the intended frequency grid. Follow the [one-port calibration skill](../nanovna-one-port-calibration/SKILL.md) if the fixture, connection plane, or sweep changed. Long clip leads are most useful at lower frequencies and should stay in the same arrangement.
3. Capture complex S11 with [scripts/nanovna_antenna.py](../../scripts/nanovna_antenna.py). For example, use `sweep --slot 3 --range 100000 5000000 --notes "DUT type and terminal connections"` only if slot 3 is the verified calibration for the setup. Keep the raw scan and correction status.
4. Convert with `python3 -B scripts/nanovna_impedance.py CAPTURE/s11.csv --output CAPTURE/impedance`. This saves resistance, reactance, series-equivalent capacitance or inductance, and an R/X plot. Default reference impedance is 50 Ω. Report R and X at named frequencies alongside any equivalent L or C.
5. Interpret calculated L and C as frequency-specific series equivalents. The sign of X tells whether the port is net inductive or capacitive. A sign change can indicate a resonance, with fixture or circuit parasitics also possible. S11 close to an open makes converted Z sensitive to small errors. Very small reactance makes inferred C unstable. Check results against standards, repeat questionable measurements, and treat negative resistance on a passive DUT as a check of measurement quality.

The conversion is `Z = Z0*(1+S11)/(1-S11)`. The real part is R and the imaginary part is X. Use `L = X/(2*pi*f)` where X is positive and `C = -1/(2*pi*f*X)` where X is negative.
