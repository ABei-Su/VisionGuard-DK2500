from __future__ import annotations

import subprocess
from dataclasses import dataclass, asdict
from typing import Sequence


@dataclass
class StepResult:
    name: str
    command: str
    returncode: int
    status: str

    def to_dict(self) -> dict:
        return asdict(self)


def run_step(name: str, command: Sequence[str], timeout: float | None = None) -> StepResult:
    proc = subprocess.run(command, check=False, timeout=timeout)
    return StepResult(name=name, command=" ".join(command), returncode=proc.returncode, status="PASS" if proc.returncode == 0 else "FAIL")
