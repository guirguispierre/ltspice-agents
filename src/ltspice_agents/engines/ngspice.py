"""ngspice engine — the primary open backend.

Runs `ngspice -b` on a wrapped deck. A trailing .control section executes the
deck's analyses, writes a binary rawfile, and quits — keeping .meas results in
the log and artifacts deterministic. Decks that already carry .control run
as-is (the agent owns their artifact writes).
"""

from __future__ import annotations

import glob
import os
import re
import subprocess
import time

from .base import Engine, EngineInfo, RunResult, which


class NgSpiceEngine(Engine):
    id = "ngspice"

    def binary(self) -> str | None:
        return which("ngspice")

    def info(self) -> EngineInfo:
        path = self.binary()
        if not path:
            return EngineInfo(
                id=self.id, name="ngspice", available=False,
                reason="ngspice not on PATH — install with your package "
                       "manager (apt/dnf/brew/conda-forge: ngspice)")
        version = None
        try:
            out = subprocess.run([path, "--version"], capture_output=True,
                                 text=True, timeout=10)
            m = re.search(r"ngspice-(\d+)", out.stdout + out.stderr)
            if m:
                version = m.group(1)
        except Exception:
            pass
        return EngineInfo(
            id=self.id, name="ngspice", available=True, path=path,
            version=version,
            supports={
                "tran": True, "ac": True, "dc": True, "op": True,
                "noise": True, "tf": True, "meas": True,
                "step": False,   # emulated by ltspice-agents expansion
                "ltspice_models": False,
            },
            reason="stepped runs are emulated as per-step decks")

    def run(self, deck_path: str, workdir: str, step_combo: dict | None,
            step_index: int, timeout_s: float = 300.0) -> RunResult:
        from ..netlist import parse_netlist

        raw_name = f"sim.raw" if step_index == 0 else f"sim_step{step_index}.raw"
        log_name = "sim.log" if step_index == 0 else f"sim_step{step_index}.log"
        raw_path = os.path.join(workdir, raw_name)
        log_path = os.path.join(workdir, log_name)

        src = open(deck_path, "r", encoding="utf-8", errors="replace").read()
        parsed = parse_netlist(src)
        has_control = any(c.name == ".control" for c in parsed.cards)

        wrapped = src
        if not has_control:
            wrapped = (src.rstrip("\n") + "\n.control\n"
                       "set filetype=binary\n"
                       "run\n"
                       f"write {raw_path} all\n"
                       "quit\n.endc\n")
        # The wrapped deck lives in the job workdir, but ngspice runs with
        # cwd = the original deck's directory so relative .inc/.lib/PWL-file
        # references still resolve. The -o log and `write` paths are absolute.
        deck_dir = os.path.dirname(os.path.abspath(deck_path))
        run_deck = os.path.join(workdir, os.path.basename(deck_path))
        with open(run_deck, "w") as f:
            f.write(wrapped)

        before = {p: os.path.getmtime(p)
                  for p in glob.glob(os.path.join(workdir, "*.raw"))}
        try:
            proc = subprocess.run(
                [self.binary(), "-b", "-o", log_path, run_deck],
                cwd=deck_dir, timeout=timeout_s,
                capture_output=True, text=False)
            rc = proc.returncode
            stderr = proc.stderr.decode("utf-8", errors="replace")
        except subprocess.TimeoutExpired:
            return RunResult(ok=False, returncode=-1, log_path=log_path,
                             raw_paths=[],
                             extra={"error": f"timeout after {timeout_s}s"})
        except OSError as e:
            return RunResult(ok=False, returncode=-1, log_path=log_path,
                             raw_paths=[], extra={"error": str(e)})

        if stderr.strip():
            with open(log_path, "a") as f:
                f.write("\n=== stderr ===\n" + stderr)

        # collect rawfiles created or rewritten during this run (covers both
        # our deterministic `write <raw>` and a deck's own .control writes)
        raws = sorted(p for p in glob.glob(os.path.join(workdir, "*.raw"))
                      if os.path.getmtime(p) > before.get(p, 0))
        return RunResult(ok=rc == 0, returncode=rc, log_path=log_path,
                         raw_paths=raws)
