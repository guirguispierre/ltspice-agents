# LTSPICE-FILE-FORMATS — .asc, .asy, .net, symbol rules

Community-documented ASCII formats. .plt/.lib/.sub files follow the same
line-record convention.

## .asc schematic

Line records, space separated:

```
Version 4
SHEET 1 880 680
WIRE x1 y1 x2 y2
FLAG x y netname          ; '0' or GND flag = ground
IOPIN x y In|Out|BiDir
SYMBOL name x y orient    ; orient: R0 R90 R180 R270 | M0 M90 M180 M270
SYMATTR InstName R1
SYMATTR Value 1k
SYMATTR SpiceLine tol=1
WINDOW 0 x y Left 2        ; attribute display position (InstName)
WINDOW 3 x y Left 2        ; (Value display)
TEXT x y Left size !directive   ; '!' = SPICE directive text
TEXT x y Left size ;comment     ; ';' = comment text
LINE / RECTANGLE / ARC / CIRCLE / BITMAP  ; drawing only
```

SYMATTR records attach to the nearest preceding SYMBOL. Orientation `M*`
mirrors across Y then rotates (`M0` = horizontal mirror). Netlisting
transforms are documented in schematic.py — treat .asc-derived netlists as
*derived* evidence and verify with get_schematic_netlist before simulating.

## .asy symbol

```
Version 4
SymbolType CELL
LINE/ARC/CIRCLE/RECTANGLE ...      ; drawing
WINDOW ...                         ; attribute display
SYMATTR Prefix R
SYMATTR Value res
SYMATTR Description ...
PIN x y
PINATTR PinName +
PINATTR SpiceOrder 1
PIN x y
PINATTR PinName -
PINATTR SpiceOrder 2
```

`SpiceOrder` gives the pin's position in the emitted netlist line —
ltspice-agents uses it when netlisting .asc. Missing SpiceOrder pins sort
after ordered ones.

## .net netlist

SPICE deck per SPICE-SYNTAX. LTspice generates these from schematics with
auto-named nets (N001...) when nets are unlabeled — ltspice-agents emits
`net_N` for the same concept and marks them derived.

## Engine-compatibility notes

| LTspice deck feature           | ngspice backend                          |
| ------------------------------ | ---------------------------------------- |
| `.step`                        | expanded into per-step runs automatically |
| LTspice proprietary models     | not included — supply .lib/.inc          |
| `buf() u() uramp()` behavior   | subset only; check expressions           |
| `.options noopnumiter sstol`   | ignored / n/a                            |
| `.meas`                        | fully supported via .control wrapper     |
| `.four .noise .tf`             | supported                                |
| `.backanno .ferret .savebias`  | unsupported (validate flags them)        |
| A-devices (`A` digital logic)  | LTspice-only semantics                   |
