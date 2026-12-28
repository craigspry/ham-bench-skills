"""Shared USB discovery and raw capture for supported serial instruments."""
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def instrument_port(product, override=None):
    if override:
        return override
    products = (product,) if isinstance(product, str) else product
    devices = [
        p.parent for p in Path("/sys/bus/usb/devices").glob("*/product")
        if p.read_text().strip() in products
    ]
    ports = [
        tty.name for usb in devices
        for tty in usb.glob(f"{usb.name}:*/tty/ttyACM*")
    ]
    if len(ports) != 1:
        raise SystemExit(f"Expected one serial interface for {product}, found {ports}. Use --port if needed.")
    return f"/dev/{ports[0]}"


class Capture:
    def __init__(self, label, port, notes):
        now = datetime.now().astimezone()
        self.path = ROOT / "captures" / now.strftime(f"{label}-%Y%m%dT%H%M%S%f%z")
        self.path.mkdir(parents=True)
        self.log(f"{now.isoformat()}\nPort: {port}\nUSB CDC 115200 8N1\nSetup: {notes}\n")

    def log(self, message):
        with (self.path / "setup.txt").open("a") as log:
            log.write(message + "\n")

    def send(self, device, command, terminator=b"\n"):
        self.log(f"> {command!r} ({terminator!r} terminator)")
        device.write(command.encode("ascii") + terminator)

    def query(self, device, command, name, *, terminator=b"\n", prompt=b"\n"):
        self.send(device, command, terminator)
        data = device.read_until(prompt, size=262144)
        (self.path / f"{name}.raw").write_bytes(data)
        if not data.endswith(prompt):
            raise RuntimeError(f"Incomplete response to {command!r}. See {self.path}")
        return data
