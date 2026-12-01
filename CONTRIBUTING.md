# Contributing

Thanks for helping improve ltspice-agents. Contributions are welcome through
issues and pull requests.

## Development setup

Requirements: Python 3.10+ and, for simulation tests, ngspice.

```bash
git clone https://github.com/guirguispierre/ltspice-agents.git
cd ltspice-agents
sudo apt-get update && sudo apt-get install -y ngspice  # Debian/Ubuntu
python -m venv .venv
. .venv/bin/activate
pip install -U pip setuptools wheel
pip install -e '.[dev]'
```

On macOS, install ngspice with `brew install ngspice`. On other platforms,
use your package manager or conda-forge.

Agents and AI-assisted contributors should read
`.agents/skills/ltspice-agents-bootstrap/SKILL.md` before editing.

## Validation

Before opening a pull request, run:

```bash
pytest -q
python -m build
twine check dist/*
ltspice-agents validate examples/rc_lowpass.net --engine ngspice
ltspice-agents simulate examples/rc_lowpass.net
```

The simulation commands require ngspice. Tests that need ngspice skip
automatically when it is unavailable, but pull requests changing simulation
behavior should run the full suite with ngspice installed.

## Project conventions

- Keep the CLI and MCP server aligned through `ltspice_agents.workflows`.
- Preserve the `{ok, data|error, evidence}` result contract.
- Add regression tests for bug fixes and parser behavior changes.
- Keep proprietary LTspice support optional; the open ngspice path must remain
  fully usable.
- Do not commit build artifacts, virtual environments, simulation outputs, or
  secrets.

## Pull requests

- Keep changes focused and explain user-visible behavior in the PR body.
- Link related issues and include reproduction details for bugs.
- Update documentation when commands, MCP tools, result fields, or setup
  behavior change.

## Security

Do not report vulnerabilities in public issues. Follow the process in
[SECURITY.md](SECURITY.md).
