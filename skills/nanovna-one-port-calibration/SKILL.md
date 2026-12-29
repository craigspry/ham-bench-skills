---
name: nanovna-one-port-calibration
description: Calibrate a NanoVNA-H or NanoVNA-H4 at the test fixture terminals to account for leads and adapters in one-port measurements. Guide the user through open-short-load calibration, verify correction and save to a user-approved slot without overwriting other calibrations.
---

# NanoVNA one-port calibration

For headless NanoVNA-H acquisition, default to [segmented sweeps and host calibration](../nanovna-headless/SKILL.md) unless onboard correction is requested. Use the corrected result for analysis.

Before live work, ask once per instrument unless already known, “Is this NanoVNA screenless (including a broken display), or does it have a working screen?” Skip this for saved data. Either model can have either setup. Record the answer and model in the capture notes.

For a screenless unit, use USB replies for all checks and report settings and results in chat. Guide physical connections by port label. With a working screen, the operator can also check menus and readings. If multiple VNAs are connected, ask which to use and pass its verified by-path link with `--port` for sweeps.

1. Agree on the frequency span, point count, and measurement plane. Put the fixture and adapters on CH0 and calibrate where the DUT will connect. Leave CH1 unused. For clip leads, keep their length, separation, and routing as consistent as practical. The verified clip setup used 99 points from 100 kHz to 5 MHz.
2. Match the USB product `NanoVNA-H` or `NanoVNA-H4` to its CDC tty using [lab_serial.py](../../scripts/lab_serial.py). Open exclusively at 115200 baud, 8N1 with bounded timeouts. Commands end in CR and replies end at `ch>`. Verify `version`, and save the initial `sweep` and `cal` responses. Use approved host access if required.
3. With the operator confirming open clips, issue `sweep START_HZ STOP_HZ POINTS`, then verify with `sweep`. Issue `cal reset` to clear the working correction, then `cal open`. Query `cal` and verify the `open` flag. The reset replaces the working calibration, so preserve any unsaved calibration the operator wants to keep before proceeding.
4. Wait for the operator to confirm a short bridge at the same plane. Recheck the sweep and existing flags, issue `cal short`, then verify that `cal` reports both `open` and `short`.
5. Wait for confirmation that the known 50 Ω standard has replaced the short. Issue `cal load`, check all three flags, then issue `cal done`. Verify `cal` reports `Es`, `Er`, and `cal'ed` on firmware 1.2.44 and 1.2.46. Abort on an unexpected range, state, or incomplete response. Do not collect a standard speculatively.
6. Sweep the connected load with `scan START_HZ STOP_HZ POINTS 3`. It should give low reflection. A repeat with the calibration load checks consistency. A separate known reference at the same plane is a better accuracy check.
7. With a working screen, check for empty slots in the Recall menu without selecting one. On a screenless unit or if occupancy is uncertain, ask for explicit permission to overwrite the chosen slot. Never recall a slot to inspect it before saving, as this replaces the working calibration. Once the operator chooses the destination, issue `save N`, `recall N`, then verify `sweep` and `cal`. Record the slot, fixture, standards, timestamp, and raw responses under `captures/`.

The analyzer applies the slot's correction during subsequent sweeps. The local record documents how to reproduce the calibration. See the [one-port calibration reference](https://www.nxp.com/docs/en/application-note/AN12810.pdf).
