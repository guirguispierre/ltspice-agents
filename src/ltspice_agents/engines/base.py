"""Engine provider contract.

An engine turns a SPICE deck into artifacts: a log file and one or more raw
waveform files. Engines are detected (bring-your-own binaries are never
installed by us) and report capabilities so callers can pick deliberately.
"""

from __future__ import annotations

import os
import subprocess
from dataclasses import dataclass, field


@dataclass
class EngineInfo:
    id: str
    name: str
    available: bool
    path: str | None = None
    version: str | None = None
    supports: dict[str, bool] = field(default_factory=dict)
    reason: str | None = None          # why unavailable / caveats


@dataclass
class RunResult:
    ok: bool
    returncode: int
    log_path: str
    raw_paths: list[str]
    extra: dict = field(default_factory=dict)


class Engine:
    id = "base"

    def info(self) -> EngineInfo:  # pragma: no cover
        raise NotImplementedError

    def run(self, deck_path: str, workdir: str, step_combo: dict | None,
            step_index: int, timeout_s: float = 300.0) -> RunResult:
        raise NotImplementedError


def which(binary: str) -> str | None:
    for d in os.environ.get("PATH", "").split(os.pathsep):
        p = os.path.join(d, binary)
        if os.path.isfile(p) and os.access(p, os.X_OK):
            return p
    return None


def run_cmd(argv: list[str], cwd: str, timeout_s: float,
            env_extra: dict | None = None) -> subprocess.CompletedProcess:
    env = dict(os.environ)
    if env_extra:
        env.update(env_extra)
    return subprocess.run(argv, cwd=cwd, timeout=timeout_s,
                          capture_output=True, text=False, env=env)
