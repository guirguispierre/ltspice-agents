"""Application workflows shared by the CLI and MCP adapters.

Every function returns the common envelope (contracts.ok / contracts.fail)
so CLI JSON and MCP results carry identical evidence semantics.
"""

from __future__ import annotations

import os
import sqlite3

from . import __version__, PACKAGE_NAME
from .contracts import Evidence, ToolError, ok
from .docs import get_doc, list_docs
from .engines import discover_engines, get_engine
from .netlist import parse_netlist
from .rawfile import read_raw, info as raw_info
from .schematic import netlist_schematic, parse_asc, summarize
from .session import Session
from .simulate import job_log, job_status, start_simulation

DEFAULT_MAX_POINTS = 20_000


def wf_session() -> dict:
    """Identity, engine inventory, and tool availability."""
    engines = discover_engines()
    any_engine = any(e.available for e in engines)
    ev = Evidence()
    if not any_engine:
        ev.unknown("no simulation engine available — install ngspice "
                   "or point LTSPICE_AGENTS_LSPICE at an LTspice binary")
    return ok({
        "package": PACKAGE_NAME,
        "version": __version__,
        "server": "ltspice-agents",
        "engines": [
            {"id": e.id, "name": e.name, "available": e.available,
             "path": e.path, "version": e.version, "supports": e.supports,
             "reason": e.reason} for e in engines
        ],
        "default_engine": next((e.id for e in engines if e.available), None),
    }, ev)


def wf_status(sess: Session) -> dict:
    return ok({
        "active_design": sess.active,
        "open_designs": [
            {"path": d.path, "kind": d.kind} for d in sess.designs.values()
        ],
        "jobs": [job_status(j) for j in sess.jobs.values()],
        "workdir_root": sess.workdir_root,
    })


def wf_open_design(sess: Session, path: str) -> dict:
    ev = Evidence()
    d = sess.open_design(path)
    ev.source("file", path=d.path)
    data = {"path": d.path, "kind": d.kind, "active": True}
    if d.kind == "netlist":
        parsed = parse_netlist(open(d.path, encoding="utf-8",
                                    errors="replace").read())
        data["title"] = parsed.title
        data["analyses"] = [c.raw.strip() for c in parsed.analyses]
        data["n_elements"] = len(parsed.elements)
        data["errors"] = parsed.errors
        data["warnings"] = parsed.warnings
    elif d.kind == "schematic":
        sch = parse_asc(d.path)
        data["schematic"] = summarize(sch)
        ev.limitation(".asc is treated as read/inspect; write .net decks "
                      "for simulation, or verify get_schematic_netlist "
                      "output first")
    else:
        ev.limitation("unrecognized file type — registered but not parsed")
    return ok(data, ev)


def wf_get_design_content(sess: Session, path: str | None) -> dict:
    p = path or sess.active
    if not p:
        raise ToolError("no_design", "no open design")
    content = open(p, encoding="utf-8", errors="replace").read()
    ev = Evidence()
    ev.source("file", path=p)
    return ok({"path": p, "content": content}, ev)


def wf_set_design_content(sess: Session, path: str, content: str) -> dict:
    ev = Evidence()
    d = sess.set_design_content(path, content)
    ev.source("file", path=d.path)
    data = {"path": d.path, "kind": d.kind, "written": len(content)}
    if d.kind == "netlist":
        parsed = parse_netlist(content)
        data["errors"] = parsed.errors
        data["warnings"] = parsed.warnings
    return ok(data, ev)


def wf_get_schematic_netlist(sess: Session, path: str | None,
                             symbol_dirs: list[str] | None = None) -> dict:
    p = path or sess.active
    if not p:
        raise ToolError("no_design", "no open design")
    sch = parse_asc(p)
    dirs = [os.path.dirname(p)] + (symbol_dirs or [])
    lines, warnings, unknowns = netlist_schematic(sch, dirs)
    ev = Evidence()
    ev.source("file", path=p)
    ev.source("derived", method="wire-union + .asy pin geometry")
    for w in warnings:
        ev.limitation(w)
    for u in unknowns:
        ev.unknown(u)
    if unknowns:
        ev.limitation("unresolved symbols were emitted as comments — the "
                      "netlist is NOT complete")
    return ok({
        "path": p,
        "netlist": "\n".join(lines),
        "n_lines": len(lines),
        "warnings": warnings,
    }, ev)


def wf_list_open_designs(sess: Session) -> dict:
    return ok({"designs": [{"path": d.path, "kind": d.kind}
                           for d in sess.designs.values()],
               "active": sess.active})


def wf_get_active_design_path(sess: Session) -> dict:
    return ok({"path": sess.active})


def wf_set_active_design(sess: Session, path: str) -> dict:
    ap = os.path.abspath(os.path.expanduser(path))
    if ap not in sess.designs:
        raise ToolError("not_open", f"{ap} is not open — open_design first")
    sess.active = ap
    return ok({"active": ap})


