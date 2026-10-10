"""SPICE netlist parsing and validation.

Understands the LTspice/SPICE deck surface agents actually write: element
cards, dot-commands (.tran/.ac/.dc/.op/.meas/.step/.param/.lib/.inc/.options
...), comments, and continuation lines. Validation reports line-referenced
problems and engine-compatibility warnings instead of throwing.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

# Cards LTspice accepts that ngspice (batch decks) does not implement.
# Verified against ngspice-36; extend when confirmed on other versions.
NGSPICE_UNSUPPORTED_CARDS = {
    ".step": "ngspice has no .step card; ltspice-agents expands steps into per-step runs",
    ".ferret": "LTspice-only",
    ".fastaccess": "LTspice raw-file option",
    ".savebias": "LTspice bias-file option",
    ".loadbias": "LTspice bias-file option",
    ".backanno": "LTspice-only",
    ".net": "LTspice-only (.net AC network analysis)",
    ".machine": "LTspice-only",
    ".wave": "LTspice-only digital wave output",
    ".import": "LTspice PWL file import (works differently in ngspice)",
    ".export": "LTspice-only",
    ".paramfunc": "LTspice-only",
}

KNOWN_DOT_COMMANDS = {
    ".ac", ".dc", ".tran", ".op", ".noise", ".tf", ".pz", ".sens", ".disto",
    ".four", ".meas", ".measure", ".param", ".params", ".step", ".options",
    ".option", ".lib", ".inc", ".include", ".subckt", ".ends", ".end",
    ".global", ".model", ".save", ".print", ".plot", ".probe", ".ic",
    ".nodeset", ".temp", ".func", ".csparam", ".backanno", ".wave",
    ".fastaccess", ".savebias", ".loadbias", ".net", ".machine", ".st",
    ".control", ".endc", ".echo", ".alter", ".new", ".dowhile", ".while",
    ".foreach", ".if", ".else", ".end", ".import", ".export", ".paramfunc",
    ".ferret", ".title", ".prot", ".unprot", ".data", ".eof",
}

ELEMENT_FIRST_LETTERS = set("ABCDEFGHIJKLMNOPQRSTUVWXYZ_")

ANALYSIS_CARDS = {
    ".tran", ".ac", ".dc", ".op", ".noise", ".tf", ".pz", ".sens",
    ".disto", ".four", ".net", ".st",
}


@dataclass
class Card:
    lineno: int
    raw: str
    kind: str          # 'element' | 'dot' | 'comment' | 'title' | 'blank' | 'subckt_element'
    name: str = ""     # element inst name or dot-command lowercased
    tokens: list[str] = field(default_factory=list)


@dataclass
class ParsedNetlist:
    title: str
    cards: list[Card]
    analyses: list[Card]
    meas: list[Card]
    steps: list[Card]
    params: dict[str, str]
    includes: list[tuple[int, str]]
    models: list[Card]
    subckts: dict[str, list[int]]
    errors: list[dict]
    warnings: list[dict]
    content: str

    @property
    def elements(self) -> list[Card]:
        return [c for c in self.cards if c.kind in ("element", "subckt_element")]


def _strip_comment(line: str) -> tuple[str, str | None]:
    """Return (code, inline_comment). In SPICE '$' starts an inline comment."""
    idx = line.find("$")
    if idx >= 0:
        return line[:idx], line[idx + 1:].strip()
    return line, None


def parse_netlist(content: str, engine: str | None = None) -> ParsedNetlist:
    """Parse a netlist into cards with line-referenced diagnostics.

    `engine` (e.g. 'ngspice') adds compatibility warnings for cards that
    engine cannot run.
    """
    raw_lines = content.replace("\r\n", "\n").replace("\r", "\n").split("\n")

    # Join continuations ('+' in column 0) into their parent card.
    lines: list[tuple[int, str]] = []  # (first lineno, joined text)
    for i, raw in enumerate(raw_lines, start=1):
        if raw.startswith("+") and lines:
            ln, prev = lines[-1]
            lines[-1] = (ln, prev + " " + raw[1:].strip())
        else:
            lines.append((i, raw))

    title = raw_lines[0].strip() if raw_lines else ""
    cards: list[Card] = []
    errors: list[dict] = []
    warnings: list[dict] = []
    params: dict[str, str] = {}
    includes: list[tuple[int, str]] = []
    subckts: dict[str, list[int]] = {}
    in_subckt = 0
    saw_end = False
    in_control = 0

    for idx, (lineno, line) in enumerate(lines):
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith("*"):
            cards.append(Card(lineno, line, "comment"))
            continue
        if stripped.startswith(";"):
            # LTspice accepts ';' comments too
            cards.append(Card(lineno, line, "comment"))
            continue
        if idx == 0 and not stripped.startswith("."):
            cards.append(Card(lineno, line, "title"))
            continue

        code, _ = _strip_comment(stripped)
        first = code.split()[0].lower() if code else ""

        if first in (".control",):
            in_control += 1
            cards.append(Card(lineno, line, "dot", first, code.split()))
            continue
        if first in (".endc",):
            in_control = max(0, in_control - 1)
            cards.append(Card(lineno, line, "dot", first, code.split()))
            continue

        if first.startswith("."):
            cards.append(Card(lineno, line, "dot", first, code.split()))
            if first == ".subckt":
                in_subckt += 1
                subname = code.split()[1] if len(code.split()) > 1 else "?"
                subckts.setdefault(subname, []).append(lineno)
            elif first == ".ends":
                in_subckt = max(0, in_subckt - 1)
            elif first == ".end":
                saw_end = True
            elif first in (".param", ".params"):
                body = code[len(code.split()[0]):]
                for m in re.finditer(r"([A-Za-z_][\w:.#]*)\s*=\s*(\{[^}]*\}|[^\s;]+)", body):
                    params[m.group(1).lower()] = m.group(2)
            elif first in (".inc", ".include"):
                m = re.match(r'\.\w+\s+"?([^"\s]+)"?', code)
                if m:
                    includes.append((lineno, m.group(1)))
            elif first not in KNOWN_DOT_COMMANDS:
                warnings.append({
                    "line": lineno, "code": "unknown_dot_command",
                    "message": f"unrecognized dot-command {first}",
                })
            if engine == "ngspice" and first in NGSPICE_UNSUPPORTED_CARDS:
                sev = "warning"
                warnings.append({
                    "line": lineno, "code": "engine_unsupported",
                    "message": f"{first} not implemented by ngspice: "
                               f"{NGSPICE_UNSUPPORTED_CARDS[first]}",
                    "severity": sev,
                })
            continue

        if first in (".end",):
            saw_end = True
            continue

        # Element card
        c0 = code[0].upper()
        if c0 in ELEMENT_FIRST_LETTERS:
            kind = "subckt_element" if in_subckt or c0 == "X" else "element"
            toks = code.split()
            cards.append(Card(lineno, line, kind, toks[0], toks))
            if c0 == "X" and len(toks) < 3:
                errors.append({
                    "line": lineno, "code": "bad_subckt_call",
                    "message": f"X element needs subcircuit name: {code}",
                })
        else:
            errors.append({
                "line": lineno, "code": "bad_card",
                "message": f"unparseable line: {code[:80]}",
            })

    if not saw_end:
        errors.append({"line": None, "code": "missing_end",
                       "message": "deck has no .end card"})
    if in_control:
        warnings.append({"line": None, "code": "unclosed_control",
                         "message": ".control without .endc"})
    if in_subckt:
        warnings.append({"line": None, "code": "unclosed_subckt",
                         "message": ".subckt without .ends"})

    if not any(c.name in ANALYSIS_CARDS for c in cards):
        warnings.append({
            "line": None, "code": "no_analysis",
            "message": "no analysis card (.tran/.ac/.dc/.op/...) — "
                       "nothing for the engine to run",
        })

    dot = lambda n: [c for c in cards if c.name == n]
    return ParsedNetlist(
        title=title, cards=cards,
        analyses=[c for c in cards if c.name in ANALYSIS_CARDS],
        meas=dot(".meas") + dot(".measure"),
        steps=dot(".step"),
        params=params, includes=includes,
        models=dot(".model"), subckts=subckts,
        errors=errors, warnings=warnings, content=content,
    )


_STEP_RE = re.compile(
    r"\.step\s+(?:(?P<kind>param|oct|dec|lin)\s+)?"
    r"(?P<name>[\w:.#]+)?\s*(?P<rest>.*)", re.I)


def expand_steps(parsed: ParsedNetlist) -> list[dict]:
    """Expand .step cards into concrete parameter dicts.

    Handles the LTspice forms:
      .step param X list v1 v2 v3
      .step param X lo hi step
      .step X lo hi step            (bare numeric)
      .step oct|dec X lo hi points  (log sweeps)
      .step lin X lo hi points
    Nested/multiple .step cards produce the cartesian product.
    """
    import itertools

    def _num(t: str) -> float:
        m = re.match(r"^([-+]?\d*\.?\d+(?:[eE][-+]?\d+)?)\s*"
                     r"([tTgGmMkKuUnNpPfF]?)(?:meg|Meg|MEG)?", t)
        if not m:
            raise ValueError(t)
        val = float(m.group(1))
        suffix = m.group(2).lower()
        mult = {"t": 1e12, "g": 1e9, "meg": 1e6, "k": 1e3, "m": 1e-3,
                "u": 1e-6, "n": 1e-9, "p": 1e-12, "f": 1e-15}.get(suffix, 1.0)
        if re.search(r"(?i)meg", t):
            mult = 1e6
        return val * mult

    axes: list[tuple[str, list[str]]] = []
    for card in parsed.steps:
        m = _STEP_RE.match(card.raw.strip())
        if not m:
            continue
        toks = card.raw.strip().split()[1:]
        kind = "lin"
        if toks and toks[0].lower() in ("oct", "dec", "lin"):
            kind = toks.pop(0).lower()
        if toks and toks[0].lower() == "param":
            toks.pop(0)
        if not toks:
            continue
        name = toks.pop(0)
        if toks and toks[0].lower() == "list":
            values = [t for t in toks[1:]]
        elif len(toks) >= 3:
            lo, hi, st = (_num(toks[0]), _num(toks[1]), _num(toks[2]))
            if kind == "lin":
                if st == 0:
                    values = [toks[0]]
                else:
                    n = max(1, int(round((hi - lo) / st)) + 1)
                    values = [f"{lo + i * st:g}" for i in range(n)]
            else:  # oct / dec : points per octave/decade
                import math
                per = st
                base = 2.0 if kind == "oct" else 10.0
                n = int(round(math.log(hi / lo, base) * per)) + 1 if lo > 0 and hi > 0 else 1
                values = [f"{lo * base ** (i / per):g}" for i in range(n)]
        elif len(toks) == 1:
            values = [toks[0]]
        else:
            continue
        axes.append((name, values))

    if not axes:
        return [{}]
    combos = []
    for prod in itertools.product(*[v for _, v in axes]):
        combos.append({name: val for (name, _), val in zip(axes, prod)})
    return combos


def instantiate_step(content: str, parsed: ParsedNetlist,
                     combo: dict[str, str]) -> str:
    """Return a copy of the deck with .step cards replaced by .param lines."""
    step_lines = {c.lineno for c in parsed.steps}
    out = []
    for i, line in enumerate(content.split("\n"), start=1):
        if i in step_lines:
            continue
        out.append(line)
    if combo:
        # Insert the override right before .end so it wins over the deck's
        # own .param defaults (SPICE params are last-definition-wins).
        inj = "* expanded from .step by ltspice-agents\n"
        inj += ".param " + " ".join(f"{k}={v}" for k, v in combo.items())
        for i in range(len(out) - 1, -1, -1):
            if out[i].strip().lower().startswith(".end"):
                out.insert(i, inj)
                break
        else:
            out.append(inj)
    return "\n".join(out)
