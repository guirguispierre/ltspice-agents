"""MCP stdio server exposing the ltspice-agents workflow surface.

Thin adapter over ltspice_agents.workflows — same envelopes, same evidence.
"""

from __future__ import annotations

import json

try:  # mcp < 2
    from mcp.server.fastmcp import FastMCP as _Server
except ModuleNotFoundError:  # mcp >= 2 renamed FastMCP to MCPServer
    from mcp.server.mcpserver import MCPServer as _Server

from . import SERVER_NAME, __version__
from .contracts import ToolError, fail
from .session import get_session
from . import workflows as wf

mcp = _Server(SERVER_NAME)


def _call(fn, *args, **kwargs):
    try:
        return fn(*args, **kwargs)
    except ToolError as e:
        return fail(e)
    except FileNotFoundError as e:
        return fail(str(e), code="not_found")
    except KeyError as e:
        return fail(str(e), code="not_found")
    except Exception as e:  # noqa: BLE001 — never crash the stdio loop
        return fail(str(e), code="internal")


@mcp.tool()
def spice_session() -> dict:
    """Package/engine identity and capability inventory (call first)."""
    return _call(wf.wf_session)


@mcp.tool()
def status() -> dict:
    """Session state: open designs, active design, jobs."""
    return _call(wf.wf_status, get_session())


@mcp.tool()
def open_design(path: str) -> dict:
    """Open a .net/.cir/.sp deck or .asc schematic and make it active."""
    return _call(wf.wf_open_design, get_session(), path)


@mcp.tool()
def get_design_content(path: str | None = None) -> dict:
    """Read a design's content (active design when path omitted)."""
    return _call(wf.wf_get_design_content, get_session(), path)


@mcp.tool()
def set_design_content(path: str, content: str) -> dict:
    """Write/replace a design file (.net, .cir, .asc...) and open it."""
    return _call(wf.wf_set_design_content, get_session(), path, content)


@mcp.tool()
def get_schematic_netlist(path: str | None = None,
                          symbol_dirs: list[str] | None = None) -> dict:
    """Derive a netlist from an .asc schematic (verify before simulating)."""
    return _call(wf.wf_get_schematic_netlist, get_session(), path, symbol_dirs)


@mcp.tool()
def list_open_designs() -> dict:
    """All designs opened this session."""
    return _call(wf.wf_list_open_designs, get_session())


@mcp.tool()
def get_active_design_path() -> dict:
    """The design tools act on by default."""
    return _call(wf.wf_get_active_design_path, get_session())


@mcp.tool()
def set_active_design(path: str) -> dict:
    """Choose which open design subsequent tools target."""
    return _call(wf.wf_set_active_design, get_session(), path)


@mcp.tool()
def start_simulation(path: str | None = None, engine: str | None = None,
                     timeout_s: float = 300.0) -> dict:
    """Submit a simulation job (non-blocking); returns job_id + workdir."""
    return _call(wf.wf_start_simulation, get_session(), path, engine,
                 timeout_s)


@mcp.tool()
def is_simulation_running(job_id: str | None = None) -> dict:
    """Poll a job (latest when job_id omitted)."""
    return _call(wf.wf_is_simulation_running, get_session(), job_id)


@mcp.tool()
def get_spice_log(job_id: str | None = None, raw: bool = False) -> dict:
    """Parsed simulation log: errors, warnings, .meas results, convergence."""
    return _call(wf.wf_get_spice_log, get_session(), job_id, raw)


@mcp.tool()
def get_raw_info(job_or_path: str | None = None) -> dict:
    """Waveform inventory: signals, points, steps, format."""
    return _call(wf.wf_get_raw_info, get_session(), job_or_path)


@mcp.tool()
def read_raw_waveforms(job_or_path: str | None, signals: list[str],
                      step: int = 0, start: float | None = None,
                      stop: float | None = None,
                      max_points: int = 20000, part: str = "auto") -> dict:
    """Waveform values as JSON (downsampled over max_points)."""
    return _call(wf.wf_read_raw_waveforms, get_session(), job_or_path,
                 signals, step, start, stop, max_points, part)


@mcp.tool()
def export_raw_waveforms(job_or_path: str | None, out_path: str,
                        format: str = "sqlite",
                        signals: list[str] | None = None,
                        step: int | None = None) -> dict:
    """Bulk waveform export: sqlite (default), csv, or json."""
    return _call(wf.wf_export_raw_waveforms, get_session(), job_or_path,
                 out_path, format, signals, step)


@mcp.tool()
def list_reference_docs() -> dict:
    """Bundled SPICE/LTspice-format reference docs — read before writing."""
    return _call(wf.wf_list_reference_docs)


@mcp.tool()
def get_reference(doc_id: str) -> dict:
    """One bundled reference doc by id or alias (e.g. 'meas', 'syntax')."""
    return _call(wf.wf_get_reference, doc_id)


@mcp.tool()
def validate_netlist(content: str, engine: str | None = None) -> dict:
    """Static deck check: cards, analyses, params, engine compatibility."""
    return _call(wf.wf_validate_netlist, content, engine)


@mcp.tool()
def simulate_netlist(content: str, engine: str | None = None,
                     timeout_s: float = 120.0, wait: bool = True) -> dict:
    """Validate + run a deck string end-to-end; returns log/meas/raw info."""
    return _call(wf.wf_simulate_netlist, get_session(), content, engine,
                 timeout_s, wait)


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
