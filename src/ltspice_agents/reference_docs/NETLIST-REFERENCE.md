# NETLIST-REFERENCE — structure, subcircuits, libraries

## .subckt / .ends

```
.subckt divider in out ref
R1 in out 1k
R2 out ref 1k
.ends divider

X1 vin vout 0 divider
```

X-instance node order maps positionally onto the .subckt pin list.
LTspice `.asc` schematics call subcircuits via `SpiceModel` attrs.

## .model

`.model name TYPE (params)` — e.g.:
```
.model Dsil D(Is=1e-12 Rs=0.3)
.model nmos1 NMOS(Vto=0.7 Kp=50u)
.model sw1 SW(Ron=1 Roff=1Meg Vt=2.5 Vh=0.5)
```
Types: D NMOS PMOS NPN PNP NJF PJF SW CSW R C L VSWITCH ...

## .lib / .include

- `.inc file.sp` inlines a file. Relative paths resolve against the
  deck's directory (ltspice-agents preserves this on ngspice).
- `.lib file.lib [entry]` pulls named models/subckts from a library file.
  With no entry, the whole file is included.

## .options

Common: `.options reltol=1e-4 abstol=1e-12 vntol=1e-7 method=gear
trtol=7 gmin=1e-12 itl1=400 srcsteps=...` — engine support varies; ngspice
ignores LTspice-only knobs (noopnumiter, altsolver, sstol...).

## .ic / .nodeset / uic

- `.ic v(node)=x` sets initial conditions; use `.tran ... uic` to honor
  them and skip the DC operating point.
- `.nodeset v(node)=x` biases the DC solve only.

## .save / .print

- `.save v(out) i(v1)` restricts written waveforms (smaller rawfiles).
- `.print`/`save` inside `.control` use `print v(out)` / `wrdata`.

## Temperature

`.temp 25 85` (list) or `.temp 25`. `.step temp` is modeled via `.step
param` expansion in ltspice-agents on ngspice.
