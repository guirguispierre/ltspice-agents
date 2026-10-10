"""MCP surface smoke: the same workflow functions FastMCP wraps."""

import os

import pytest

from ltspice_agents import mcp_server


def test_tool_functions_exist():
    for name in ("spice_session", "status", "open_design",
                 "get_design_content", "set_design_content",
                 "get_schematic_netlist", "list_open_designs",
                 "get_active_design_path", "set_active_design",
                 "start_simulation", "is_simulation_running",
                 "get_spice_log", "get_raw_info", "read_raw_waveforms",
                 "export_raw_waveforms", "list_reference_docs",
                 "get_reference", "validate_netlist", "simulate_netlist"):
        assert name in dir(mcp_server), name


def test_spice_session_envelope():
    r = mcp_server.spice_session()
    assert r["ok"]
    assert r["data"]["package"] == "ltspice-agents"
    assert "ngspice" in [e["id"] for e in r["data"]["engines"]]


def test_reference_doc_via_tool():
    r = mcp_server.get_reference("meas")
    assert r["ok"] and "TRIG" in r["data"]["content"]
    r = mcp_server.get_reference("nosuchdoc")
    assert not r["ok"] and r["error"]["code"] == "no_doc"


def test_validate_via_tool():
    r = mcp_server.validate_netlist("t\nV1 a 0 5\nR1 a 0 1k\n.op\n.end\n")
    assert r["ok"] and r["data"]["valid"]
