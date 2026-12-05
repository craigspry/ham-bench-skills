"""Capture a receive-only TinySA Ultra spectrum sweep and save its raw reply."""
import argparse
import csv
import math
import re
import time

from lab_serial import Capture, instrument_port


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("start_hz", type=int)
    parser.add_argument("stop_hz", type=int)
    parser.add_argument("--points", type=int, default=201)
    parser.add_argument("--rbw-khz", type=int, default=30)
    parser.add_argument("--port")
    parser.add_argument("--notes", required=True)
    args = parser.parse_args()
    if not (0 < args.start_hz < args.stop_hz and 2 <= args.points <= 450
            and 3 <= args.rbw_khz <= 600):
        parser.error("Specify an increasing positive range, 2–450 points and RBW of 3–600 kHz.")

    import serial

    port = instrument_port("tinySA4", args.port)
    with serial.Serial(port, 115200, timeout=20, write_timeout=2, exclusive=True) as device:
        capture = Capture("tinysa-sweep", port, args.notes)
        print(capture.path, flush=True)
        time.sleep(.35)

        def query(command, filename):
            reply = capture.query(device, command, filename, terminator=b"\r", prompt=b"ch>")
            time.sleep(.15)
            return reply

        def check_command(command, filename):
            reply = query(command, filename)
            if (command.encode() not in reply or
                    re.search(rb'usage|invalid|error|unknown|incorrect|\r\n\?', reply, re.I)):
                raise RuntimeError(f"TinySA did not acknowledge {command!r}: {reply!r}")

        for attempt in range(1, 5):
            if b"tinysa4" in query("version", f"version-{attempt}").lower():
                break
        else:
            raise RuntimeError("Could not confirm TinySA Ultra identity.")
        check_command("mode low input", "input-mode")
        check_command("trace dBm", "level-unit")
        check_command(f"rbw {args.rbw_khz}", "rbw")
        command = f"scan {args.start_hz} {args.stop_hz} {args.points} 3"
        sweep = query(command, "scan")
        capture.log(f"Requested RBW: {args.rbw_khz} kHz. Units: dBm. Analyzer left in receive mode.")
        check_command("resume", "resume")

    rows = []
    for line in sweep.decode("ascii").splitlines():
        if re.match(r"^\s*\d+\s+", line):
            frequency, level, _ = line.split()
            rows.append((int(frequency), float(level)))
    if (len(rows) != args.points or rows[0][0] != args.start_hz or rows[-1][0] != args.stop_hz
            or any(a[0] >= b[0] for a, b in zip(rows, rows[1:]))
            or any(not math.isfinite(level) for _, level in rows)):
        raise RuntimeError(f"Incomplete or invalid sweep in {capture.path}")
    with (capture.path / "spectrum.csv").open("w", newline="") as output:
        writer = csv.writer(output)
        writer.writerow(("frequency_hz", "level_dbm"))
        writer.writerows(rows)
    frequency, level = max(rows, key=lambda row: row[1])
    print(f"{len(rows)} points; highest sampled level {level:g} dBm at {frequency} Hz")


if __name__ == "__main__":
    main()
