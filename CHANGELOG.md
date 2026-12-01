# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.0] - 2026-12-01

### Added

- Initial open-source release.
- `ltspice-agents` CLI with validation, simulation, schematic netlisting,
  log, waveform, export, documentation, doctor, and setup commands.
- Stdio MCP server exposing shared circuit-simulation workflows to agents.
- ngspice backend with deterministic batch execution, `.meas` parsing, and
  `.step` expansion.
- Optional detection of user-installed LTspice binaries.
- LTspice `.asc`/`.asy` parsing and derived netlisting.
- Binary and ASCII raw-waveform reading plus SQLite/CSV/JSON export.
- Bundled agent skill and reference documentation.
- Repository bootstrap skill for coding agents in `.agents/skills`.
