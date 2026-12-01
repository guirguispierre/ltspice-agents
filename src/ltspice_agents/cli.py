"""ltspice-agents CLI — the same workflows as the MCP server, on stdout.

Every command prints the shared envelope as JSON (pure JSON — logs and
progress go to stderr).
"""

from __future__ import annotations

import argparse
import json
import os
import sys

from . import __version__, PACKAGE_NAME
from .contracts import ToolError, fail, ok
from .engines import discover_engines
from .session import Session
from . import workflows as wf


def _emit(result: dict) -> int:
    json.dump(result, sys.stdout, indent=2)
    sys.stdout.write("\n")
    return 0 if result.get("ok") else 1


def _read_text(path_or_dash: str) -> str:
    if path_or_dash == "-":
        return sys.stdin.read()
    return open(path_or_dash, encoding="utf-8", errors="replace").read()


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="ltspice-agents",
        description="LTspice-style circuit simulation for agents: "
                    "one CLI + MCP server over open engines.")
    p.add_argument("--version", action="version",
                   version=f"{PACKAGE_NAME} {__version__}")
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("mcp", help="run the MCP stdio server")
    sub.add_parser("status", help="session state")
    sub.add_parser("engines", help="list detected simulation engines")
    sub.add_parser("session", help="package + engine identity")

    o = sub.add_parser("open", help="open a design (.net/.cir/.sp/.asc)")
    o.add_argument("path")

    c = sub.add_parser("content", help="print design content")
    c.add_argument("path", nargs="?", default=None)

    w = sub.add_parser("write", help="write deck/schematic content to a file")
    w.add_argument("path")
    w.add_argument("content", nargs="?", default="-",
                   help="file to read, or '-' for stdin (default)")

    n = sub.add_parser("netlist", help="derive netlist from .asc schematic")
    n.add_argument("path")
    n.add_argument("--symbol-dir", action="append", default=[])

    v = sub.add_parser("validate", help="validate a netlist (no sim)")
    v.add_argument("path", help="deck path, or '-' for stdin")
    v.add_argument("--engine", default=None)

    s = sub.add_parser("simulate", help="validate + run a deck end-to-end")
    s.add_argument("path", help="deck path, or '-' for stdin")
    s.add_argument("--engine", default=None)
    s.add_argument("--timeout", type=float, default=300.0)

    lo = sub.add_parser("log", help="parsed log of a .log file or job dir")
    lo.add_argument("path")
    lo.add_argument("--raw", action="store_true")

    sig = sub.add_parser("signals", help="rawfile signal inventory")
    sig.add_argument("path")

    wv = sub.add_parser("waveforms", help="read waveform values as JSON")
    wv.add_argument("path")
    wv.add_argument("--signals", required=True,
                    help="comma-separated signal names")
    wv.add_argument("--step", type=int, default=0)
    wv.add_argument("--start", type=float, default=None)
    wv.add_argument("--stop", type=float, default=None)
    wv.add_argument("--max-points", type=int, default=20000)
    wv.add_argument("--part", default="auto",
                    choices=["auto", "both", "re", "im", "mag", "phase"])

    ex = sub.add_parser("export", help="export waveforms to sqlite/csv/json")
    ex.add_argument("path")
    ex.add_argument("--out", required=True)
    ex.add_argument("--format", default="sqlite",
                    choices=["sqlite", "csv", "json"])
    ex.add_argument("--signals", default=None)
    ex.add_argument("--step", type=int, default=None)

    sub.add_parser("docs", help="list bundled reference docs")
    d = sub.add_parser("doc", help="print a bundled reference doc")
    d.add_argument("id")

    doc = sub.add_parser("doctor", help="inspect engine + client registrations")
    doc.add_argument("--client", default=None)
    doc.add_argument("--json", action="store_true",
                     help="print JSON (default output format)")

    st = sub.add_parser("setup", help="register MCP with agents (additive)")
    st.add_argument("--client", action="append", default=[],
                    help="client id (repeatable); default: detected ones")
    st.add_argument("--dry-run", action="store_true",
                    help="show planned changes only")
    st.add_argument("--yes", action="store_true",
                    help="apply without prompting")
    st.add_argument("--skill", default="true",
                    help="install bundled skill (true/false)")
    st.add_argument("--json", action="store_true",
                    help="print JSON (default output format)")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    sess = Session()

    try:
        if args.cmd == "mcp":
            from .mcp_server import main as mcp_main
            mcp_main()
            return 0
        if args.cmd == "session":
            return _emit(wf.wf_session())
        if args.cmd == "status":
            return _emit(wf.wf_status(sess))
        if args.cmd == "engines":
            return _emit(ok({"engines": [
                {"id": e.id, "name": e.name, "available": e.available,
                 "path": e.path, "version": e.version,
                 "supports": e.supports, "reason": e.reason}
                for e in discover_engines()]}))
        if args.cmd == "open":
            return _emit(wf.wf_open_design(sess, args.path))
        if args.cmd == "content":
            return _emit(wf.wf_get_design_content(sess, args.path))
        if args.cmd == "write":
            return _emit(wf.wf_set_design_content(
                sess, args.path, _read_text(args.content)))
        if args.cmd == "netlist":
            return _emit(wf.wf_get_schematic_netlist(
                sess, args.path, args.symbol_dir))
        if args.cmd == "validate":
            return _emit(wf.wf_validate_netlist(
                _read_text(args.path), engine=args.engine))
        if args.cmd == "simulate":
            content = _read_text(args.path)
            return _emit(wf.wf_simulate_netlist(
                sess, content, engine=args.engine,
                timeout_s=args.timeout))
        if args.cmd == "log":
            from .spice_log import parse_log, summary as log_summary
            text = open(args.path, encoding="utf-8",
                        errors="replace").read()
            out = {"path": args.path, "parsed": log_summary(parse_log(text))}
            if args.raw:
                out["log"] = text
            return _emit({"ok": True, "data": out, "evidence": {
                "sources": [{"kind": "file", "path": args.path}],
                "limitations": [], "unknowns": []}})
        if args.cmd == "signals":
            return _emit(wf.wf_get_raw_info(sess, args.path))
        if args.cmd == "waveforms":
            return _emit(wf.wf_read_raw_waveforms(
                sess, args.path, args.signals.split(","), args.step,
                args.start, args.stop, args.max_points, args.part))
        if args.cmd == "export":
            sigs = args.signals.split(",") if args.signals else None
            return _emit(wf.wf_export_raw_waveforms(
                sess, args.path, args.out, args.format, sigs, args.step))
        if args.cmd == "docs":
            return _emit(wf.wf_list_reference_docs())
        if args.cmd == "doc":
            return _emit(wf.wf_get_reference(args.id))
        if args.cmd == "doctor":
            from .setup import doctor
            rep = doctor(args.client)
            rep["engines"] = [
                {"id": e.id, "available": e.available, "path": e.path,
                 "version": e.version, "reason": e.reason}
                for e in discover_engines()]
            return _emit({"ok": True, "data": rep,
                          "evidence": {"sources": [], "limitations": [],
                                       "unknowns": []}})
        if args.cmd == "setup":
            from .setup import (apply_setup, doctor, plan_setup,
                                _clients)
            clients = args.client
            if not clients:
                # default: clients whose config file already exists
                clients = [r["client"] for r in doctor()["clients"]
                           if r["kind"] != "manual" and r["config"]
                           and os.path.isfile(r["config"])]
            skill = str(args.skill).lower() not in ("false", "0", "no")
            plan = plan_setup(clients, install_skill=skill)
            if args.dry_run or not args.yes:
                result = {"plan": plan, "applied": False,
                          "hint": "re-run with --yes to apply"}
                if not args.yes and not args.dry_run \
                        and sys.stdin.isatty():
                    print(json.dumps(plan, indent=2), file=sys.stderr)
                    if input("Apply these changes? [y/N] ").lower() == "y":
                        applied = apply_setup(clients, install_skill=skill)
                        result = {"applied": applied}
                return _emit({"ok": True, "data": result,
                              "evidence": {"sources": [],
                                           "limitations": [],
                                           "unknowns": []}})
            applied = apply_setup(clients, install_skill=skill)
            return _emit({"ok": True, "data": {"applied": applied},
                          "evidence": {"sources": [], "limitations": [],
                                       "unknowns": []}})
    except ToolError as e:
        return _emit(fail(e))
    except FileNotFoundError as e:
        return _emit(fail(str(e), code="not_found"))
    except Exception as e:  # noqa: BLE001
        return _emit(fail(str(e), code="internal"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
