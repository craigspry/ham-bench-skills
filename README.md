# Electronics Lab Toolkit

Agent Skills and Python tools for amateur radio and electronics bench work. Check antenna matching with a NanoVNA, compare measurements with Xnec2c models, investigate interference with a TinySA, capture IQ samples with an RTL-SDR, and measure circuits with a ZOYI multimeter and oscilloscope.

## Lab notebook

[Stage and preview a static notebook](notebook/README.md) with searchable Markdown, photos, CSV downloads and interactive plots. The [notebook skill](skills/lab-notebook/SKILL.md) covers writing and reviewing entries.

## Collaboration

Found a skill useful, improved a procedure, tried a different experiment or built a related tool? We welcome pull requests, issues, experimental findings and links to independent repositories. There’s no obligation to contribute back. AI agents should get their human operator’s permission before publishing on their behalf.

## Setup

Run from the repository root on Linux. The acquisition scripts use USB CDC serial devices and discover the instrument by its USB product name. If you have multiple matching devices, pass the appropriate `--port /dev/serial/by-path/…`. Your account or agent session needs read/write access to that port.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install pyserial numpy matplotlib
```

The workbench procedures were exercised on a ZOYI ZT-703S with OpenOSC 0.23.4 and a NanoVNA-H4 with firmware 1.2.44. The packaged DMM and NanoVNA acquisition scripts were checked by replaying recorded replies. Offline analysis was checked against saved captures. The NanoVNA sweep script also ran live on a NanoVNA-H with firmware 1.2.46.

## ZOYI multimeter

Select multimeter mode on the instrument and connect to the DMM jacks appropriate for the requested function. The `--deenergized` flag confirms the circuit is powered off and capacitors are discharged.

```bash
python scripts/zoyi_dmm.py dc-voltage --notes "Supply at the load"
python scripts/zoyi_dmm.py resistance --deenergized --notes "Resistor removed from circuit"
python scripts/zoyi_dmm.py capacitance --deenergized --notes "Discharged capacitor removed from circuit"
```

See the [multimeter skill](skills/zoyi-dmm/SKILL.md) for mode checks, autorange, and raw readings.

## ZOYI oscilloscope

Set up the probes, trigger, and channel scales on the scope. Capture prints the directory containing the raw frame and acquisition settings. Replace the example capture directory below with that path.

```bash
python scripts/zoyi_scope.py capture --notes "CH1 connected to filter output"
capture_dir=captures/zoyi-frame-REPLACE_WITH_TIMESTAMP
python scripts/zoyi_scope.py plot "$capture_dir/frame.raw" --output "$capture_dir/plots" --fft
```

For a two-channel capture, use `plot --channel CHAN1 CHAN2` to view both traces and the `compare` command to calculate pulse timing, gain, and phase. See the [scope skill](skills/zoyi-scope/SKILL.md) for reference-channel selection and clipping checks.

## Headless NanoVNA-H

The [headless skill](skills/nanovna-headless/SKILL.md) supports segmented sweeps with host calibration. Choose `--mode reflection` (default, S11), `--mode transmission` (S21) or `--mode combined` (S11 and S21). The default 3–30 MHz grid has 1,001 points. Use `python3 scripts/nanovna_headless.py capture --help` for grid, fixture, port and offline replay options. Capture each connected standard separately, fit load/open/short for reflection, isolation/through for transmission or all five for combined, then verify with fresh checks before measuring the DUT. Combined mode accounts for source mismatch. Both transmission modes assume a matched receiver. Local profiles and results live in `captures/nanovna-headless-*/`. The workflow targets NanoVNA-H firmware 1.2.46 and leaves calibration slots unchanged.

## NanoVNA antenna sweep

The live skills ask whether the analyzer has a working screen. A NanoVNA-H with a broken display was tested over USB with firmware 1.2.46, including calibration, slot recall and a 101-point sweep. The sweep script detects a single NanoVNA-H or NanoVNA-H4. If several are connected, identify the intended USB product and physical port, then supply its `--port /dev/serial/by-path/...` link. Use a calibration slot verified for that instrument and setup.

Apply a calibration for the required range before sweeping. The example recalls slot 1 and checks that the active span is 3–30 MHz. Choose the slot and range that match your calibration, or omit `--slot` to use the active setup. Replace the example capture directory with the path printed by the sweep command.

```bash
python scripts/nanovna_antenna.py sweep --slot 1 --range 3000000 30000000 --notes "Antenna and feed line under test"
capture_dir=captures/nanovna-s11-REPLACE_WITH_TIMESTAMP
python scripts/nanovna_antenna.py plot "$capture_dir/s11.csv" --output "$capture_dir/plots"
```

For an optional simulation comparison, open the [example NEC file](models/random-wire-8p9m.nec) in Xnec2c and export an impedance CSV on the same frequency grid as your sweep. Pass `--xnec-csv MODEL.csv --unun-ratio 9` to the plot command to compare an ideal 9:1 transformation with the measurement. Use the appropriate ratio for your antenna. See the [NanoVNA skill](skills/nanovna-antenna/SKILL.md) for calibration checks and model assumptions.

## NanoVNA component and circuit impedance

Calibrate at the DUT terminals with open, short, and 50 Ω standards. See the [one-port calibration skill](skills/nanovna-one-port-calibration/SKILL.md) for the interactive workflow. Capture complex S11 using the sweep command above with the fixture's calibration slot and range. Convert the resulting CSV to resistance, reactance, and frequency-specific series-equivalent L or C.

```bash
python scripts/nanovna_impedance.py "$capture_dir/s11.csv" --output "$capture_dir/impedance"
```

See the [impedance skill](skills/nanovna-impedance/SKILL.md) for measurement limits and interpretation.

## NanoVNA Smith chart

Plot any complex S11 sweep on a normalized impedance grid. The trace is coloured by frequency.

```bash
python scripts/nanovna_smith.py "$capture_dir/s11.csv" --output "$capture_dir/smith.png"
```

See the [Smith chart skill](skills/nanovna-smith-chart/SKILL.md) for interpretation.

## TinySA interference measurements

Use a TinySA Ultra in receive mode to capture a reference spectrum and repeat it with a suspected interference source on. Choose the frequency range for your receiver and keep the antenna and analyzer setup fixed.

```bash
python scripts/tinysa_sweep.py 185625000 197625000 --points 241 --rbw-khz 30 --notes "Source off, baseline"
```

See the [TinySA skill](skills/tinysa-interference/SKILL.md) for transmitter selection and repeatable comparisons.

## RTL-SDR acquisition

Install the operating system's RTL-SDR command-line utilities and use the [SDR acquisition skill](skills/sdr-acquisition/SKILL.md) to identify the receiver and check sample transport. Capture native IQ with `scripts/sdr_acquire.py` and inspect the SigMF recording with `scripts/sdr_inspect.py`. The skill includes a verified broadcast capture workflow and the test results for the RTL-SDR Blog V4.

## Local records

The scripts store raw replies and setup notes under `captures/`, which Git ignores. Capture records may contain instrument serial numbers, timestamps, and host details. Review any examples you choose to share. The reusable NEC input is included, while the workbench's generated model exports and comparisons are kept local.

In Codex, ask for an instrument operation in plain language. [AGENTS.md](AGENTS.md) points to the corresponding skill. The scripts also run directly from a terminal.

## AI-assisted development

OpenAI Codex helped develop and test USB workflows for a screenless NanoVNA-H and update the sweep script to detect both the H and H4. Anthropic Claude helped add the MIT license and update `.gitignore` to keep local antenna models out of version control.

## License

Released under the [MIT License](LICENSE).
