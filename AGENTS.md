# Agent instructions

Read `.agents/skills/ltspice-agents-bootstrap/SKILL.md` before editing this repository. It contains the bootstrap commands, validation workflow, architecture map, and project-specific guardrails.

Minimum useful bootstrap on a fresh Debian/Ubuntu clone:

```bash
sudo apt-get update && sudo apt-get install -y ngspice
python -m venv .venv
. .venv/bin/activate
pip install -U pip setuptools wheel
pip install -e '.[dev]'
pytest -q
```

Do not commit virtual environments, simulation output (`*.raw`, `*.log`), build artifacts, or secrets.
