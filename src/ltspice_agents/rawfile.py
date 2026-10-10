"""SPICE raw waveform file reader.

Reads ngspice rawfiles (binary point-major and ASCII row-major) and LTspice
.raw files (binary variable-major and ASCII). Stepped runs appear as
consecutive data blocks. Format detection is reported in the result's
`format` field; when a file is ambiguous the chosen layout is marked as a
heuristic in evidence by callers.
"""

from __future__ import annotations

import math
import os
import struct
from dataclasses import dataclass, field


@dataclass
class RawSignal:
    index: int
    name: str
    type: str            # voltage | current | time | frequency | ...


@dataclass
class RawFile:
    path: str
    title: str
    plotname: str
    flags: list[str]
    n_vars: int
    n_points: int
    n_steps: int
    signals: list[RawSignal]
    complex: bool
    format: str          # ngspice-binary | ngspice-ascii | ltspice-binary | ltspice-ascii
    layout: str          # point-major | variable-major
    _blocks: list = field(default_factory=list)
    # parsed lazily: list of step blocks, each {name: [values]}
    _data: dict[int, dict[str, list]] = field(default_factory=dict)

    @property
    def signal_names(self) -> list[str]:
        return [s.name for s in self.signals]

    def trace(self, name: str, step: int = 0) -> dict:
        """Return {'re': [...]} or {'re': [...], 'im': [...]} for a signal."""
        canon = {s.name.lower(): s.name for s in self.signals}
        real = canon.get(name.lower())
        if real is None:
            raise KeyError(f"no such signal {name!r}; available: {self.signal_names}")
        block = self._data.get(step, {})
        vals = block.get(real)
        if vals is None:
            raise KeyError(f"signal {real} has no data for step {step}")
        if self.complex:
            re_part = [v[0] for v in vals]
            im_part = [v[1] for v in vals]
            return {"re": re_part, "im": im_part}
        return {"re": list(vals)}


def _parse_header(f) -> tuple[dict[str, str], list[RawSignal], int, str]:
    """Read the ASCII header. Returns (meta, signals, header_size, kind)."""
    meta: dict[str, str] = {}
    signals: list[RawSignal] = []
    kind = ""
    in_vars = False
    while True:
        pos = f.tell()
        line = f.readline()
        if not line:
            raise ValueError("unexpected EOF inside rawfile header")
        try:
            text = line.decode("ascii", errors="replace").rstrip("\n").rstrip("\r")
        except UnicodeDecodeError:
            # binary block started without a 'Binary:' marker line
            f.seek(pos)
            kind = "binary"
            break
        if ":" not in text and not text.startswith("\t") and not in_vars:
            pass
        if text.startswith("\t") and in_vars:
            parts = text.split("\t")
            parts = [p for p in parts if p != ""]
            if len(parts) >= 3:
                signals.append(RawSignal(int(parts[0]), parts[1], parts[2]))
            continue
        if text.startswith("Binary:"):
            kind = "binary"
            break
        if text.startswith("Values:"):
            kind = "ascii"
            break
        if text.startswith("Variables:"):
            in_vars = True
            continue
        if in_vars and not text.startswith("\t") and ":" not in text:
            in_vars = False
        m = text.split(":", 1)
        if len(m) == 2:
            meta[m[0].strip()] = m[1].strip()
    return meta, signals, f.tell(), kind


def _looks_ngspice(meta: dict, raw_bytes: bytes, n_vars: int, n_points: int,
                   complex_: bool) -> str:
    """Decide point-major (ngspice) vs variable-major (LTspice).

    Both producers share the header shape. LTspice adds an 'Offset:' line and
    writes variable-major blocks; ngspice is point-major. When ambiguous we
    validate the independent axis (var 0: time/frequency) for monotonicity.
    """
    if "Offset" in meta:
        return "variable-major"
    size_per_point = (2 if complex_ else 1) * 8
    expected = n_vars * n_points * size_per_point
    if len(raw_bytes) >= expected:
        if len(raw_bytes) % n_points == 0 if n_points else False:
            pass
        # If the size only divides evenly one way, trust it.
        var_major_ok = len(raw_bytes) >= expected
        # Sample: read var0 both ways, check monotonic increase.
        try:
            if n_points >= 4:
                pm = struct.unpack_from("<%dd" % min(n_vars * 4, 40),
                                        raw_bytes, 0)
                ax_pm = [pm[i * n_vars] for i in range(4)]
                vm_off = n_points * size_per_point
                ax_vm = list(struct.unpack_from("<4d", raw_bytes, 0))
                ax_vm2 = list(struct.unpack_from("<4d", raw_bytes, vm_off)) \
                    if len(raw_bytes) >= vm_off + 32 else None
                pm_ok = all(b >= a for a, b in zip(ax_pm, ax_pm[1:]))
                vm_ok = all(b >= a for a, b in zip(ax_vm, ax_vm[1:]))
                if pm_ok and not vm_ok:
                    return "point-major"
                if vm_ok and not pm_ok:
                    return "variable-major"
        except struct.error:
            pass
    return "point-major"  # ngspice is the common OSS producer