def wf_start_simulation(sess: Session, path: str | None,
                        engine: str | None, timeout_s: float) -> dict:
    job, ev = start_simulation(sess, path, engine, timeout_s)
    ev.source("file", path=job.design_path)
    return ok({"job": job_status(job)}, ev)


def _find_job(sess: Session, job_or_path: str | None):
    if job_or_path and job_or_path in sess.jobs:
        return sess.jobs[job_or_path]
    if job_or_path is None and sess.jobs:
        return list(sess.jobs.values())[-1]
    return None


def wf_is_simulation_running(sess: Session, job_id: str | None) -> dict:
    job = _find_job(sess, job_id)
    if job is None:
        raise ToolError("no_job", "no such simulation job")
    return ok({"job_id": job.job_id, "running": job.status == "running",
               "status": job_status(job)})


def wf_get_spice_log(sess: Session, job_id: str | None,
                     raw: bool = False) -> dict:
    job = _find_job(sess, job_id)
    if job is None:
        raise ToolError("no_job", "no such simulation job")
    if job.status == "running":
        return ok({"job_id": job.job_id, "status": "running",
                   "hint": "still running — poll again"})
    text, summ = job_log(job)
    ev = Evidence()
    ev.source("files", paths=job.log_paths)
    data = {"job_id": job.job_id, "status": job.status, "parsed": summ}
    if raw:
        data["log"] = text[-200_000:]
        if len(text) > 200_000:
            ev.limitation("log truncated to last 200k characters")
    return ok(data, ev)


def _resolve_raw(sess: Session, job_or_path: str | None, step: int):
    """Return (RawFile, within_file_step, job) for a job_id or raw path.

    Multi-step jobs produce one rawfile per step — `step` picks the file and
    the block inside is index 0. A single rawfile with internal step blocks
    uses `step` as the block index.
    """
    job = _find_job(sess, job_or_path)
    if job is not None:
        raws = sorted(job.raw_paths)
        if not raws:
            raise ToolError("no_raw", "job produced no raw files")
        pick = raws[min(step, len(raws) - 1)]
        return read_raw(pick), 0 if len(raws) > 1 else step, job
    if job_or_path and os.path.isfile(job_or_path):
        return read_raw(job_or_path), step, None
    raise ToolError("no_raw", "no raw file — pass a job_id or raw path")


def wf_get_raw_info(sess: Session, job_or_path: str | None) -> dict:
    raw, _, job = _resolve_raw(sess, job_or_path, 0)
    ev = Evidence()
    ev.source("file", path=raw.path)
    if job is not None and job.steps:
        raw.n_steps = len(job.steps)
    d = raw_info(raw)
    if job is not None and job.steps:
        d["steps"] = job.steps
    return ok(d, ev)


def wf_read_raw_waveforms(sess: Session, job_or_path: str | None,
                         signals: list[str], step: int = 0,
                         start: float | None = None, stop: float | None = None,
                         max_points: int = DEFAULT_MAX_POINTS,
                         part: str = "auto") -> dict:
    raw, istep, job = _resolve_raw(sess, job_or_path, step)
    ev = Evidence()
    ev.source("file", path=raw.path)

    data = {"format": raw.format, "step": step,
            "n_steps": job and len(job.steps) or raw.n_steps,
            "signals": {}}

    axis_name = raw.signals[0].name if raw.signals else None
    axis = None
    if axis_name:
        try:
            axis = raw.trace(axis_name, istep).get("re")
        except KeyError:
            axis = None

    for name in signals:
        try:
            tr = raw.trace(name, istep)
        except KeyError as e:
            data["signals"][name] = {"error": str(e)}
            continue
        xs, re_v, im_v = axis, tr["re"], tr.get("im")
        n = len(re_v)
        i0, i1 = 0, n
        if axis is not None and (start is not None or stop is not None):
            lo = start if start is not None else axis[0]
            hi = stop if stop is not None else axis[-1]
            i0 = max(0, min(n, next((i for i, x in enumerate(axis)
                                     if x >= lo), n)))
            i1 = max(i0, min(n, next((i for i, x in enumerate(axis)
                                      if x > hi), n)))
        re_v = re_v[i0:i1]
        im_v = im_v[i0:i1] if im_v else None
        xs_s = axis[i0:i1] if axis else None
        stride = 1
        if len(re_v) > max_points:
            stride = (len(re_v) + max_points - 1) // max_points
            ev.limitation(
                f"{name}: downsampled {len(re_v)}→{len(re_v) // stride} "
                f"points (max_points={max_points}); use "
                "export_raw_waveforms for full data")
        sig = {"n_points": len(re_v) // stride or 0,
               "x": xs_s[::stride] if xs_s else None,
               "x_name": axis_name}
        if im_v is not None and part in ("auto", "both"):
            sig["re"] = re_v[::stride]
            sig["im"] = im_v[::stride]
        elif im_v is not None and part == "mag":
            sig["values"] = [(r * r + i * i) ** 0.5
                             for r, i in zip(re_v[::stride], im_v[::stride])]
        elif im_v is not None and part == "phase":
            import math
            sig["values"] = [math.degrees(math.atan2(i, r))
                             for r, i in zip(re_v[::stride], im_v[::stride])]
        elif im_v is not None and part == "im":
            sig["values"] = im_v[::stride]
        else:
            sig["values"] = re_v[::stride]
        data["signals"][name] = sig
    return ok(data, ev)


