"""Design/session state shared by CLI and MCP adapters.

A session holds open designs (netlist decks and schematics), an active
design, and simulation jobs. CLI invocations get a fresh session; the MCP
server process keeps one for the connection's lifetime.
"""

from __future__ import annotations

import os
import tempfile
import time
import uuid
from dataclasses import dataclass, field


@dataclass
class Design:
    path: str
    kind: str            # 'netlist' | 'schematic' | 'other'
    opened_at: float = field(default_factory=time.time)


@dataclass
class SimJob:
    job_id: str
    design_path: str
    engine_id: str
    workdir: str
    status: str = "queued"     # queued | running | done | error
    started_at: float | None = None
    finished_at: float | None = None
    log_paths: list[str] = field(default_factory=list)
    raw_paths: list[str] = field(default_factory=list)
    steps: list[dict] = field(default_factory=list)
    error: str | None = None
    proc = None                # subprocess handle while running


class Session:
    def __init__(self, workdir_root: str | None = None):
        self.designs: dict[str, Design] = {}
        self.active: str | None = None
        self.jobs: dict[str, SimJob] = {}
        self.workdir_root = workdir_root or os.path.join(
            tempfile.gettempdir(), "ltspice-agents")
        os.makedirs(self.workdir_root, exist_ok=True)

    # ---- designs -------------------------------------------------------
    def open_design(self, path: str) -> Design:
        ap = os.path.abspath(os.path.expanduser(path))
        if not os.path.isfile(ap):
            raise FileNotFoundError(ap)
        ext = os.path.splitext(ap)[1].lower()
        kind = "netlist" if ext in (".net", ".cir", ".sp", ".ckt") \
            else "schematic" if ext == ".asc" else "other"
        d = Design(path=ap, kind=kind)
        self.designs[ap] = d
        self.active = ap
        return d

    def set_design_content(self, path: str, content: str) -> Design:
        ap = os.path.abspath(os.path.expanduser(path))
        os.makedirs(os.path.dirname(ap), exist_ok=True)
        with open(ap, "w", encoding="utf-8") as f:
            f.write(content)
        if ap not in self.designs:
            return self.open_design(ap)
        return self.designs[ap]

    # ---- jobs ----------------------------------------------------------
    def new_job(self, design_path: str, engine_id: str) -> SimJob:
        jid = uuid.uuid4().hex[:10]
        workdir = os.path.join(self.workdir_root, f"job-{jid}")
        os.makedirs(workdir, exist_ok=True)
        job = SimJob(job_id=jid, design_path=design_path,
                     engine_id=engine_id, workdir=workdir)
        self.jobs[jid] = job
        return job


_session: Session | None = None


def get_session() -> Session:
    global _session
    if _session is None:
        _session = Session()
    return _session