def read_raw(path: str, layout: str = "auto") -> RawFile:
    with open(path, "rb") as f:
        meta, signals, _, kind = _parse_header(f)
        body = f.read()

    n_vars = int(meta.get("No. Variables", len(signals)))
    n_points = int(meta.get("No. Points", 0))
    flags = meta.get("Flags", "real").split()
    complex_ = "complex" in flags

    if not signals:
        raise ValueError(f"{path}: no Variables section in header")

    if kind == "binary":
        lay = layout if layout != "auto" else _looks_ngspice(
            meta, body, n_vars, n_points, complex_)
        producer = "ngspice" if lay == "point-major" else "ltspice"
        raw = RawFile(path=path, title=meta.get("Title", ""),
                      plotname=meta.get("Plotname", ""),
                      flags=flags, n_vars=n_vars, n_points=n_points,
                      n_steps=1, signals=signals, complex=complex_,
                      format=f"{producer}-binary", layout=lay)
        _read_binary(raw, body, lay)
        raw.format = f"{producer}-binary"
        return raw
    else:
        raw = RawFile(path=path, title=meta.get("Title", ""),
                      plotname=meta.get("Plotname", ""),
                      flags=flags, n_vars=n_vars, n_points=n_points,
                      n_steps=1, signals=signals, complex=complex_,
                      format="ngspice-ascii", layout="point-major")
        _read_ascii(raw, body)
        return raw


def _read_binary(raw: RawFile, body: bytes, layout: str) -> None:
    width = 2 if raw.complex else 1
    per_point = raw.n_vars * width
    block_size = per_point * raw.n_points * 8

    steps = []
    offset = 0
    while offset + block_size <= len(body) and raw.n_points > 0:
        steps.append(body[offset:offset + block_size])
        offset += block_size
        # A stepped LTspice file may repeat a header between blocks.
        if offset < len(body):
            nxt = body[offset:offset + 64]
            if nxt.startswith(b"Title:") or b"\nBinary:" in nxt[:64]:
                # skip repeated ASCII header
                end = body.find(b"Binary:", offset)
                if end >= 0:
                    nl = body.find(b"\n", end)
                    offset = nl + 1
                    continue
    raw.n_steps = len(steps)

    for si, blk in enumerate(steps):
        data: dict[str, list] = {s.name: [] for s in raw.signals}
        if layout == "point-major":
            fmt = "<%dd" % per_point
            for i in range(raw.n_points):
                vals = struct.unpack_from(fmt, blk, i * per_point * 8)
                for vi, s in enumerate(raw.signals):
                    if raw.complex:
                        data[s.name].append((vals[vi * 2], vals[vi * 2 + 1]))
                    else:
                        data[s.name].append(vals[vi])
        else:  # variable-major
            per_var = raw.n_points * width
            fmt = "<%dd" % per_var
            for vi, s in enumerate(raw.signals):
                vals = struct.unpack_from(fmt, blk, vi * per_var * 8)
                if raw.complex:
                    data[s.name] = [(vals[i * 2], vals[i * 2 + 1])
                                    for i in range(raw.n_points)]
                else:
                    data[s.name] = list(vals)
        raw._data[si] = data


def _read_ascii(raw: RawFile, body: bytes) -> None:
    text = body.decode("ascii", errors="replace")
    lines = [ln.strip() for ln in text.split("\n") if ln.strip()]

    data: dict[str, list] = {s.name: [] for s in raw.signals}
    # row-major: 'idx v1 v2 ...' ; LTspice ASCII: 'idx v' variable-major
    row_major = bool(lines and len(lines[0].split()) > 2)
    step = 0
    if row_major:
        for ln in lines:
            parts = ln.split()
            try:
                vals = [float(p.replace(",", " ")) if "," not in p
                        else complex(*map(float, p.split(",")))
                        for p in parts[1:]]
            except ValueError:
                continue
            for vi, s in enumerate(raw.signals):
                if vi < len(vals):
                    v = vals[vi]
                    data[s.name].append(
                        (v.real, v.imag) if isinstance(v, complex) else v)
        raw._data[0] = data
        raw.n_points = len(next(iter(data.values()), []))
        return
    # LTspice ASCII: blocks of 'idx<TAB>value', one block per variable
    idx = 0
    vi = 0
    sig_order = [s.name for s in raw.signals]
    for ln in lines:
        parts = ln.split("\t")
        if len(parts) < 2:
            parts = ln.split()
        if len(parts) < 2:
            continue
        try:
            i = int(parts[0])
            v = float(parts[1])
        except ValueError:
            continue
        if i < idx:  # index reset → next variable block
            vi += 1
            if vi >= len(sig_order):
                break
        idx = i
        data[sig_order[vi]].append(v)
    raw._data[0] = data
    if sig_order:
        raw.n_points = len(data[sig_order[0]])


def info(raw: RawFile) -> dict:
    return {
        "path": raw.path,
        "title": raw.title,
        "plotname": raw.plotname,
        "format": raw.format,
        "layout": raw.layout,
        "flags": raw.flags,
        "n_points": raw.n_points,
        "n_steps": raw.n_steps,
        "complex": raw.complex,
        "signals": [
            {"name": s.name, "type": s.type, "index": s.index}
            for s in raw.signals
        ],
    }
