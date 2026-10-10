"""LTspice .asc schematic parser and netlister.

Parsing is observed fact: WIRE/FLAG/SYMBOL/SYMATTR/TEXT/IOPIN records.
Netlisting is derived: pins are located from each referenced .asy, wires are
unioned into connectivity (endpoints + T-junctions), and nets take FLAG names
or generated labels. Unresolvable symbols/pins stay reported as unknowns —
never silently dropped.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field

from .symbol import Symbol, parse_asy

# Symbol instance transforms. LTspice codes: R0/R90/R180/R270 rotate;
# M0/M90/M180/M270 mirror across the Y axis then rotate (per community docs —
# mark derived until verified against a live LTspice netlist).
def _transform(px: int, py: int, orient: str) -> tuple[int, int]:
    mirror = orient.startswith("M")
    try:
        deg = int(orient[1:])
    except (ValueError, IndexError):
        deg = 0
    x, y = (-px, py) if mirror else (px, py)
    if deg == 90:
        return (-y, x)
    if deg == 180:
        return (-x, -y)
    if deg == 270:
        return (y, -x)
    return (x, y)


@dataclass
class Wire:
    x1: int; y1: int; x2: int; y2: int

    def segments(self) -> tuple[tuple[int, int], tuple[int, int]]:
        return ((self.x1, self.y1), (self.x2, self.y2))

    def on_segment(self, px: int, py: int) -> bool:
        if (self.x1 == self.x2) == (self.y1 == self.y2):
            return False  # degenerate or diagonal — LTspice wires are H/V
        lo1, hi1 = sorted((self.x1, self.x2))
        lo2, hi2 = sorted((self.y1, self.y2))
        if self.x1 == self.x2:  # vertical
            return px == self.x1 and lo2 <= py <= hi2
        return py == self.y1 and lo1 <= px <= hi1


@dataclass
class Flag:
    x: int; y: int; net: str


@dataclass
class IoPin:
    x: int; y: int; direction: str; name: str = ""


@dataclass
class SymbolInst:
    sym: str
    x: int; y: int; orient: str
    attrs: dict[str, str] = field(default_factory=dict)
    lineno: int = 0

    @property
    def instname(self) -> str:
        return self.attrs.get("InstName", "")

    @property
    def value(self) -> str:
        return self.attrs.get("Value", self.attrs.get("Value2", ""))


@dataclass
class TextItem:
    x: int; y: int; kind: str; content: str  # kind: '!'=directive, ';'=comment, other
    lineno: int = 0


@dataclass
class Schematic:
    path: str
    sheet: list[int]
    wires: list[Wire]
    flags: list[Flag]
    iopins: list[IoPin]
    symbols: list[SymbolInst]
    texts: list[TextItem]
    errors: list[dict] = field(default_factory=list)

    @property
    def directives(self) -> list[str]:
        return [t.content for t in self.texts if t.kind == "!"]


def parse_asc(path: str) -> Schematic:
    text = open(path, "r", encoding="utf-8", errors="replace").read()
    lines = text.replace("\r\n", "\n").split("\n")

    sheet: list[int] = []
    wires: list[Wire] = []
    flags: list[Flag] = []
    iopins: list[IoPin] = []
    symbols: list[SymbolInst] = []
    texts: list[TextItem] = []
    errors: list[dict] = []

    cur_sym: SymbolInst | None = None
    for lineno, line in enumerate(lines, start=1):
        parts = line.split()
        if not parts:
            continue
        tag = parts[0].upper()
        try:
            if tag == "SHEET":
                sheet = [int(p) for p in parts[1:]]
            elif tag == "WIRE":
                wires.append(Wire(int(parts[1]), int(parts[2]),
                                  int(parts[3]), int(parts[4])))
                cur_sym = None
            elif tag == "FLAG":
                flags.append(Flag(int(parts[1]), int(parts[2]),
                                  " ".join(parts[3:])))
                cur_sym = None
            elif tag == "IOPIN":
                iopins.append(IoPin(int(parts[1]), int(parts[2]),
                                    parts[3] if len(parts) > 3 else ""))
                cur_sym = None
            elif tag == "SYMBOL":
                cur_sym = SymbolInst(parts[1], int(parts[2]), int(parts[3]),
                                     parts[4] if len(parts) > 4 else "R0",
                                     lineno=lineno)
                symbols.append(cur_sym)
            elif tag == "SYMATTR" and cur_sym is not None and len(parts) >= 3:
                cur_sym.attrs[parts[1]] = " ".join(parts[2:])
            elif tag == "WINDOW" and cur_sym is not None and len(parts) >= 5:
                # WINDOW <which> <x> <y> <justify> [size] — attr display.
                # Value-bearing: InstName(0)/Value(3)/Value2/SpiceModel/SpiceLine...
                pass
            elif tag == "TEXT":
                # TEXT <x> <y> <justify> <size> <content> — content may start
                # with '!' (SPICE directive) or ';' (comment) or be plain.
                size_idx = 4
                content = " ".join(parts[size_idx + 1:])
                kind = content[0] if content and content[0] in "!;" else "text"
                body = content[1:] if kind in "!;" else content
                texts.append(TextItem(int(parts[1]), int(parts[2]), kind,
                                      body.strip(), lineno))
                cur_sym = None
            elif tag in ("LINE", "RECTANGLE", "ARC", "CIRCLE", "VERSION",
                         "DATAFLAGS", "BITMAP"):
                cur_sym = cur_sym if tag == "DATAFLAGS" else None
        except (ValueError, IndexError) as e:
            errors.append({"line": lineno, "code": "bad_record",
                           "message": f"could not parse {tag}: {e}"})

    return Schematic(path=path, sheet=sheet, wires=wires, flags=flags,
                     iopins=iopins, symbols=symbols, texts=texts,
                     errors=errors)


def find_symbol_file(symname: str, search_dirs: list[str]) -> str | None:
    for d in search_dirs:
        cand = os.path.join(d, symname + ".asy")
        if os.path.isfile(cand):
            return cand
    return None


class _UnionFind:
    def __init__(self) -> None:
        self.parent: dict = {}

    def find(self, a):
        self.parent.setdefault(a, a)
        while self.parent[a] != a:
            self.parent[a] = self.parent[self.parent[a]]
            a = self.parent[a]
        return a

    def union(self, a, b) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.parent[ra] = rb


def netlist_schematic(sch: Schematic, symbol_dirs: list[str]
                      ) -> tuple[list[str], list[str], list[str]]:
    """Derive a SPICE netlist from a parsed schematic.

    Returns (netlist_lines, warnings, unknowns). Node naming: FLAG/IOPIN names
    win; unnamed nets get `net_N`; ground aliases map to 0.
    """
    warnings: list[str] = []
    unknowns: list[str] = []
    uf = _UnionFind()

    # Union wire endpoints and interior points: every wire creates a node span;
    # points that share a coordinate, or land on a wire span, join that net.
    point_nets: dict[tuple[int, int], object] = {}
    wire_nodes: list[object] = []
    for w in sch.wires:
        node = uf.find((w.x1, w.y1))
        uf.union(node, (w.x2, w.y2))
        wire_nodes.append(node)

    # Union wires that share endpoints or T-cross: any endpoint of wire A on
    # wire B's span joins them.
    for i, a in enumerate(sch.wires):
        for j, b in enumerate(sch.wires):
            if i >= j:
                continue
            # join when an endpoint of one wire lands on the other's span —
            # covers shared endpoints and T-junctions
            pts_a = [(a.x1, a.y1), (a.x2, a.y2)]
            pts_b = [(b.x1, b.y1), (b.x2, b.y2)]
            joined = any(b.on_segment(*p) for p in pts_a) or \
                any(a.on_segment(*p) for p in pts_b)
            if joined:
                uf.union(wire_nodes[i], wire_nodes[j])

    def net_at(x: int, y: int) -> object:
        node = uf.find((x, y))
        for w, wn in zip(sch.wires, wire_nodes):
            if w.on_segment(x, y):
                node = wn  # representative of the joined net
                break
        return node

    # Name nets from flags and IO pins.
    GROUND = {"0", "gnd", "ground", "earth"}
    net_names: dict[int, str] = {}
    auto = 0

    def net_name(node) -> str:
        nonlocal auto
        rid = id(uf.find(node))
        if rid not in net_names:
            auto += 1
            net_names[rid] = f"net_{auto}"
        return net_names[rid]

    flag_points = []
    for f in sch.flags:
        node = net_at(f.x, f.y)
        name = f.net.strip()
        flag_points.append((f, node))
        rid = id(uf.find(node))
        if name.lower() in GROUND:
            net_names[rid] = "0"
        else:
            if rid in net_names and net_names[rid] != name \
                    and not net_names[rid].startswith("net_"):
                warnings.append(f"net has two labels: {net_names[rid]!r} "
                                f"and {name!r}; keeping first")
            else:
                net_names[rid] = name
    for p in sch.iopins:
        node = net_at(p.x, p.y)
        if p.name:
            net_names.setdefault(id(uf.find(node)), p.name)

    # Symbols → element lines.
    lines: list[str] = []
    for inst in sch.symbols:
        asy = find_symbol_file(inst.sym, symbol_dirs)
        if not asy:
            unknowns.append(f"{inst.instname or inst.sym}: symbol "
                            f"{inst.sym}.asy not found in {symbol_dirs}; "
                            "pin positions unknown")
            lines.append(f"* unresolved: {inst.instname or inst.sym} "
                         f"({inst.sym})")
            continue
        sym: Symbol = parse_asy(asy)
        pin_nets = []
        for pin in sym.ordered_pins:
            gx, gy = _transform(pin.x, pin.y, inst.orient)
            wx, wy = inst.x + gx, inst.y + gy
            pin_nets.append(net_name(net_at(wx, wy)))
        if not pin_nets:
            unknowns.append(f"{inst.instname}: {inst.sym}.asy defines no pins")
        prefix = sym.prefix or inst.instname[:1] or "X"
        name = inst.instname or f"{prefix}?{inst.lineno}"
        value = inst.value or sym.value_attr
        spice_line = inst.attrs.get("SpiceLine", "")
        model = inst.attrs.get("SpiceModel", "")
        parts = [name, *pin_nets]
        if model and model != value:
            parts.append(model)
        elif value:
            parts.append(value)
        if spice_line:
            parts.append(spice_line)
        lines.append(" ".join(parts))
        if prefix.upper() == "X" and not model:
            warnings.append(f"{name}: subcircuit call without SpiceModel")

    for d in sch.directives:
        lines.append(d)
    return lines, warnings, unknowns


def summarize(sch: Schematic) -> dict:
    return {
        "path": sch.path,
        "sheet": sch.sheet,
        "counts": {
            "wires": len(sch.wires), "flags": len(sch.flags),
            "iopins": len(sch.iopins), "symbols": len(sch.symbols),
            "texts": len(sch.texts),
        },
        "symbols": [
            {"inst": s.instname, "symbol": s.sym, "value": s.value,
             "at": [s.x, s.y], "orient": s.orient, "line": s.lineno}
            for s in sch.symbols
        ],
        "flags": [{"net": f.net, "at": [f.x, f.y]} for f in sch.flags],
        "directives": sch.directives,
        "errors": sch.errors,
    }
