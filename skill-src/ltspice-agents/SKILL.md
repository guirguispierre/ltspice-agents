---
name: ltspice-agents
description: Simulate and inspect SPICE circuits (netlists and LTspice .asc schematics) with the open-source ltspice-agents package — ngspice-backed, no proprietary tools. Use whenever a task involves circuit simulation, .net/.cir/.sp decks, .asc/.asy files, .meas/.step sweeps, or SPICE waveform data. Skip when the official LTspice MCP server is already available and the task needs real LTspice semantics.
metadata:
  version: "1"
---

# ltspice-agents

Open-source LTspice-style circuit simulation for agents: one CLI + one MCP
server over shared workflows. ngspice is the default engine; a detected
LTspice binary (native or wine) can run real LTspice decks instead.

## Connect only when needed

If `ltspice-*` MCP tools are already registered, go straight to the target —
do not run doctor/setup first. When tools are absent:

1. Diagnose without changing files: `ltspice-agents doctor --json`.
   Check `engines` too — `ngspice` missing means no simulation will run.
2. Preview changes: `ltspice-agents setup --client <id> --dry-run --json`
   (clients: claude_code, claude_desktop, cursor, windsurf, gemini_cli,
   codex, vscode, opencode, zed; devin is manual/org-managed).
3. Apply after approval: `ltspice-agents setup --client <id> --yes`.
   Setup is additive, backs up existing config, and never installs
   runtimes or engines — install ngspice with your package manager.
4. CLI fallback with no MCP at all:
   `ltspice-agents simulate deck.net` prints the same JSON envelope.

## Route the target first

- Deck string, no file yet: `simulate_netlist` (MCP) or
  `ltspice-agents simulate -` (stdin).
- .net/.cir/.sp file: `open_design` → `start_simulation` → poll
  `is_simulation_running` → `get_spice_log` → `get_raw_info` →
  `read_raw_waveforms` / `export_raw_waveforms`.
- .asc schematic: `get_schematic_netlist` first — the result is *derived*
  evidence; check it, then `set_design_content` the .net and simulate.
  .asy symbols need `symbol_dirs` when they aren't beside the .asc.
- Existing .raw file: `get_raw_info`/`read_raw_waveforms` accept a file
  path directly — no job needed.
- Just checking syntax/compatibility: `validate_netlist`
  (`engine="ngspice"` flags LTspice-only cards).

## Golden-path rules

- Prefer netlists. Agents produce plausible-looking but wrongly-wired
  schematics; decks are auditable. Treat .asc as read/inspect unless the
  derived netlist was verified.
- Read reference docs before writing syntax: `list_reference_docs` /
  `get_reference` (SPICE-SYNTAX, MEAS-REFERENCE, SIMULATION-COMMANDS,
  TROUBLESHOOTING-GUIDE, LTSPICE-FILE-FORMATS, RAW-FORMAT).
- Trust numbers, not impressions: quote `get_spice_log` and waveform
  values, with their step index.
- `.meas` FAIL means the trig/targ never occurred — check VAL= vs the
  actual waveform and RISE/FALL counts, not syntax.
- `.step` on ngspice is emulated via per-step runs; `get_raw_info.n_steps`
  and `get_spice_log.meas[]` carry per-step results. Use the ltspice
  engine when a deck needs real LTspice semantics.
- Every result has `evidence`: propagate `limitations`/`unknowns` into
  your answer; `unknown` means examined-but-not-established, not absent.
