# SPICE-SYNTAX — deck syntax for ltspice-agents decks

Written for ltspice-agents (ngspice backend); not ADI's LTspice help. Read
this before writing decks.

## File shape

- Line 1 is the **title** (free text, ignored by the simulator).
- `*` or `;` in column 0 = comment. `$` starts an inline comment.
- `+` in column 0 continues the previous line.
- The deck ends with `.end` (required).
- Element cards start with a letter. Dot-cards start with `.`.

## Element cards

| Prefix | Element        | Form                                             |
| ------ | -------------- | ------------------------------------------------ |
| R      | Resistor       | `Rname n+ n- value`                              |
| C      | Capacitor      | `Cname n+ n- value [IC=v]`                       |
| L      | Inductor       | `Lname n+ n- value [IC=i]`                       |
| V      | Voltage source | `Vname n+ n- <DC v|SIN(...)|PULSE(...)|PWL(...)>`  |
| I      | Current source | `Iname n+ n- <source>`                           |
| D      | Diode          | `Dname anode cathode model [area]`               |
| M      | MOSFET         | `Mname d g s b model [W=.. L=..]`                |
| Q      | BJT            | `Qname c b e [s] model`                          |
| J      | JFET           | `Jname d g s model`                              |
| E/G    | VCVS / VCCS    | `Ename n+ n- c+ c- gain` / `Gname n+ n- c+ c- g` |
| H/F    | CCVS / CCCS    | `Hname n+ n- vsense r` / `Fname n+ n- vsense f`  |
| K      | Coupling       | `Kname L1 L2 k`                                  |
| T      | Transmission   | `Tname ...`                                      |
| S/W    | Switch         | `Sname n+ n- c+ c- model`                        |
| X      | Subcircuit     | `Xname n1 n2 ... subcktname`                     |
| B      | Behavioral     | `Bname n+ n- V=<expr>` or `I=<expr>`             |
| A      | XSPICE digital | `Aname ...` (LTspice A-devices are LTspice-only) |

Numbers accept suffixes: `t g meg k m u n p f` (case-insensitive; `meg` for
10^6 — `m` is milli). Trailing letters are ignored (`10nF` == `10n`).

## Sources (V/I)

- DC: `V1 in 0 5` or `V1 in 0 DC 5`
- `SIN(off amp freq td theta phi)` — e.g. `SIN(0 1 1k)`
- `PULSE(v1 v2 td tr tf pw per)` — `PULSE(0 5 0 1n 1n 0.5m 1m)`
- `PWL(t1 v1 t2 v2 ...)` — piecewise linear; `PWL FILE=...` for tables
- `EXP(i1 i2 td1 tau1 td2 tau2)`, `SFFM`, `AM` also supported

## Params & expressions

`.param name=value` (or `{expr}`). Use braces in values: `R1 a b {Rval}`,
`V1 in 0 {amp}`. Expressions support `+ - * / **`, `abs exp sqrt ln log sin
cos tan atan pow`, `u() uramp()` (ngspice subset differs — see
LTSPICE-FILE-FORMATS for the compatibility table).

## Dot commands

- Analyses: `.op .dc .ac .tran .noise .tf .pz .four .st`
- Control: `.param .step .options .ic .nodeset .save .global .temp`
- Structure: `.subckt/.ends .model .lib .inc/.include .end`
- Output/meas: `.meas/.measure .print .save`
- `.control ... .endc` — ngspice control-language block (runs in batch mode).

## Common pitfalls

- Every node needs a DC path to ground (or `.nodeset`/uic): floating nets
  fail with "singular matrix".
- `meg`, not `M`, for 10^6 — `1M` is 1 milli!
- Node `0` is ground; `GND` is not — unless your netlist defines it.
- Element names are unique per type; node names are case-insensitive.
