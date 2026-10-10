"""LTspice .asy symbol file parser.

An .asy file is ASCII: `Version 4`, a `SymbolType` line, drawing primitives
(LINE/ARC/CIRCLE/RECTANGLE/TEXT), WINDOW attribute-display records, SYMATTR
defaults, and PIN records:

    PIN x y
    PINATTR PinName +
    PINATTR SpiceOrder 1
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Pin:
    x: int
    y: int
    name: str = ""
    spice_order: int | None = None


@dataclass
class Symbol:
    path: str
    name: str           # filename stem
    symbol_type: str    # CELL/BLOCK/etc
    prefix: str         # SYMATTR Prefix (R, C, V, X, ...)
    value_attr: str     # default Value
    attrs: dict[str, str]
    pins: list[Pin]

    @property
    def ordered_pins(self) -> list[Pin]:
        return sorted(self.pins, key=lambda p: (p.spice_order is None,
                                                p.spice_order or 0))


def parse_asy(path: str, name: str | None = None) -> Symbol:
    import os

    text = open(path, "r", encoding="utf-8", errors="replace").read()
    lines = text.replace("\r\n", "\n").split("\n")

    symbol_type = ""
    attrs: dict[str, str] = {}
    pins: list[Pin] = []
    pending_pin: Pin | None = None

    for line in lines:
        parts = line.split()
        if not parts:
            continue
        tag = parts[0].upper()
        if tag == "SYMBOLTYPE" and len(parts) > 1:
            symbol_type = parts[1]
        elif tag == "SYMATTR" and len(parts) >= 3:
            attrs[parts[1]] = " ".join(parts[2:])
        elif tag == "PIN" and len(parts) >= 3:
            pending_pin = Pin(int(parts[1]), int(parts[2]))
            pins.append(pending_pin)
        elif tag == "PINATTR" and len(parts) >= 3 and pending_pin is not None:
            if parts[1] == "PinName":
                pending_pin.name = parts[2]
            elif parts[1] == "SpiceOrder":
                try:
                    pending_pin.spice_order = int(parts[2])
                except ValueError:
                    pending_pin.spice_order = None

    stem = name or os.path.splitext(os.path.basename(path))[0]
    return Symbol(
        path=path, name=stem, symbol_type=symbol_type,
        prefix=attrs.get("Prefix", ""),
        value_attr=attrs.get("Value", ""),
        attrs=attrs, pins=pins,
    )
