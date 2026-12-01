---
name: ltspice-agents-bootstrap
description: Bootstrap, validate, and safely modify the ltspice-agents open-source repository after a fresh clone. Use when working on this repo's CLI, MCP server, SPICE/netlist/schematic handling, packaging, tests, docs, or release readiness.
metadata:
  version: "1"
---

# ltspice-agents repository bootstrap

This repository is a Python package providing the `ltspice-agents` CLI and a
stdio MCP server for SPICE circuit simulation. ngspice is the primary open
simulation engine; proprietary LTspice is optional and is never required for
the core test suite.

## Fresh-clone setup

Ubuntu/Debian:

```bash
sudo apt-get update
sudo apt-get install -y ngspice
python -m venv .venv
. .venv/bin/activate
pip install -U pip setuptools wheel
pip install -e '.[dev]'
```

macOS:

```bash
brew install ngspice python
python -m venv .venv
. .venv/bin/activate
pip install -U pip setuptools wheel
pip install -e '.[dev]'
```

If `sudo` is unavailable, note it and run the tests that do not require
ngspice; simulation tests skip automatically when `ngspice` is not on PATH.
Never vendor or commit an ngspice binary.

## Validation commands

Run from the repository root with the virtualenv active:

```bash
pytest -q
python -m build
twine check dist/*
ltspice-agents doctor --json
ltspice-agents validate examples/rc_lowpass.net --engine ngspice
ltspice-agents simulate examples/rc_lowpass.net
```

Expected baseline on a machine with ngspice: all tests pass, package builds
cleanly, and the example simulation returns `ok: true`. Use a clean worktree
before building; do not commit `dist/`, `.venv/`, `*.egg-info/`, `*.raw`, or
`*.log`.

## Architecture map

- `src/ltspice_agents/cli.py` — argparse CLI; every command emits the shared
  JSON result envelope.
- `src/ltspice_agents/mcp_server.py` — stdio MCP tool surface over the same
  workflows.
- `src/ltspice_agents/workflows.py` — workflow layer shared by CLI and MCP.
- `src/ltspice_agents/netlist.py` — SPICE deck parser/validator and `.step`
  expansion.
- `src/ltspice_agents/schematic.py` and `symbol.py` — `.asc`/`.asy` parsing
  and derived netlisting.
- `src/ltspice_agents/engines/` — engine abstraction plus ngspice and
  optional LTspice binary backends.
- `src/ltspice_agents/rawfile.py` — binary/ASCII waveform reader and export.
- `src/ltspice_agents/setup.py` — additive agent-client MCP registration and
  bundled end-user skill installation.
- `src/ltspice_agents/skill/SKILL.md` — packaged end-user skill; keep it in
  sync when CLI/MCP workflows change.
- `src/ltspice_agents/reference_docs/` — bundled agent-facing SPICE docs.
- `tests/` — pytest suite; simulation tests use temporary workdirs.

## Project guardrails

- Preserve the result contract `{ok, data|error, evidence:{sources,
  limitations, unknowns}}` for every CLI/MCP result.
- Keep CLI and MCP behavior aligned; shared behavior belongs in
  `workflows.py`, not duplicated in frontends.
- Prefer netlists over generated schematics. Treat `.asc`-derived netlists as
  derived evidence and preserve that caveat in user-facing output.
- Use subprocess argument lists; never use `shell=True` for engine execution.
- Never install proprietary LTspice or require it in tests. Detecting a user
  installed binary is allowed.
- Do not write outside explicit output paths, job workdirs, or approved setup
  targets. `setup.py` changes must remain additive and backed up.
- Quote measured values and logs rather than judging simulation correctness
  by visual impression.
- If changing packaging, verify that a built wheel contains both
  `reference_docs/*.md` and `skill/SKILL.md`.

## Common changes and where to test them

| Change | Focused validation |
| --- | --- |
| Parser/netlist behavior | `pytest tests/test_netlist.py -q` |
| Schematic/symbol behavior | `pytest tests/test_schematic.py -q` |
| Raw waveform behavior | `pytest tests/test_rawfile.py -q` |
| MCP tool surface | `pytest tests/test_mcp.py -q` |
| Engine or simulation behavior | `pytest tests/test_simulate.py -q` |
| CLI envelope or command behavior | `pytest tests/test_cli.py -q` |
| Package metadata/data files | `python -m build && twine check dist/*` |

## Git and release expectations

Keep changes focused and include regression tests for parser, waveform, or
workflow fixes. Update docs when command behavior or MCP tools change. For
release work, update `CHANGELOG.md`, keep semantic-versioned package versions
in `pyproject.toml`, and never commit tokens or PyPI credentials.
