---
name: zoyi-dmm
description: Read or log voltage, resistance, and capacitance with the ZOYI ZT-703S OpenOSC multimeter. Use when the user asks for a meter reading with probes on the DMM terminals, including brief requests such as "now the resistor" or "read the capacitor".
---

# ZOYI multimeter

Use [scripts/zoyi_dmm.py](../../scripts/zoyi_dmm.py) from the repository root. For example, run `python3 -B scripts/zoyi_dmm.py dc-voltage --notes "Supply at the load"`. For resistance and capacitance, pass `--deenergized` once the setup is confirmed.

## Select the measurement

- Use the multimeter terminals for these readings. If the user has just connected the leads and requested a measurement, proceed when the setup is clear. Before switching to resistance or capacitance, establish that the circuit is de-energized and capacitors are discharged. An earlier live voltage reading at the same probes is a reason to confirm the change in setup.
- Find `ZT703S Instruments` in USB sysfs and map its current CDC interface to the matching tty or `/dev/serial/by-path/` link. Use approved host access if the sandbox hides the port. Open exclusively with pySerial at 115200 baud, 8N1, bounded read and write timeouts, and LF-terminated commands.
- Verify `*IDN?`. The DMM profile reported by OpenOSC 0.23.4 is `XDM1041`. If the instrument is in the scope profile and DMM-mode operation is needed, check with the user if the jack or mode is unclear. Software mode changes can re-enumerate the USB device.
- Query `FUNC?` and preserve the selected function if it matches the request. To select a different requested function, use `CONF:VOLT:DC`, `CONF:VOLT:AC`, `CONF:RES`, or `CONF:CAP`. Then wait for `*OPC?` to return `1` and verify `FUNC?` again. Allow a longer timeout for configuration. If AC versus DC matters and the setup gives no clue, ask or report the mode the meter confirms. The tested firmware returned `"VOLT"` for DC volts.

## Read and save

1. Send `READ?` for a fresh reading and `SYST:DMM:RES?` for metadata. The metadata fields start with function, value, and status. Range mode `1` indicates autorange. Keep the raw replies and distinguish the fresh reading from the metadata sample if their values differ.
2. Check function, status and numeric value before reporting. Status `0` with a finite value was valid for these tests. `NAN` with status `14` means the meter has no displayed number. An overrange indication or sentinel such as `1E+9` is not a physical reading. Check metadata instead of reporting the sentinel as a measurement.
3. Capacitance autorange can initially report no number. Give it time to settle and retry a bounded number of fresh readings, retaining the failed replies. If the reading remains unavailable, check whether the display has a value or ask the user what it shows. `DISP:DATA?` can capture the display as a binary BMP block when supported.
4. Report volts, ohms, or farads with a suitable metric prefix and preserve the meter's precision. State known probe placement and whether the component was isolated when it affects interpretation. For a resistor or capacitor measured in circuit, parallel paths may affect the reading.
5. Store raw replies and setup under a timestamped `captures/` directory. Include the exact commands, mode, meter identity, and timestamp with timezone.

See the [OpenOSC multimeter command reference](https://github.com/bve/OpenOSC/wiki/SCPI-Reference#multimeter).
