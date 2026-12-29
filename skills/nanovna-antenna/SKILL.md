---
name: nanovna-antenna
description: Check how well an antenna is matched across a frequency band using NanoVNA-H or NanoVNA-H4 S11 and SWR sweeps. Verify or recall calibration, check a reference load, plot results or compare measurements with an Xnec2c model.
---

# NanoVNA antenna analysis

For headless NanoVNA-H acquisition, default to [segmented sweeps and host calibration](../nanovna-headless/SKILL.md) unless onboard correction is requested. Use the corrected result for analysis.

Before live work, ask once per instrument unless already known, “Is this NanoVNA screenless (including a broken display), or does it have a working screen?” Skip this for saved data. Either model can have either setup. Record the answer and model in the capture notes.

For a screenless unit, use USB replies for all checks and report settings and results in chat. Guide physical connections by port label. With a working screen, the operator can also check menus and readings. If multiple VNAs are connected, ask which to use and pass its verified by-path link with `--port` for sweeps.

Use [scripts/nanovna_antenna.py](../../scripts/nanovna_antenna.py) from the repository root. For a 3–30 MHz calibration previously saved to slot 1, use `sweep --slot 1 --range 3000000 30000000 --notes "Antenna setup"`. Use `plot S11.csv --output DIR` for S11 and SWR, optionally adding `--xnec-csv MODEL.csv --unun-ratio 9` for the model overlay.

## Identify and sweep

1. Match sysfs product `NanoVNA-H` or `NanoVNA-H4` to its CDC tty and use the corresponding `/dev/serial/by-path/` link when available. The TinySA may share USB ID `0483:5740` and serial string `400`. Use the product and current physical port to tell them apart. The sandbox may hide the tty. Use approved host access when needed. See the lab's [AGENTS.md](../../AGENTS.md).
2. Open exclusively with pySerial at 115200 baud, 8N1 and bounded timeouts. Send CR-terminated commands and read complete responses through `ch>`. An empty command can synchronize the prompt. Verify `version`. Tested versions include H `1.2.46` and H4 `1.2.44`.
3. Query `sweep` for start and stop in Hz and point count, and `cal` for correction status. On the tested firmware `cal'ed` indicates correction is enabled. If recalling a calibration, use the slot the operator saved, then query `sweep` and `cal` again. Recall changes the working setup. Preserve saved slots unless the user requests changes.
4. Run `scan <start_hz> <stop_hz> <points> 3` for a fresh S11 sweep. Mask 3 requests frequency plus complex S11 and leaves correction enabled when the active calibration applies. Keep the raw command response and calibration replies. Check row count, endpoints, increasing frequencies and finite real and imaginary values. Record instrument version, timestamp with timezone, commands, antenna/load, feed line and calibration plane as known. Keep the raw capture even if validation fails.

See the [NanoVNA-D firmware source](https://github.com/DiSlord/NanoVNA-D).

## Analyze the measured sweep

- Compute `m = hypot(real, imag)`, `S11_dB = 20*log10(m)`, reflected power fraction `m*m` and `SWR = (1+m)/(1-m)` for `m < 1`. Treat `m = 1` as infinite SWR and flag `m > 1` for review. Preserve raw values in either case.
- Reuse the same complex samples for an SWR plot unless the setup has changed or the user asks for a fresh acquisition. Export derived CSV and plot separately. Report measured frequency points and minima, and distinguish interpolation from an actual reading.
- If reflection is near total across the band, a known 50 Ω termination under the same calibration can check the setup before recalibrating. Record where the load was connected and whether it is the same load used for calibration. A good reading at the VNA only checks the setup at that plane. Calibration requires the appropriate standards at the intended reference plane.
- Interpret SWR as a match measurement. A low SWR alone cannot establish radiation efficiency or distinguish antenna radiation from feed-line, transformer or ground losses.

## Compare with Xnec2c when requested

- Use measured wire lengths and geometry, counterpoise, feed-point height and ground assumptions. Record cable and choke placement, and identify any omitted common-mode path. The [example NEC model](../../models/random-wire-8p9m.nec) is an 8.9 m vertical and one 5 m counterpoise with assumed soil properties and 5 cm clearance. Its frequency grid is 3–30 MHz with 101 points.
- Run Xnec2c with `--batch --write-csv <output.csv> -i <model.nec>` on an available display, then verify a complete impedance export. The tested Xnec2c 4.4.16 loaded the model in batch but waited for the frequency loop to start. The successful host run explicitly invoked the built-in `Start_Frequency_Loop` after input load. If batch stalls, check that the frequency loop is running and use the GUI's frequency-loop control or an approved host invocation. Avoid changing the user's math library or display configuration as a routine fix.
- For an ideal 9:1 unun, use `Z_in = (zreal + j*zimag)/9`, then `S11 = (Z_in - 50)/(Z_in + 50)`. Match frequencies before overlaying predicted and measured SWR. Use the simulated antenna-side impedance columns, since Xnec2c's default 50 Ω SWR describes a different reference plane. Label the ideal transformation and modeling omissions on the result.
