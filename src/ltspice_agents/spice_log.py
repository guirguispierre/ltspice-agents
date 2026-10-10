"""SPICE engine log parser.

Extracts meas results, errors, warnings, step progress, and convergence
signals from ngspice/LTspice batch output. Everything is line-referenced so
an agent can quote the log instead of paraphrasing it.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field


_MEAS_LINE = re.compile(
    r"^\s*([A-Za-z_][\w:]*)\s*=\s*([-+]?\d*\.?\d+(?:[eE][-+]?\d+)?)\b(.*)$")
_MEAS_FAIL = re.compile(r"measurement\s+\"?(\w+)\"?\s+fail", re.I)
_MEAS_FAIL2 = re.compile(r"(\w+)\s*=\s*FAIL", re.I)
_MEAS_FAIL3 = re.compile(r"measure\s+(\w+)\s+\(\w+\)\s*:\s*(.*)", re.I)
_MEAS_FAIL4 = re.compile(r"\.meas\s+\w+\s+(\w+)\s+.*failed", re.I)
_STEP_LINE = re.compile(r"step\s+(\d+)\s+of\s+(\d+)", re.I)


@dataclass
class MeasResult:
    name: str
    value: float | None
    detail: str
    line: int
    ok: bool = True


@dataclass
class ParsedLog:
    errors: list[dict]
    warnings: list[dict]
    meas: list[MeasResult]
    n_rows: int | None
    steps_done: int | None
    steps_total: int | None
    elapsed_s: float | None
    converged: bool | None
    raw_text: str = field(repr=False, default="")


def parse_log(text: str) -> ParsedLog:
    errors: list[dict] = []
    warnings: list[dict] = []
    meas: list[MeasResult] = []
    n_rows = None
    steps_done = None
    steps_total = None
    elapsed = None
    converged = None

    in_meas = False
    for i, line in enumerate(text.split("\n"), start=1):
        low = line.lower()
        s = line.strip()

        if re.search(r"measurements? for", low):
            in_meas = True
            continue
        if in_meas:
            if not s or s.startswith("---"):
                continue
            m = _MEAS_LINE.match(line)
            fm = (_MEAS_FAIL.search(line) or _MEAS_FAIL2.search(line)
                  or _MEAS_FAIL3.search(line)
                  or _MEAS_FAIL4.search(line))
            if fm:
                name = fm.group(1)
                if not any(mr.name == name and not mr.ok for mr in meas):
                    meas.append(MeasResult(name, None, s, i, ok=False))
                continue
            if m:
                try:
                    meas.append(MeasResult(m.group(1), float(m.group(2)),
                                           m.group(3).strip(), i))
                except ValueError:
                    meas.append(MeasResult(m.group(1), None, s, i, ok=False))
                continue
            in_meas = False

        # Fallback meas match even outside a banner (ngspice prints bare).
        if in_meas is False:
            fm = (_MEAS_FAIL.search(line) or _MEAS_FAIL3.search(line)
                  or _MEAS_FAIL4.search(line))
            if fm:
                meas.append(MeasResult(fm.group(1), None, s, i, ok=False))

        if "error" in low or "fatal" in low or "unimplemented" in low:
            if "error tolerance" not in low:
                errors.append({"line": i, "text": s})
        elif "warning" in low or low.startswith("note:"):
            warnings.append({"line": i, "text": s})

        m = re.search(r"no\. of data rows\s*:\s*(\d+)", low)
        if m:
            n_rows = int(m.group(1))
        m = _STEP_LINE.search(low)
        if m:
            steps_done, steps_total = int(m.group(1)), int(m.group(2))
        m = re.search(r"total elapsed time \(seconds\)\s*=\s*([\d.]+)", low)
        if m:
            elapsed = float(m.group(1))
        if "timestep too small" in low or "singular matrix" in low \
                or "convergence" in low and "fail" in low:
            converged = False
            if not any(e["text"] == s for e in errors):
                errors.append({"line": i, "text": s})
        if "simulation interrupted" in low:
            converged = False

    if converged is None and n_rows:
        converged = True

    return ParsedLog(errors=errors, warnings=warnings, meas=meas,
                     n_rows=n_rows, steps_done=steps_done,
                     steps_total=steps_total, elapsed_s=elapsed,
                     converged=converged, raw_text=text)


def summary(parsed: ParsedLog) -> dict:
    return {
        "converged": parsed.converged,
        "n_rows": parsed.n_rows,
        "steps": {"done": parsed.steps_done, "total": parsed.steps_total},
        "elapsed_s": parsed.elapsed_s,
        "errors": parsed.errors,
        "warnings": parsed.warnings[:50],
        "meas": [
            {"name": m.name, "value": m.value, "ok": m.ok,
             "detail": m.detail, "line": m.line}
            for m in parsed.meas
        ],
    }
