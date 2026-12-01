import json
import os
import shutil
import subprocess
import sys

import pytest

FIXTURES = os.path.join(os.path.dirname(__file__), "fixtures")
ROOT = os.path.join(os.path.dirname(__file__), "..")
HAS_NGSPICE = shutil.which("ngspice") is not None


def _cli(*args, stdin=None):
    env = dict(os.environ)
    env["PYTHONPATH"] = os.path.abspath(os.path.join(ROOT, "src"))
    p = subprocess.run(
        [sys.executable, "-m", "ltspice_agents.cli", *args],
        capture_output=True, text=True, env=env, input=stdin)
    return p


def test_validate_stdin():
    p = _cli("validate", "-",
             stdin="t\nV1 a 0 5\nR1 a 0 1k\n.op\n.end\n")
    assert p.returncode == 0
    d = json.loads(p.stdout)
    assert d["ok"] and d["data"]["valid"]


def test_validate_missing_end():
    p = _cli("validate", "-", stdin="t\nR1 a b 1k\n")
    d = json.loads(p.stdout)
    assert not d["data"]["valid"]
    assert d["data"]["errors"][0]["code"] == "missing_end"


@pytest.mark.skipif(not HAS_NGSPICE, reason="ngspice not installed")
def test_simulate_cli(tmp_path):
    p = _cli("simulate", os.path.join(FIXTURES, "rc.net"))
    assert p.returncode == 0, p.stderr + p.stdout
    d = json.loads(p.stdout)
    assert d["data"]["ran"]
    meas = {m["name"]: m for m in d["data"]["log"]["meas"]}
    assert abs(meas["max_out"]["value"] - 5) < 0.1


@pytest.mark.skipif(not HAS_NGSPICE, reason="ngspice not installed")
def test_signals_and_waveforms_cli(tmp_path):
    deck = tmp_path / "d.net"
    deck.write_text(
        "t\nV1 in 0 5\nR1 in 0 1k\n.op\n"
        ".control\nset filetype=binary\nrun\nwrite sim.raw all\nquit\n.endc\n.end\n")
    subprocess.run(["ngspice", "-b", "-o", "log", str(deck)],
                   cwd=tmp_path, check=True)
    p = _cli("signals", str(tmp_path / "sim.raw"))
    names = [s["name"] for s in json.loads(p.stdout)["data"]["signals"]]
    assert "v(in)" in names
    p = _cli("waveforms", str(tmp_path / "sim.raw"), "--signals", "v(in)")
    d = json.loads(p.stdout)
    assert d["data"]["signals"]["v(in)"]["values"] == [5.0]


def test_docs_and_doc():
    p = _cli("docs")
    ids = [d["id"] for d in json.loads(p.stdout)["data"]["docs"]]
    assert "MEAS-REFERENCE" in ids
    p = _cli("doc", "meas")
    assert "TRIG" in json.loads(p.stdout)["data"]["content"]


def test_doctor():
    p = _cli("doctor", "--json")
    d = json.loads(p.stdout)
    assert d["ok"] and "engines" in d["data"]


def test_setup_dry_run(tmp_path, monkeypatch=None):
    home = tmp_path / "home"
    (home / ".cursor").mkdir(parents=True)
    (home / ".cursor" / "mcp.json").write_text("{}")
    env = dict(os.environ, HOME=str(home),
               PYTHONPATH=os.path.abspath(os.path.join(ROOT, "src")))
    p = subprocess.run(
        [sys.executable, "-m", "ltspice_agents.cli", "setup",
         "--client", "cursor", "--dry-run", "--json"],
        capture_output=True, text=True, env=env)
    plan = json.loads(p.stdout)["data"]["plan"]
    assert any(a["action"] == "write-mcp-entry" for a in plan)

    p = subprocess.run(
        [sys.executable, "-m", "ltspice_agents.cli", "setup",
         "--client", "cursor", "--yes"],
        capture_output=True, text=True, env=env)
    cfg = json.loads((home / ".cursor" / "mcp.json").read_text())
    assert cfg["mcpServers"]["ltspice-agents"]["command"] == "ltspice-agents"
