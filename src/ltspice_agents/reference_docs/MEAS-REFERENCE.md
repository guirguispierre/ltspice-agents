# MEAS-REFERENCE — .meas/.measure statements

`.meas` runs post-simulation measurements and prints results to the log —
which is where ltspice-agents reads them back (get_spice_log → parsed.meas).

## Forms

```
.meas <type> <name> <expr>                      ; expression of signals
.meas <type> <name> FIND v(n) AT=t
.meas <type> <name> FIND v(n) WHEN v(m)=x [RISE|FALL|CROSS=n]
.meas <type> <name> TRIG <trig> TARG <targ>
.meas <type> <name> AVG|MIN|MAX|PP|RMS|INTEG v(n) [FROM=a TO=b]
.meas <type> <name> PARAM <expr>
```

`<type>` binds the measurement to an analysis: `tran ac dc op noise tf`.
A `.meas tran` only produces a result when a .tran ran.

## TRIG/TARG

```
.meas tran tpd TRIG v(in) VAL=2.5 RISE=1 TARG v(out) VAL=2.5 RISE=1
```

- `TRIG` fires when the signal crosses `VAL=` (or equals another node:
  `v(x)`), on the `RISE=n`th rising edge, `FALL=n`th falling edge, or
  `CROSS=n`th crossing either way.
- `TARG` stops the measurement the same way.
- Result = time difference between targ and trig events.

## Expressions

`v(node)`, `i(dev)`, `p(v1)`/`par('expr')`, functions per SPICE-SYNTAX.
`(a,b)` range limits: `AVG v(out) FROM=1m TO=2m`.

## Reading results

- Log line: `name = value at= t` (plus targ=/trig= for edge meas).
- FAIL means the trig or targ condition never occurred — check `RISE`/
  `FALL` counts, `VAL=` level vs. the waveform, and the time range.
  It is NOT a syntax error.
- On ngspice, `.meas` requires the analysis to actually run — with
  ltspice-agents' default .control wrapper it runs once, at `run`.

## Stepped runs

Under `.step` each step re-runs .meas; get_spice_log reports a per-step
table (`step` + param values + name + value).
