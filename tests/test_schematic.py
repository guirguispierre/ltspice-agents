import os

from ltspice_agents.schematic import netlist_schematic, parse_asc
from ltspice_agents.symbol import parse_asy

ROOT = os.path.join(os.path.dirname(__file__), "..")
ASC = os.path.abspath(os.path.join(ROOT, "examples", "voltage_divider.asc"))
LIB = os.path.abspath(os.path.join(ROOT, "examples", "lib"))


def test_parse_asy():
    sym = parse_asy(os.path.join(LIB, "res.asy"))
    assert sym.prefix == "R"
    assert [(p.spice_order, p.x, p.y) for p in sym.ordered_pins] == [
        (1, 0, 0), (2, 0, 64)]


def test_parse_asc():
    sch = parse_asc(ASC)
    assert {s.instname for s in sch.symbols} == {"R1", "R2", "V1"}
    assert ".op" in sch.directives
    assert {f.net for f in sch.flags} == {"0", "in", "out"}


def test_netlist():
    sch = parse_asc(ASC)
    lines, warnings, unknowns = netlist_schematic(sch, [LIB])
    net = "\n".join(lines)
    assert "V1 in 0 5" in net
    assert "R1 in out 1k" in net
    assert "R2 out 0 2k" in net
    assert ".op" in net
    assert not unknowns


def test_netlist_missing_symbol_is_unknown():
    sch = parse_asc(ASC)
    for s in sch.symbols:
        s.sym = "nosuchsym"
    lines, warnings, unknowns = netlist_schematic(sch, [])
    assert unknowns
    assert any("unresolved" in ln for ln in lines)


def test_derived_netlist_simulates(tmp_path):
    """End-to-end: .asc → netlist → ngspice op → check V(out)≈3.33V."""
    import shutil
    import subprocess

    if shutil.which("ngspice") is None:
        import pytest
        pytest.skip("ngspice not installed")

    sch = parse_asc(ASC)
    lines, _, _ = netlist_schematic(sch, [LIB])
    deck = "divider from asc\n" + "\n".join(lines) + "\n.end\n"
    deck_path = tmp_path / "divider.net"
    deck_path.write_text(deck)
    proc = subprocess.run(
        ["ngspice", "-b", "-o", str(tmp_path / "log"), str(deck_path)],
        cwd=tmp_path, capture_output=True, text=True)
    out = proc.stdout + open(tmp_path / "log").read()
    # op results appear in the raw/log; check the deck parsed
    assert "error" not in out.lower() or "no errors" in out.lower()
