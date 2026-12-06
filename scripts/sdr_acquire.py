"""Capture RTL-SDR IQ with rtl_sdr and write a SigMF sidecar."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import signal
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("frequency_hz", type=int)
    parser.add_argument("--rate", type=int, default=2_048_000)
    parser.add_argument("--samples", type=int, default=2_048_000)
    parser.add_argument("--gain", type=float, default=0, help="0 selects tuner auto gain in rtl_sdr")
    parser.add_argument("--ppm", type=int, default=0)
    parser.add_argument("--device", default="0", help="RTL-SDR device index or USB serial")
    parser.add_argument("--notes", required=True, help="Antenna, setup, and intended signal")
    args = parser.parse_args()
    if (not 1 <= args.frequency_hz <= 2**32 - 1 or not 1 <= args.samples <= (2**32 - 1)//2
            or not (225_001 <= args.rate <= 300_000 or 900_001 <= args.rate <= 3_200_000)
            or not -100 <= args.gain <= 100):
        parser.error("Invalid frequency, sample count, librtlsdr sample rate or gain.")

    now = datetime.now(timezone.utc)
    directory = ROOT / "captures" / now.strftime("sdr-%Y%m%dT%H%M%S%fZ")
    directory.mkdir(parents=True)
    print(directory, flush=True)
    data = directory / "recording.sigmf-data"
    command = ["rtl_sdr", "-d", args.device, "-f", str(args.frequency_hz),
               "-s", str(args.rate), "-n", str(args.samples), "-g", str(args.gain),
               "-p", str(args.ppm), str(data)]
    with (directory / "rtl_sdr.log").open("wb") as log:
        with subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT) as process:
            try:
                code = process.wait(timeout=args.samples / args.rate + 15)
            except (subprocess.TimeoutExpired, KeyboardInterrupt):
                process.send_signal(signal.SIGINT)
                try:
                    process.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
                code = 1
    report = (directory / "rtl_sdr.log").read_text(errors="replace")
    size = data.stat().st_size if data.exists() else 0
    tuned = re.search(r"Tuned to (\d+) Hz", report)
    sampled = re.search(r"Sampling at (\d+) S/s", report)
    valid_settings = (tuned is not None and int(tuned[1]) == args.frequency_hz
                      and sampled is not None and int(sampled[1]) == args.rate
                      and not re.search(r"WARNING|failed|PLL not locked|short write", report, re.I))
    complete = code == 0 and size == 2 * args.samples and valid_settings
    (directory / "acquisition.json").write_text(json.dumps({
        "utc_host_command_start": now.isoformat(), "command": command, "notes": args.notes,
        "exit_code": code, "expected_bytes": 2 * args.samples, "observed_bytes": size,
        "complete_by_cli_and_length_checks": complete,
        "sample_continuity_verified": False,
    }, indent=2) + "\n")
    if not complete:
        raise SystemExit(f"Capture incomplete or settings unverified. Retained raw bytes and logs in {directory}")

    metadata = {
        "global": {"core:datatype": "cu8", "core:version": "1.2.0",
                   "core:sample_rate": args.rate, "core:recorder": "rtl_sdr",
                   "core:description": args.notes},
        "captures": [{"core:sample_start": 0, "core:frequency": args.frequency_hz}],
        "annotations": [],
    }
    identification = re.search(r"^Found (.+ tuner)$", report, re.M)
    if identification:
        hardware = identification[1]
        if "RTL-SDR Blog V4 Detected" in report:
            hardware = "RTL-SDR Blog V4, RTL2832U, " + hardware
        metadata["global"]["core:hw"] = hardware
    # Host command launch time is retained separately; it is not a first-sample timestamp.
    (directory / "recording.sigmf-meta").write_text(json.dumps(metadata, indent=2) + "\n")
    print(f"Saved {args.samples:,} complex samples. See rtl_sdr.log for device and gain details.")


if __name__ == "__main__":
    main()
