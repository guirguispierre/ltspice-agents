# AGENT-GUIDE — using ltspice-agents well

## Golden path

1. Write the netlist to disk (.net/.cir/.sp) or open an existing .asc.
   Prefer netlists: agents produce plausible-looking but wrongly-wired
   schematics; decks are auditable.
2. `open_design <abs path>` (MCP) or `ltspice-agents open <path>` (CLI).
3. `start_simulation` → poll `is_simulation_running` until false
   (CLI `simulate` blocks for you).
4. `get_spice_log` — convergence errors, warnings, `.meas` results.
   Quote values; never eyeball.
5. `get_raw_info` for the signal list, `read_raw_waveforms` for a few
   signals, `export_raw_waveforms` for bulk (>~10k points) into sqlite.
6. Schematics: read LTSPICE-FILE-FORMATS first, then `get_schematic_netlist`
   and check the derived netlist before running it.

## Evidence rules

- Every result carries `evidence.sources` (files/engine) and
  `limitations`/`unknowns`. Propagate them into your answer.
- `unknown` means examined but not established — distinct from absent.
- Derived facts (e.g. a netlisted .asc) are marked `derived`; verify them
  against the file before trusting a sim.

## Engine choice

- `ngspice` (default): open, everywhere, most SPICE syntax.
  `.step` is emulated as per-step runs; LTspice-only models aren't present.
- `ltspice`: detected binary (native or wine) runs real LTspice `-b -Run`.
  Use when the deck needs LTspice semantics/models. When the official ADI
  MCP server is available it's the better path — this engine is a fallback.
- `spice_session` reports what's actually available right now.

## Failure rules

- `.meas` FAIL = the trig/targ never occurred — check levels and edge
  counts against the waveform (see TROUBLESHOOTING-GUIDE).
- Convergence failures: read TROUBLESHOOTING-GUIDE before tuning .options.
- validate_netlist(engine="ngspice") flags LTspice-only cards before a run.