def wf_export_raw_waveforms(sess: Session, job_or_path: str | None,
                           out_path: str, fmt: str = "sqlite",
                           signals: list[str] | None = None,
                           step: int | None = None) -> dict:
    raw, istep, job = _resolve_raw(sess, job_or_path, step or 0)
    ev = Evidence()
    ev.source("file", path=raw.path)
    names = signals or raw.signal_names
    names = [n for n in names if n in raw.signal_names]
    multi = job is not None and len(job.raw_paths) > 1
    if multi:
        steps = [istep]  # each file holds exactly one step
    else:
        steps = range(raw.n_steps) if step is None else [istep]
    out = os.path.abspath(os.path.expanduser(out_path))
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)

    if fmt == "sqlite":
        if os.path.exists(out):
            os.remove(out)
        con = sqlite3.connect(out)
        cur = con.cursor()
        cur.execute("CREATE TABLE meta (k TEXT PRIMARY KEY, v TEXT)")
        cur.executemany(
            "INSERT INTO meta VALUES (?, ?)",
            [("path", raw.path), ("plotname", raw.plotname),
             ("format", raw.format)])
        cur.execute("CREATE TABLE signals "
                    "(step INT, name TEXT, idx INT, re REAL, im REAL)")
        rows = []
        for s in steps:
            for n in names:
                tr = raw.trace(n, s)
                re_v, im_v = tr["re"], tr.get("im")
                for i, v in enumerate(re_v):
                    rows.append((s, n, i, v, im_v[i] if im_v else None))
        cur.executemany("INSERT INTO signals VALUES (?, ?, ?, ?, ?)", rows)
        con.commit()
        con.close()
    elif fmt == "csv":
        import csv
        s = step or 0
        axis = raw.trace(raw.signals[0].name, s)["re"]
        with open(out, "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["step", "x"] + names)
            for s in steps:
                cols = [raw.trace(n, s)["re"] for n in names]
                for i in range(len(axis)):
                    w.writerow([s, axis[i]] + [c[i] for c in cols])
    elif fmt == "json":
        import json
        payload = {"meta": raw_info(raw), "steps": {}}
        for s in steps:
            payload["steps"][str(s)] = {
                n: raw.trace(n, s) for n in names}
        with open(out, "w") as f:
            json.dump(payload, f)
    else:
        raise ToolError("bad_format", f"unsupported export format {fmt!r} — "
                        "sqlite | csv | json")

    return ok({"out_path": out, "format": fmt,
               "n_signals": len(names), "bytes": os.path.getsize(out)}, ev)


def wf_list_reference_docs() -> dict:
    return ok({"docs": list_docs()})


def wf_get_reference(doc_id: str) -> dict:
    ev = Evidence()
    try:
        text = get_doc(doc_id)
    except KeyError as e:
        raise ToolError("no_doc", str(e))
    ev.source("bundled", doc=doc_id)
    return ok({"id": doc_id, "content": text}, ev)


def wf_validate_netlist(content: str, engine: str | None = None) -> dict:
    parsed = parse_netlist(content, engine=engine)
    ev = Evidence()
    ev.source("derived", method="static parse (no simulation)")
    return ok({
        "valid": not parsed.errors,
        "title": parsed.title,
        "analyses": [c.raw.strip() for c in parsed.analyses],
        "meas": [c.raw.strip() for c in parsed.meas],
        "steps": [c.raw.strip() for c in parsed.steps],
        "params": parsed.params,
        "includes": [p for _, p in parsed.includes],
        "subckts": list(parsed.subckts),
        "n_elements": len(parsed.elements),
        "errors": parsed.errors,
        "warnings": parsed.warnings,
    }, ev)


def wf_simulate_netlist(sess: Session, content: str, engine: str | None,
                        timeout_s: float = 120.0,
                        wait: bool = True) -> dict:
    """One-shot workflow: validate → write deck → run → log + meas + raw info."""
    ev = Evidence()
    check = wf_validate_netlist(content, engine=engine)["data"]
    if check["errors"]:
        return ok({"ran": False, "validation": check}, ev)
    import tempfile
    deck = os.path.join(sess.workdir_root, "adhoc.net")
    sess.set_design_content(deck, content)
    job, sev = start_simulation(sess, deck, engine, timeout_s)
    ev.sources.extend(sev.sources)
    ev.limitations.extend(sev.limitations)
    if wait:
        while job.status == "running":
            import time
            time.sleep(0.05)
    data = {"ran": True, "job": job_status(job), "validation": check}
    if job.status != "running":
        _, summ = job_log(job)
        data["log"] = summ
        if job.raw_paths:
            try:
                data["raw"] = raw_info(read_raw(job.raw_paths[0]))
            except Exception as e:
                ev.unknown(f"raw parse failed: {e}")
    return ok(data, ev)
