import os
import struct
import subprocess

import pytest

from ltspice_agents.rawfile import read_raw


def _ngspice_raw(tmp_path):
    """Produce a real ngspice binary rawfile to parse."""
    if subprocess.run(["which", "ngspice"], capture_output=True).returncode:
        pytest.skip("ngspice not installed")
    deck = tmp_path / "d.net"
    deck.write_text(
        "t\nV1 in 0 5\nR1 in 0 1k\n.tran 0.01m 0.05m\n"
        ".control\nset filetype=binary\nrun\nwrite out.raw all\nquit\n.endc\n.end\n")
    subprocess.run(["ngspice", "-b", "-o", "log", str(deck)],
                   cwd=tmp_path, check=True)
    return tmp_path / "out.raw"


def test_ngspice_binary(tmp_path):
    raw = read_raw(str(_ngspice_raw(tmp_path)))
    assert raw.format == "ngspice-binary"
    assert raw.n_points >= 6
    assert "v(in)" in raw.signal_names
    tr = raw.trace("v(in)")
    assert all(abs(v - 5.0) < 1e-9 for v in tr["re"])
    t = raw.trace("time")["re"]
    assert t[0] == 0 and t[-1] > t[0]


def test_ngspice_ascii(tmp_path):
    if subprocess.run(["which", "ngspice"], capture_output=True).returncode:
        pytest.skip("ngspice not installed")
    deck = tmp_path / "d.net"
    deck.write_text(
        "t\nV1 in 0 5\nR1 in 0 1k\n.op\n"
        ".control\nset filetype=ascii\nrun\nwrite out.raw all\nquit\n.endc\n.end\n")
    subprocess.run(["ngspice", "-b", "-o", "log", str(deck)],
                   cwd=tmp_path, check=True)
    raw = read_raw(str(tmp_path / "out.raw"))
    assert "ascii" in raw.format
    assert raw.trace("v(in)")["re"] == [5.0]


def _write_ltspice_binary(path, n_vars=3, n_points=5):
    """Synthesize an LTspice-layout variable-major binary raw."""
    header = (
        "Title: synth\nDate: x\nPlotname: Transient Analysis\n"
        "Flags: real\nNo. Variables: 3\nNo. Points: 5\n"
        "Offset: 0.0\nVariables:\n"
        "\t0\ttime\ttime\n\t1\tv(a)\tvoltage\n\t2\tv(b)\tvoltage\n"
        "Binary:\n")
    body = b""
    for vi in range(n_vars):
        body += struct.pack("<5d", *[vi + i / 10.0 for i in range(n_points)])
    with open(path, "wb") as f:
        f.write(header.encode())
        f.write(body)


def test_ltspice_variable_major(tmp_path):
    p = tmp_path / "lt.raw"
    _write_ltspice_binary(p)
    raw = read_raw(str(p))
    assert raw.layout == "variable-major"
    assert raw.trace("time")["re"] == [0.0, 0.1, 0.2, 0.3, 0.4]
    assert raw.trace("v(b)")["re"] == [2.0, 2.1, 2.2, 2.3, 2.4]


def test_ltspice_ascii(tmp_path):
    p = tmp_path / "lt.raw"
    p.write_text(
        "Title: x\nPlotname: Transient\nFlags: real\nNo. Variables: 2\n"
        "No. Points: 3\nVariables:\n\t0\ttime\ttime\n\t1\tv(a)\tvoltage\n"
        "Values:\n0\t0\n1\t0.1\n2\t0.2\n0\t5\n1\t5.1\n2\t5.2\n")
    raw = read_raw(str(p))
    assert raw.trace("v(a)")["re"] == [5.0, 5.1, 5.2]
