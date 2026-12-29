---
name: nanovna-headless
description: Run headless NanoVNA-H CH0 measurements, segmented sweeps beyond 101 points, computer-based open/short/load calibration and offline S11 correction. Use for screenless NanoVNA-H measurements by default. For explicit onboard calibration or slot recall follow nanovna-one-port-calibration or nanovna-antenna.
---

# Headless NanoVNA-H

Run from the lab root. Use [nanovna_headless.py](../../scripts/nanovna_headless.py). Only capture talks to USB, and capture with --replay works entirely offline. Report results in chat. Keep the hardware's working calibration and flash slots intact.

## Select the setup

- For live work establish which instrument and what is connected to CH0. Use existing context. Identify the screenless unit by model and physical USB path when needed. Serial 400 alone is ambiguous. The tested combination is NanoVNA-H firmware 1.2.46. For multiple units use --port with the matching /dev/serial/by-path/ link. For other firmware verify scan bypass semantics before extending support.
- Use a passive, isolated measurement setup. Keep CH1 unused. Establish a stable unit label and a fixture label describing the cables, adapters and exact calibration plane. Keep both labels identical across the standards and DUT. Put the component name and changing details in --notes. Preserve lead positions. Stop for a physical change only when needed. Never capture a standard until its connection is confirmed.
- Default to 3–30 MHz with 1,001 measured points for the demonstrated workflow. Honour requested ranges. A 10,001 point sweep on the same span uses 2,700 Hz steps. Use an integer Hz spacing. A changed grid needs matching calibration data.
- Inspect captures/nanovna-headless-osl-*/metadata.json and setup.txt for matching calibration, date and provenance. Reuse a suitable profile when instrument, firmware, fixture and grid agree. Confirm unchanged physical setup if uncertain. Recheck with a known load after reconnecting or suspected drift. Never apply host correction to already corrected data.

## Capture one connection at a time

Run the following example only for a confirmed load. Substitute the actual labels, notes and grid. Retain the printed capture directories across turns.

```bash
python3 scripts/nanovna_headless.py capture load --unit headless-H --fixture CH0-SMA --grid 3000000 30000000 1001 --notes "50 ohm standard directly on CH0"
```

Change the role to open, short, check (reconnected nominal 50 Ω load), or dut as appropriate. Standards may be acquired in any order. For a new calibration take one capture per standard, then fit in the exact argument order below. Use actual directory paths for the variables. Do not select files by recency alone.

```bash
python3 scripts/nanovna_headless.py fit "$LOAD" "$OPEN" "$SHORT"
python3 scripts/nanovna_headless.py apply "$CALIBRATION" "$CHECK"
python3 scripts/nanovna_headless.py apply "$CALIBRATION" "$DUT"
python3 scripts/nanovna_impedance.py "$RESULT/s11.csv" --output "$RESULT/impedance"
```

Use the directory printed by fit as CALIBRATION and the one printed by each apply as its RESULT. After fitting, request a fresh load check before relying on the profile. A repeated standard tests repeatability. Use a separate known impedance as a DUT for independent accuracy. Report median and maximum load error and any systematic offset. Retain suspect results for review. For antenna plots use scripts/nanovna_antenna.py plot on corrected s11.csv.

## Acquisition and records

Mask 27 requests frequency and complex S11 with calibration and electrical delay bypassed. The script saves command replies, checks every frequency, records differences at shared endpoints and keeps the later sample. Inspect large discontinuities against a repeat. A failed capture without metadata.json is incomplete. Preserve it. The fit assumes ideal standards at 50 Ω. For uncorrected reading m, directivity D, source match M and tracking T, corrected S11 is (m−D)/(T+M(m−D)). The CSV files keep uncorrected samples, coefficients and corrected results separate.

To rebuild an earlier segmented session, add --replay PATH_TO_ORIGINAL_CAPTURE to each capture command with its confirmed role, fixture and exact grid. This reads segment0.raw onward, verifies the echoed commands and writes new derived captures. Check the archived setup notes first. Mark an undocumented fixture as unknown and restrict its calibration to that archived session. Never use an incomplete trial or a single scan in place of a full standard.
