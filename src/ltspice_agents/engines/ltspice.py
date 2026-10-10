"""LTspice engine — bring-your-own binary.

Detects a native LTspice install (Windows) or one reachable through wine on
Linux/macOS (`wine LTspice.exe` / XVIIx64.exe). Batch runs use the documented
`-b -Run` form. ltspice-agents never installs LTspice for you; when the
official MCP server exists it is the better path and this engine is only a
fallback.
"""

from __future__ import annotations

import os
import subprocess
import sys

from .base import Engine, EngineInfo, RunResult, which

_LT_NAMES = ["LTspice.exe", "XVIIx64.exe", "ltspice", "LTspice"]

_SEARCH_DIRS = [
    os.path.expandvars(r"%LOCALAPPDATA%\Programs\ADI\LTspice"),
    r"C:\Program Files\ADI\LTspice",
    r"C:\Program Files\LTC\LTspiceXVII",
    os.path.expanduser("~/Applications/LTspice.app/Contents/MacOS"),
    "/Applications/LTspice.app/Contents/MacOS",
]


class LTspiceEngine(Engine):
    id = "ltspice"

    def _find(self) -> tuple[str | None, list[str]]:
        """Returns (argv0_or_None, argv_prefix)."""
        for name in _LT_NAMES:
            p = which(name)
            if p:
                return p, []
        for d in _SEARCH_DIRS:
            for name in ("LTspice.exe", "XVIIx64.exe", "LTspice.exe"):
                cand = os.path.join(d, name)
                if os.path.isfile(cand):
                    return cand, []
        wine = which("wine")
        if wine:
            for d in _SEARCH_DIRS:
                for name in ("LTspice.exe", "XVIIx64.exe"):
                    cand = os.path.join(d, name)
                    if os.path.isfile(cand):
                        return cand, [wine]
        return None, []

    def info(self) -> EngineInfo:
        path, prefix = self._find()
        if not path:
            return EngineInfo(
                id=self.id, name="LTspice", available=False,
                reason="no LTspice binary found (native or wine); install "
                       "LTspice or use the ngspice engine")
        version = None
        try:
            out = subprocess.run([*prefix, path, "-uninstallation"],
                                 capture_output=True, timeout=5)
        except Exception:
            out = None
        return EngineInfo(
            id=self.id, name="LTspice", available=True, path=path,
            version=version,
            supports={"tran": True, "ac": True, "dc": True, "op": True,
                      "noise": True, "tf": True, "meas": True, "step": True,
                      "ltspice_models": True},
            reason="runs the real LTspice engine in batch mode "
                   + ("via wine" if prefix else "natively"))

    def run(self, deck_path: str, workdir: str, step_combo: dict | None,
            step_index: int, timeout_s: float = 300.0) -> RunResult:
        path, prefix = self._find()
        if not path:
            return RunResult(ok=False, returncode=-1,
                             log_path=os.path.join(workdir, "sim.log"),
                             raw_paths=[],
                             extra={"error": "LTspice binary not found"})
        base = os.path.splitext(os.path.basename(deck_path))[0]
        # LTspice -b writes <deck>.raw next to the deck and prints log to
        # stdout in batch mode.
        argv = [*prefix, path, "-b", "-Run", os.path.basename(deck_path)]
        try:
            proc = subprocess.run(argv, cwd=workdir, timeout=timeout_s,
                                  capture_output=True, text=False)
        except (subprocess.TimeoutExpired, OSError) as e:
            return RunResult(ok=False, returncode=-1,
                             log_path=os.path.join(workdir, "sim.log"),
                             raw_paths=[], extra={"error": str(e)})
        log_path = os.path.join(workdir, "sim.log")
        with open(log_path, "wb") as f:
            f.write(proc.stdout + b"\n=== stderr ===\n" + proc.stderr)
        raws = [os.path.join(workdir, p) for p in os.listdir(workdir)
                if p.lower().endswith(".raw")]
        return RunResult(ok=proc.returncode == 0, returncode=proc.returncode,
                         log_path=log_path, raw_paths=sorted(raws))
