from __future__ import annotations

import subprocess
from dataclasses import dataclass
from typing import Any


@dataclass
class UsbTopology:
    lsusb: str
    lsusb_tree: str

    def to_dict(self) -> dict[str, Any]:
        return {"lsusb": self.lsusb, "lsusb_t": self.lsusb_tree}


def run_command(cmd: list[str], timeout: float = 4.0) -> str:
    try:
        proc = subprocess.run(cmd, check=False, text=True, capture_output=True, timeout=timeout)
        return (proc.stdout or proc.stderr or "").strip()
    except Exception as exc:
        return f"unavailable: {exc}"


def collect_usb_topology() -> UsbTopology:
    return UsbTopology(lsusb=run_command(["lsusb"]), lsusb_tree=run_command(["lsusb", "-t"]))
