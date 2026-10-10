# RAW-FORMAT — waveform files

Both producers share an ASCII header: `Title:`, `Date:`, `Plotname:`,
`Flags:`, `No. Variables:`, `No. Points:`, a `Variables:` table
(`index\tname\ttype`), then a data section starting `Binary:` or `Values:`.

## ngspice rawfile

- Binary: after `Binary:`, IEEE-754 little-endian doubles, **point-major** —
  for each point, all variables in header order. Complex plots store two
  doubles (re, im) per variable.
- ASCII: `Values:` then one line per point: `idx v1 v2 ... vn`.

## LTspice .raw

- Binary: after `Binary:`, doubles **variable-major** — all points of var 0
  (time/frequency), then all of var 1, ...; complex values interleave re/im
  pairs inside the variable block.
- ASCII: `Values:` then `idx\tvalue` lines grouped by variable.
- Stepped runs append further data blocks (occasionally with a repeated
  header). Header may add `Offset:`, `Command:`, `Option:`, `Backannotation:`.
- `Flags: fastaccess` indicates the file was written for fast random access;
  layout is still the same per-block scheme.

## Detection

ltspice-agents picks the layout from header clues (`Offset:` line) then
sanity-checks the independent axis (var 0 monotonic). The chosen
`format`/`layout` is reported by get_raw_info — treat an unexpected layout
result as a detection caveat, not a parse failure.

## Export

- `sqlite`: table `signals(step, name, idx, re, im)` + `meta` — the right
  shape for >10k points or per-step joins.
- `csv`: wide table `step,x,<signals...>` for the requested step(s).
- `json`: full nested dump; large for big files.
