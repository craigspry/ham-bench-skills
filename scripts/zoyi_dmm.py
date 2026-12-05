"""Read one voltage, resistance, or capacitance sample from the ZOYI."""
import argparse
import math
import time

from lab_serial import Capture, instrument_port

FUNCTIONS = {
    "dc-voltage": ("CONF:VOLT:DC", {"VOLT", "VOLT:DC"}, 0, "V"),
    "ac-voltage": ("CONF:VOLT:AC", {"VOLT:AC"}, 1, "V"),
    "resistance": ("CONF:RES", {"RES"}, 2, "ohm"),
    "capacitance": ("CONF:CAP", {"CAP"}, 5, "F"),
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("measurement", choices=FUNCTIONS)
    parser.add_argument("--port")
    parser.add_argument("--notes", default="Probe placement unspecified")
    parser.add_argument("--deenergized", action="store_true",
                        help="Confirm power is off and capacitors are discharged")
    args = parser.parse_args()
    if args.measurement in {"resistance", "capacitance"} and not args.deenergized:
        parser.error("Resistance and capacitance require --deenergized after confirming the setup.")

    import serial

    command, aliases, code, unit = FUNCTIONS[args.measurement]
    port = instrument_port("ZT703S Instruments", args.port)
    with serial.Serial(port, 115200, timeout=12, write_timeout=2, exclusive=True) as device:
        capture = Capture(f"zoyi-dmm-{args.measurement}", port, args.notes)
        print(capture.path, flush=True)
        if args.deenergized:
            capture.log("Operator confirmed power is off and capacitors are discharged.")
        if not capture.query(device, "*IDN?", "identity").startswith(b"OpenOSC,XDM1041,"):
            raise SystemExit("Expected OpenOSC multimeter mode.")
        current = capture.query(device, "FUNC?", "initial-function").decode().strip().strip('"')
        if current not in aliases:
            capture.send(device, command)
            complete = capture.query(device, "*OPC?", "complete")
            if complete.strip() != b"1":
                raise RuntimeError("Meter did not confirm the function change.")
            capture.query(device, "FUNC?", "function")

        for attempt in range(1, 11):
            capture.query(device, "READ?", f"reading-{attempt}")
            result = capture.query(device, "SYST:DMM:RES?", f"metadata-{attempt}")
            fields = result.decode().strip().split(",")
            if len(fields) != 11 or int(fields[0]) != code:
                raise RuntimeError(f"Unexpected meter function or metadata: {result!r}")
            value = float(fields[1])
            if fields[2] == "0" and math.isfinite(value) and abs(value) < 1e9:
                print(f"{value:g} {unit}")
                return
            if fields[2] == "6":
                raise SystemExit("Meter reports overrange.")
            if attempt < 10:
                time.sleep(1)
        raise SystemExit("Meter did not report a valid reading.")


if __name__ == "__main__":
    main()
