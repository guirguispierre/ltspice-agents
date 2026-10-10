"""Simulation runner: expands .step, drives engines, collects artifacts.

ngspice lacks a `.step` card, so stepped decks are expanded into one run per
combination; each step writes its own raw/log and the job aggregates meas
results. LTspice engines run stepped decks natively.
"""

from __future__ import annotations

import os
import threading
import time

from .contracts import Evidence, ToolError
from .engines import get_engine
from .netlist import expand_steps, instantiate_step, parse_netlist
from .rawfile import read_raw, info as raw_info
from .session import Session, SimJob
from .spice_log import parse_log, summary as log_summary


def start_simulation(sess: Session, design_path: str | None = None,
                     engine_name: str | None = None,
                     timeout_s: float = 300.0) -> tuple[SimJob, Evidence]:
    ev = Evidence()
    path = design_path or sess.active
    if not path:
        raise ToolError("no_design", "no open design — open_design first")
    if path not in sess.designs:
        sess.open_design(path)
    design = sess.designs[path]

    if design.kind == "schematic":
        raise ToolError(
            "schematic_source",
            "design is a .asc schematic — call get_schematic_netlist and "
            "write/save the derived .net first, or open a .net/.cir deck")
    if design.kind != "netlist":
        raise ToolError("unsupported_design",
                        f"cannot simulate {design.kind} file {path}")

    engine = get_engine(engine_name)
    if engine is None:
        raise ToolError("no_engine",
                        "no simulation engine available — install ngspice")
    eng_info = engine.info()
    ev.source("engine", id=eng_info.id, path=eng_info.path,
              version=eng_info.version)
    if eng_info.reason:
        ev.limitation(f"engine {eng_info.id}: {eng_info.reason}")

    job = sess.new_job(path, eng_info.id)

    def _run() -> None:
        job.status = "running"
        job.started_at = time.time()
        try:
            content = open(path, encoding="utf-8", errors="replace").read()
            parsed = parse_netlist(content)
            if eng_info.id == "ngspice" and parsed.steps:
                combos = expand_steps(parsed)
                job.steps = combos
                for i, combo in enumerate(combos):
                    step_content = instantiate_step(content, parsed, combo)
                    step_path = os.path.join(
                        job.workdir, f"deck_step{i}.net")
                    with open(step_path, "w") as f:
                        f.write(step_content)
                    res = engine.run(step_path, job.workdir, combo, i,
                                     timeout_s)
                    job.log_paths.append(res.log_path)
                    job.raw_paths.extend(res.raw_paths)
                    if not res.ok:
                        job.error = res.extra.get("error") or \
                            f"step {i} exited {res.returncode}"
            else:
                res = engine.run(path, job.workdir, None, 0, timeout_s)
                job.log_paths.append(res.log_path)
                job.raw_paths.extend(res.raw_paths)
                if not res.ok:
                    job.error = res.extra.get("error")
            job.status = "done" if job.error is None else "error"
        except Exception as e:  # noqa: BLE001
            job.status = "error"
            job.error = str(e)
        finally:
            job.finished_at = time.time()

    threading.Thread(target=_run, daemon=True).start()
    return job, ev


def job_status(job: SimJob) -> dict:
    return {
        "job_id": job.job_id,
        "design": job.design_path,
        "engine": job.engine_id,
        "status": job.status,
        "running": job.status == "running",
        "workdir": job.workdir,
        "log_paths": job.log_paths,
        "raw_paths": job.raw_paths,
        "n_steps": len(job.steps) or None,
        "error": job.error,
        "elapsed_s": (job.finished_at or time.time()) - job.started_at
        if job.started_at else None,
    }


def job_log(job: SimJob) -> tuple[str, dict]:
    """Return (combined_log_text, parsed_summary)."""
    texts = []
    meas = []
    for i, lp in enumerate(job.log_paths):
        if not os.path.isfile(lp):
            continue
        t = open(lp, encoding="utf-8", errors="replace").read()
        texts.append(t if i == 0 else f"=== step {i} ===\n{t}")
        parsed = parse_log(t)
        if job.steps:
            combo = job.steps[i] if i < len(job.steps) else {}
            for m in parsed.meas:
                meas.append({"step": i, **{k: v for k, v in combo.items()},
                             "name": m.name, "value": m.value, "ok": m.ok})
    combined = "\n".join(texts)
    parsed_all = parse_log(combined)
    summ = log_summary(parsed_all)
    if meas:
        summ["meas"] = meas
    return combined, summ
