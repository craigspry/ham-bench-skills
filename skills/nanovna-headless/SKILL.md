---
name: nanovna-headless
description: Run headless NanoVNA-H segmented reflection (S11), transmission (S21) or combined sweeps with host calibration and offline replay. Use for screenless NanoVNA-H measurements by default. For explicit onboard calibration or slot recall follow nanovna-one-port-calibration or nanovna-antenna.
---

# Headless NanoVNA-H

Run from the lab root. Use [nanovna_headless.py](../../scripts/nanovna_headless.py). Only capture talks to USB, and capture with --replay works entirely offline. Report results in chat. Keep the hardware's working calibration and flash slots intact.

## Select the setup

- For live work establish which instrument and what is connected to each port. Use existing context. Identify the screenless unit by model and physical USB path when needed. Serial 400 alone is ambiguous. Target NanoVNA-H firmware 1.2.46. Only reflection has been bench tested here. For multiple units use --port with the matching /dev/serial/by-path/ link. For other firmware verify scan bypass semantics before extending support.
- Use a passive, isolated measurement setup. Leave CH1 unused for reflection. For transmission or combined measurements include both paths in the fixture label. Establish a stable unit label and a fixture label describing the cables, adapters and exact calibration plane. Keep both labels identical across the standards and DUT. Put the component name and changing details in --notes. Preserve lead positions. Stop for a physical change only when needed. Never capture a standard until its connection is confirmed.
- Default to 3–30 MHz with 1,001 measured points for the demonstrated workflow. Honour requested ranges. A 10,001 point sweep on the same span uses 2,700 Hz steps. Use an integer Hz spacing. A changed grid needs matching calibration data.
- Inspect metadata.json and setup.txt under captures/nanovna-headless-osl-* and captures/nanovna-headless-forward-* for matching calibration, date and provenance. Reuse a suitable profile when instrument, firmware, fixture, mode and grid agree. Confirm unchanged physical setup if uncertain. Repeat the applicable checks below after reconnecting or suspected drift. Never apply host correction to already corrected data.

## Choose the mode from the requested result

| Requested result | Capture mode | Standards in fit order | Fresh checks |
|---|---|---|---|
| Impedance, SWR or S11 | reflection (default) | load open short | check |
| S21 only, well matched input | transmission | isolation through | through-check |
| S11 and S21, or source mismatch correction needed | combined | load open short isolation through | check and through-check |

Use the same --mode on every capture and replay, including standards. For filters with unknown input match prefer combined. Guide one confirmed connection at a time.

- For load, open, short and check, use the CH0 DUT plane. With clips, calibrate at the tips and preserve spacing and routing. In combined mode terminate the CH1 path separately in 50 Ω.
- For isolation, disconnect the paths from each other and terminate each independently in 50 Ω at its DUT plane. Keep cable routing unchanged.
- For through, connect the two DUT planes directly with a nominally lossless, zero-delay connection. Record any adapter. Its loss and phase become part of the reference. Disconnect and reconnect for through-check.
- For dut, drive the input from CH0 and connect the output to CH1 when measuring transmission.

## Capture one connection at a time

Run the following example only for a confirmed load. Substitute the actual labels, notes and grid. Retain the printed capture directories across turns.

```bash
python3 scripts/nanovna_headless.py capture load --unit headless-H --fixture CH0-SMA --grid 3000000 30000000 1001 --notes "50 ohm standard directly on CH0"
```

Change the role according to the table or use dut. The following example uses reflection. Standards may be acquired in any order. For a new calibration take one capture per standard, then fit in the exact argument order below. Use actual directory paths for the variables. Do not select files by recency alone.

```bash
python3 scripts/nanovna_headless.py fit "$LOAD" "$OPEN" "$SHORT"
python3 scripts/nanovna_headless.py apply "$CALIBRATION" "$CHECK"
python3 scripts/nanovna_headless.py apply "$CALIBRATION" "$DUT"
python3 scripts/nanovna_impedance.py "$RESULT/s11.csv" --output "$RESULT/impedance"
```

Use the directory printed by fit as CALIBRATION and the one printed by each apply as its RESULT. After fitting, request the fresh checks listed for the selected mode before relying on the profile. A repeated standard tests repeatability. Use a separate known impedance as a DUT for independent accuracy. For a load check report median and maximum load error and any systematic offset. Retain suspect results for review. For antenna plots use scripts/nanovna_antenna.py plot on corrected s11.csv.

For combined mode use the following pattern. Repeat the capture command with each confirmed role and the same setup, changing the notes to describe each connection. For transmission alone substitute --mode transmission and fit only "$ISOLATION" "$THROUGH". Skip the load check in transmission mode.

```bash
python3 scripts/nanovna_headless.py capture isolation --mode combined --unit headless-H --fixture SMA-pair-A --notes "Both cable ends separately terminated in 50 ohms"
python3 scripts/nanovna_headless.py fit "$LOAD" "$OPEN" "$SHORT" "$ISOLATION" "$THROUGH"
python3 scripts/nanovna_headless.py apply "$CALIBRATION" "$CHECK"
python3 scripts/nanovna_headless.py apply "$CALIBRATION" "$THROUGH_CHECK"
python3 scripts/nanovna_headless.py apply "$CALIBRATION" "$DUT"
```

Report the median and maximum complex distance from unity for through-check. In combined mode also inspect through S11 for unexpected reflection. Use a known attenuator for independent validation. Report S21 from s21.csv as complex linear values or derive gain in dB as 20 log10 |S21|. Insertion loss has the opposite sign. Flag measurements near the isolation noise floor and repeat isolation to estimate variability before claiming deep rejection.

## Acquisition and records

[Firmware scan flags](https://github.com/DiSlord/NanoVNA-D/blob/v1.2.46/main.c) give mask 61 for transmission and 63 for combined. Both bypass calibration, electrical delay and S21 offset. Combined rows contain frequency, S11 real/imaginary then S21 real/imaginary. Subtract complex isolation from both DUT and through S21, then divide DUT by through. Transmission mode stops here. Combined mode multiplies by (1−M·S11) using corrected S11 and fitted source match M. This forward model assumes a matched receiver and ideal through. It does not correct receiver mismatch or measure S12 or S22.

Mask 27 requests frequency and complex S11 with calibration and electrical delay bypassed. The script saves command replies, checks every frequency, records differences at shared endpoints and keeps the later sample. Inspect large discontinuities against a repeat. A failed capture without metadata.json is incomplete. Preserve it. The fit assumes ideal standards at 50 Ω. For uncorrected reading m, directivity D, source match M and tracking T, corrected S11 is (m−D)/(T+M(m−D)). The CSV files keep uncorrected samples, coefficients and corrected results separate.

To rebuild an earlier segmented session, add --replay PATH_TO_ORIGINAL_CAPTURE to each capture command with its confirmed role, fixture and exact grid. This reads segment0.raw onward, verifies the echoed commands and writes new derived captures. Check the archived setup notes first. Mark an undocumented fixture as unknown and restrict its calibration to that archived session. Never use an incomplete trial or a single scan in place of a full standard.
